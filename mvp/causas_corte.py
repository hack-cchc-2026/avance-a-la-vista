"""Investigación de una variación con las dos revisiones que la originaron."""
import asyncio
from contextlib import closing
import json
import logging
from pathlib import Path

import agentes_obra
import gateway
from obras import exigir, numero

PLAN = {"margen":["administracion","terreno"], "ruta":["direccion","terreno","bodega"],
        "plazo":["direccion","terreno","bodega"], "contrato":["direccion","administracion"]}
ROLES = ("direccion","terreno","administracion","bodega")
PREGUNTAS = {
    "administracion":"¿Cambió el precio, el alcance o la estimación del saldo? Contrastar órdenes de compra y presupuesto.",
    "terreno":"¿Influyó la disponibilidad de la cuadrilla? Revisar asistencia y producción del período.",
    "bodega":"¿Influyó la disponibilidad de insumos? Verificar recepción y fecha de uso en el frente.",
    "direccion":"¿Cambió la secuencia de ejecución? Revisar dependencias y programa aprobado.",
}


def preparar(con):
    con.execute("""CREATE TABLE IF NOT EXISTS ejecuciones_corte(
        id INTEGER PRIMARY KEY, analisis INTEGER, tipo TEXT, autor INTEGER,
        fecha TEXT DEFAULT CURRENT_TIMESTAMP, informe TEXT NOT NULL)""")
    con.execute("""CREATE TABLE IF NOT EXISTS investigaciones_corte(
        analisis INTEGER NOT NULL, tipo TEXT NOT NULL, informe TEXT NOT NULL,
        actualizado TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(analisis,tipo))""")


def costo(p):
    return p["real"] + p["pendiente"] if p else 0


def foco(tipo,alerta,obras):
    mapas = [{p["codigo"]:p for p in o["partidas"]} for o in obras]
    antes,ahora = mapas
    codigos = sorted(set(antes)|set(ahora))
    diferencias = {k:costo(ahora.get(k))-costo(antes.get(k)) for k in codigos}
    if tipo=="margen":
        objetivo = max(codigos,key=lambda k:abs(diferencias[k]))
    elif tipo=="ruta":
        nuevas = sorted(set(alerta["despues"])-set(alerta["antes"]))
        objetivo = (nuevas or sorted(set(alerta["antes"])-set(alerta["despues"])))[0]
    else:
        # Entre los frentes críticos, priorizar el mayor cambio de duración.
        candidatos = [k for k in codigos if k in ahora and not ahora[k]["holgura"]]
        objetivo = max(candidatos or codigos,key=lambda k:abs(
            ahora.get(k,{}).get("dias",0)-antes.get(k,{}).get("dias",0)))
    return objetivo,[m.get(objetivo) for m in mapas],diferencias


def cargar(con,oid,analisis,tipo):
    fila = con.execute("SELECT datos FROM analisis_cortes WHERE obra=? AND id=?",(oid,analisis)).fetchone()
    exigir(fila,"Análisis no disponible para esta obra.")
    a = json.loads(fila[0])
    alerta = next((h for h in a["alertas"] if h["tipo"]==tipo),None)
    exigir(alerta,"La alerta no corresponde al análisis.")
    revisiones = [a["revision_anterior"],a["revision"]]
    obras = [json.loads(con.execute("SELECT contenido FROM cambios WHERE obra=? AND revision=?",
                                    (oid,rev)).fetchone()[0]) for rev in revisiones]
    k,partidas,deltas = foco(tipo,alerta,obras)
    pasos = []
    fuentes = []
    for rev,dia,o,p in zip(revisiones,[a["desde"],a["fecha"]],obras,partidas):
        actas = []
        citas = []
        for r in con.execute("""SELECT * FROM memoria_obra WHERE obra=? AND revision=?
                 AND (tipo='programa' OR (partida=? AND tipo='acta')) ORDER BY id DESC""",(oid,rev,k)):
            datos = json.loads(r["resumen"])
            if r["tipo"]=="acta":
                if datos["corte"]!=dia or len(actas)>=4:
                    continue
                actas.append(dict(id=r["id"],tipo="acta",datos=datos,verificada=False))
            fuentes.append(dict(r))
            citas.append(dict(evento=r["id"],tipo=r["tipo"],referencias=[
                h["ref"] for h in datos.get("hechos",[])],grail=None))
        fichas = agentes_obra.investigar(o,p,actas)[0] if p else dict.fromkeys(ROLES,"Partida ausente en esta revisión.")
        valores = {}
        for acta in actas:
            for h in acta["datos"]["hechos"]:
                if h["campo"] in ("personal","suministro","placa"):
                    valores.setdefault(h["campo"],h["valor"])
        pasos.append(dict(fecha=dia,revision=rev,citas=citas,fichas=fichas,
                          personal=valores.get("personal"),suministro=valores.get("suministro",valores.get("placa")),
                          fin=p["fin"] if p else None,
                          avance=p["avance"] if p else None,unidad=p.get("unidad") if p else None,
                          costo=costo(p),
                          holgura=p["holgura"] if p else None))
    previo,actual = obras
    hechos = [alerta["motivo"]]
    dudas = ["La coincidencia temporal no demuestra la causa operativa."]
    if tipo=="margen":
        venta = actual["contrato"]-previo["contrato"]
        total = actual["costo"]-previo["costo"]
        generales = actual["generales"]-previo["generales"]
        pesos = agentes_obra.pesos
        hechos.append(f"Variación de utilidad {pesos(venta-total)}. Cambio de venta {pesos(venta)} menos cambio de costo {pesos(total)}.")
        hechos.append(f"Desglose del cambio de costo · {k} {pesos(deltas[k])} · demás partidas {pesos(total-generales-deltas[k])} · gastos generales {pesos(generales)}.")
        if not any(deltas.values()):
            dudas.append("Ninguna partida cambió de costo. El frente mostrado es solo una referencia.")
    elif tipo=="contrato":
        hechos.append(f"Meta contractual de {previo['termino']} a {actual['termino']}.")
    else:
        hechos.append(f"Atraso de obra de {previo['atraso']} a {actual['atraso']} días.")
    if not all(partidas):
        dudas.append("La partida no está presente en ambos programas. Revisar el alcance.")
    if any(not any(c["tipo"]=="acta" for c in paso["citas"]) for paso in pasos):
        dudas.append("Falta acta de la partida en al menos uno de los cortes.")
    return dict(obra=oid,nombre=actual["nombre"],analisis=analisis,tipo=tipo,titulo=alerta["titulo"],
                partida=k,hechos=hechos,incertidumbres=dudas,pasos=pasos),fuentes


