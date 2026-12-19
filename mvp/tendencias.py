"""Diagnóstico local de variaciones entre cortes confirmados de una obra."""
import json
import causas_corte


def preparar(con,serie):
    con.execute("""CREATE TABLE IF NOT EXISTS analisis_cortes(
        id INTEGER PRIMARY KEY, obra INTEGER NOT NULL, revision INTEGER NOT NULL,
        datos TEXT NOT NULL, UNIQUE(obra,revision))""")
    # Recuperar las series de instalaciones anteriores a la creación de esta tabla.
    with con:
        for (oid,) in con.execute("""SELECT f.obra FROM fechas_corte f
                WHERE NOT EXISTS (SELECT 1 FROM analisis_cortes a
                                  WHERE a.obra=f.obra AND a.revision=f.revision)
                UNION SELECT e.obra FROM ensayos_semana e
                WHERE e.revision>1 AND NOT EXISTS (SELECT 1 FROM analisis_cortes a
                                  WHERE a.obra=e.obra AND a.revision=e.revision)""").fetchall():
            sincronizar(con,oid,serie(con,oid))
        for fila in con.execute("""SELECT a.* FROM analisis_cortes a WHERE NOT EXISTS
                (SELECT 1 FROM investigaciones_corte i WHERE i.analisis=a.id)""").fetchall():
            causas_corte.automaticas(con,fila["obra"],fila["id"],json.loads(fila["datos"])["alertas"])


def diagnosticar(previo,actual,ultimo=None):
    alertas = []
    faltantes = []
    diagnostico = dict(fecha=actual["fecha"],revision=actual["revision"],
                       alertas=alertas,faltantes=faltantes)
    if not previo:
        faltantes.append("Falta un segundo corte para comparar.")
        return diagnostico
    diagnostico.update(desde=previo["fecha"],revision_anterior=previo["revision"])
    cambio = actual["cambio"]

    def agregar(tipo,titulo,estado,antes,despues,motivo):
        seguidos = 1
        inicio,base = previo["fecha"],antes
        if ultimo:
            anterior = next((a for a in ultimo["alertas"] if a["tipo"]==tipo),None)
            if anterior and anterior["estado"]==estado:
                seguidos += anterior["seguidos"]
                inicio,base = anterior["inicio"],anterior["base"]
        alertas.append(dict(tipo=tipo,titulo=titulo,estado=estado,antes=antes,
                            despues=despues,motivo=motivo,seguidos=seguidos,inicio=inicio,base=base))

    margen = cambio["margen"]
    if margen is None:
        faltantes.append("Para comparar márgenes, ambos cortes necesitan venta neta positiva.")
    elif margen:
        baja = margen<0
        variacion = str(abs(margen)).replace(".",",")
        motivo = f"El margen {'bajó' if baja else 'subió'} {variacion} puntos porcentuales."
        if actual["utilidad"]<0:
            motivo += " La utilidad proyectada es negativa."
        if actual["contrato"]!=previo["contrato"]:
            motivo += " Cambió la venta neta. Revisa la base de comparación."
        agregar("margen","Pérdida de margen" if baja else "Mejora de margen",
                "deterioro" if baja else "mejora",previo["margen"],actual["margen"],motivo)

    if actual["termino"]!=previo["termino"]:
        agregar("contrato","Cambio de fecha contractual","cambio",previo["termino"],actual["termino"],
                "La meta cambió. La diferencia de atraso no acredita una recuperación.")
    else:
        dias = actual["atraso"]-previo["atraso"]
        if dias:
            titulo = "Aumento del atraso" if dias>0 else "Recuperación parcial de plazo" if actual["atraso"] else "Plazo recuperado"
            motivo = f"La entrega prevista pasó de {previo['entrega']} a {actual['entrega']}. Meta contractual {actual['termino']}."
            agregar("plazo",titulo,"deterioro" if dias>0 else "mejora",previo["atraso"],actual["atraso"],motivo)

    if cambio["entran"] or cambio["salen"]:
        motivo = "Cambió el conjunto de partidas sin holgura."
        if cambio["entran"]:
            motivo += " Entran " + ", ".join(cambio["entran"]) + "."
        if cambio["salen"]:
            motivo += " Salen " + ", ".join(cambio["salen"]) + "."
        agregar("ruta","Cambio de ruta crítica","cambio",previo["criticas"],actual["criticas"],motivo)
    return diagnostico


def sincronizar(con,oid,cortes):
    previo = ultimo = None
    for c in cortes:
        if "analisis" in c:
            ultimo = c["analisis"]
        else:
            ultimo = diagnosticar(previo,c,ultimo)
            registro = con.execute("""INSERT INTO analisis_cortes(obra,revision,datos) VALUES(?,?,?)
                ON CONFLICT(obra,revision) DO NOTHING""",(oid,c["revision"],json.dumps(ultimo)))
            if registro.rowcount:
                causas_corte.automaticas(con,oid,registro.lastrowid,ultimo["alertas"])
        previo = c


def ultimo(con,oid):
    r = con.execute("SELECT id,datos FROM analisis_cortes WHERE obra=? ORDER BY revision DESC LIMIT 1",
                    (oid,)).fetchone()
    return dict(json.loads(r["datos"]),id=r["id"]) if r else None
