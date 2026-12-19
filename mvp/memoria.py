"""Cola persistente del MVP y vista de observaciones verificadas por GRAIL."""
import json
import uuid

import archivo
import motor


def preparar(con):
    import fuentes_demo
    fuentes_demo.preparar(con)
    con.execute("""CREATE TABLE IF NOT EXISTS memoria (
        version INTEGER PRIMARY KEY REFERENCES eventos(version),
        ensayo INTEGER NOT NULL, proyecto TEXT NOT NULL,
        resumen TEXT NOT NULL, observacion TEXT, categoria TEXT)""")
    # Migración de cierres guardados antes de instalar la integración.
    for version, estado, detalle in con.execute("""
            SELECT version,estado,detalle FROM eventos LEFT JOIN memoria USING(version)
            WHERE memoria.ensayo IS NULL ORDER BY version""").fetchall():
        encolar(con, version, json.loads(estado), json.loads(detalle))


def encolar(con, version, estado, detalle):
    ensayo = estado["ronda"]
    previo = con.execute("SELECT proyecto FROM memoria WHERE ensayo=? LIMIT 1",
                         (ensayo,)).fetchone()
    proyecto = previo[0] if previo else uuid.uuid4().hex
    calculo = motor.calcular(estado)
    # Solo campos permitidos. Nunca indexar archivos, comentarios ni tokens.
    resumen = dict(obra=motor.OBRA, corte=str(motor.CUT), escenario=calculo["id"],
                   entrega=calculo["entrega"], utilidad=calculo["utilidad"],
                   criticas=calculo["criticas"], personas=estado["personas"],
                   partidas=sorted({f["id"] for f in detalle.get("filas", [])}))
    if "documento" in detalle:
        resumen["documento"] = detalle["documento"]
    if "investigacion" in detalle:
        caso = detalle["investigacion"]
        resumen["investigacion"] = dict(fase=caso["fase"], partida=caso["partida"],
                                        pendientes=[t["clave"] for t in caso["tareas"]])
    if "control" in detalle:
        resumen["control"] = detalle["control"]
    if "gemelo" in detalle:
        resumen["gemelo"] = detalle["gemelo"]
    if "promesa" in detalle:
        p = detalle["promesa"]
        campos = ("id", "partida", "meta", "cantidad", "unidad", "indice", "modelo",
                  "aceptacion", "plazo", "atraso", "equipo_plan", "equipo_confirmado",
                  "necesidad", "presupuesto_clp", "rendimiento_previo", "pedido_confirmado", "bloqueo")
        resumen["promesa"] = {k:p[k] for k in campos if k in p}
    import conocimiento
    resumen["conocimiento"] = conocimiento.extraer(version, estado, detalle)
    con.execute("INSERT INTO memoria(version,ensayo,proyecto,resumen) VALUES(?,?,?,?)",
                (version, ensayo, proyecto, json.dumps(resumen)))


def consultar(con):
    version, ensayo = con.execute(
        "SELECT version,ensayo FROM memoria ORDER BY version DESC LIMIT 1").fetchone()
    pendientes = con.execute(
        "SELECT count(*) FROM memoria WHERE ensayo=? AND observacion IS NULL",
        (ensayo,)).fetchone()[0]
    respuesta = dict(version=version, ensayo=ensayo, pendientes=pendientes, antecedentes=[])
    if pendientes:
        return respuesta
    docs = archivo.listar(con, ensayo)
    if docs:
        respuesta["documentos"] = docs
    filas = con.execute("""SELECT version,tipo,resumen,observacion,categoria
        FROM memoria JOIN eventos USING(version) WHERE ensayo=?
        ORDER BY version DESC LIMIT 30""", (ensayo,))
    respuesta["antecedentes"] = [
        dict(version=v, evento=t, observacion=o, categoria=c, **json.loads(r))
        for v, t, r, o, c in filas]
    return respuesta