async def recuperar(raiz,filas):
    """La lectura por categoría debe devolver el mismo ID que verificó el proyector."""
    encontrados = {}
    if not any(r["observacion"] for r in filas):
        return encontrados
    from grail import MemoryProject
    ruta = raiz/filas[0]["proyecto"]
    if not (ruta/"output/final_docs.parquet").is_file() or (ruta/".escribiendo").exists():
        return encontrados
    proyecto = MemoryProject(ruta,embeddings=None,registry_home=raiz)
    for r in filas:
        if not r["observacion"] or r["proyecto"]!=filas[0]["proyecto"]:
            continue
        categoria = f"obra-{r['obra']}/evento-{r['id']}"
        resultado = await proyecto.recall(category=categoria)
        if not resultado.ok:
            continue
        obs = [x for x in resultado.data["observations"] if x["category"]==categoria]
        if len(obs)==1 and obs[0]["id"]==r["observacion"]:
            encontrados[r["id"]] = obs[0]["id"]
    return encontrados


def contrastar(informe,filas):
    import gestion
    db = Path(gestion.ruta_gestion()).resolve()
    try:
        ids = asyncio.run(recuperar(db.parent/".grail"/db.name,filas))
    except Exception:
        logging.warning("Memoria GRAIL no disponible para el análisis %s",informe["analisis"])
        ids = {}
    for paso in informe["pasos"]:
        for c in paso["citas"]:
            c["grail"] = ids.get(c["evento"])
    if not filas or len(ids)!=len(filas):
        informe["incertidumbres"].append("Hay fuentes locales sin lectura confirmada de GRAIL.")


def indicios(informe):
    anterior,actual = informe["pasos"]
    def cambio(k):
        return anterior[k] is not None and actual[k] is not None and anterior[k]!=actual[k]
    opciones = {}
    if informe["tipo"]=="margen" or cambio("costo"):
        opciones["administracion"] = "Varió el margen o el costo proyectado."
    if informe["tipo"] in ("plazo","ruta","contrato") or cambio("fin") or cambio("holgura"):
        opciones["direccion"] = "Cambió el programa, la holgura o la meta contractual."
    if cambio("personal"):
        opciones["terreno"] = "Las actas registran un cambio de dotación."
    if cambio("suministro") or actual["suministro"] in ("pendiente","sin confirmar"):
        opciones["bodega"] = "Hay un cambio o un pendiente en el suministro."
    return opciones


def resolver(informe,flash,revisar):
    tipo = informe["tipo"]
    plan = PLAN[tipo]
    motivos = indicios(informe)
    opciones = [k for k in plan if k in motivos]
    llamadas = []
    modo = "Reglas locales"
    indice = 0
    propuesta = []
    if flash:
        try:
            revisar()
            r = gateway.solicitar("deepseek",
                'Elige los gemelos para investigar la alerta. Devuelve JSON {"consultar":["direccion"]}. '
                'Roles disponibles: direccion, terreno, administracion, bodega.',
                json.dumps(dict(alerta=informe["titulo"],indicios=motivos),ensure_ascii=False),
                {"type":"object"},registro=llamadas)
            roles = r.get("consultar") if isinstance(r,dict) else None
            if not (isinstance(roles,list) and 1<=len(roles)<=4 and all(isinstance(k,str) and k in ROLES for k in roles)
                    and len(set(roles))==len(roles)):
                raise gateway.NoDisponible()
            propuesta = roles
            plan = list(dict.fromkeys(roles+PLAN[tipo]))
            revisar()
            opciones = [k for k in plan if k in motivos]
            contexto = dict(alerta=informe["titulo"],hipotesis=[PREGUNTAS[k] for k in opciones],
                            cortes=[dict(fecha=p["fecha"],gemelos={k:p["fichas"][k] for k in plan})
                                    for p in informe["pasos"]])
            r = gateway.solicitar("deepseek",
                'Contrasta los dos cortes. Elige la hipótesis que conviene comprobar primero. '
                'Usa índice desde cero. Devuelve solo JSON {"indice":0}.',
                json.dumps(contexto,ensure_ascii=False),{"type":"object"},registro=llamadas)
            n = r.get("indice") if isinstance(r,dict) else None
            if type(n) is not int or not 0<=n<len(opciones):
                raise gateway.NoDisponible()
            indice = n
            modo = gateway.nombre_modelo(llamadas)
        except gateway.NoDisponible:
            modo = "Servicio sin respuesta válida · reglas locales"
            plan = PLAN[tipo]
            opciones = [k for k in plan if k in motivos]
    for paso in informe["pasos"]:
        paso["fichas"] = {k:paso["fichas"][k] for k in plan}
    informe.update(plan=plan,propuesta=propuesta,modo=modo,llamadas=llamadas,
                   hipotesis=PREGUNTAS[opciones[indice]],prioridad=opciones[indice],indicio=motivos[opciones[indice]],
                   roles={k:agentes_obra.ROLES[k] for k in plan})
    return informe


def guardar(con,informe):
    con.execute("""INSERT INTO investigaciones_corte(analisis,tipo,informe) VALUES(?,?,?)
        ON CONFLICT(analisis,tipo) DO UPDATE SET informe=excluded.informe,actualizado=CURRENT_TIMESTAMP""",
        (informe["analisis"],informe["tipo"],json.dumps(informe)))


def automaticas(con,oid,analisis,alertas):
    for alerta in alertas:
        if con.execute("SELECT 1 FROM investigaciones_corte WHERE analisis=? AND tipo=?",
                       (analisis,alerta["tipo"])).fetchone():
            continue
        informe,_ = cargar(con,oid,analisis,alerta["tipo"])
        informe["incertidumbres"].append("Análisis local. Usa Contrastar con GRAIL para verificar los respaldos.")
        guardar(con,resolver(informe,False,None))


def operar(b,sid):
    import gestion
    exigir(isinstance(b,dict),"Solicitud inválida.")
    oid,aid = numero(b.get("id"),1),numero(b.get("analisis"),1)
    rev = numero(b.get("revision"),1)
    tipo,accion = b.get("tipo"),b.get("accion")
    exigir(isinstance(tipo,str) and tipo in PLAN and accion in ("ver","local","flash"),"Revisa la alerta.")
    flash = accion=="flash"

    def validar(con):
        u = gestion.actual(con,sid)
        gestion.permitir(u,"Inicia sesión.",401)
        gestion.permitir(gestion.acceso(u,oid) and (not flash or u["rol"]!="lector"))
        fila = con.execute("""SELECT p.revision FROM proyectos p JOIN analisis_cortes a ON p.id=a.obra
            WHERE p.id=? AND a.id=? AND p.archivada=0""",(oid,aid)).fetchone()
        gestion.permitir(fila and fila[0]==rev,"La obra cambió. Actualiza el Controller.",409)
        if flash:
            exigir(b.get("consentimiento") is True,"Autoriza el envío de indicadores al servicio externo.")
        return u

    def revisar():
        with closing(gestion.conectar()) as con:
            validar(con)

    with closing(gestion.conectar()) as con:
        con.execute("BEGIN")
        u = validar(con)
        if accion=="ver":
            fila = con.execute("SELECT informe,actualizado FROM investigaciones_corte WHERE analisis=? AND tipo=?",
                               (aid,tipo)).fetchone()
            exigir(fila,"Esta alerta no está disponible.")
            return dict(json.loads(fila[0]),actualizado=fila[1])
        informe,filas = cargar(con,oid,aid,tipo)
    contrastar(informe,filas)
    resolver(informe,flash,revisar)
    with closing(gestion.conectar()) as con,con:
        con.execute("BEGIN IMMEDIATE")
        validar(con)
        # La consulta local de un lector no modifica el expediente compartido.
        if u["rol"]!="lector":
            if flash:
                con.execute("INSERT INTO ejecuciones_corte(analisis,tipo,autor,informe) VALUES(?,?,?,?)",
                            (aid,tipo,u["id"],json.dumps(informe)))
            guardar(con,informe)
    return informe
