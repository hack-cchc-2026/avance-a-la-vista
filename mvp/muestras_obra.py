"""Decisiones aprobadas y muestras trazables desde la bitácora de una obra."""
import json
from collections import Counter

from obras import cadena, exigir, numero


def sintetico(con, oid):
    if con.execute("SELECT 1 FROM ensayos_semana WHERE obra=?", (oid,)).fetchone():
        return True
    fila = con.execute("SELECT contenido FROM proyectos WHERE id=?", (oid,)).fetchone()
    return bool(fila and "cchc" in json.loads(fila[0]))


def fecha_corte(con, oid, revision):
    fila = con.execute("SELECT datos FROM analisis_cortes WHERE obra=? AND revision=?",
                       (oid, revision)).fetchone()
    return json.loads(fila[0])["fecha"] if fila else None


def emitir(con, b, u, p, datos, local):
    import gestion
    corte = fecha_corte(con, b["id"], b["revision"])
    exigir(not corte or datos["meta"] > corte, "La meta debe ser posterior al corte de emisión.")
    datos.update(corte=corte, sintetico=sintetico(con,b["id"]),
                 cantidad=p["cantidad"], unidad=p["unidad"])
    if b.get("humano_plazo") is not None:
        exigir(corte, "Registra un corte fechado para guardar el pronóstico humano.")
        local["humano_plazo"] = numero(b["humano_plazo"],0,100)
    if not b.get("decision"):
        return
    gestion.permitir(gestion.admin(u), "Solo administración puede aprobar una intervención.")
    exigir(corte, "Registra un corte fechado antes de aprobar la decisión.")
    d = b["decision"]
    exigir(isinstance(d,dict) and d.get("aprobada") is True, "Confirma la aprobación.")
    tipo = d.get("tipo")
    exigir(tipo in ("mantener","refuerzo","suministro","secuencia"), "Revisa la alternativa.")
    previsto = numero(d.get("costo_previsto"), p["real"], 2*10**12)
    base = p["real"]+p["pendiente"]
    if tipo=="mantener":
        exigir(previsto==base and datos["meta"]==p["fin"], "Para mantener el plan usa su costo y fin.")
    datos["decision"] = dict(tipo=tipo, aprobada=True, costo_base=base, costo_previsto=previsto,
                             fin_base=p["fin"], fin_previsto=datos["meta"])
    # La recomendación y los nombres permanecen en SQLite, fuera de GRAIL.
    local["recomendacion"] = cadena(d.get("recomendacion"),3,300)


def verificar(con, b, p, promesa, datos):
    exigir("humano_plazo" not in b,"El pronóstico solo se registra al emitir la promesa.")
    emision = promesa["datos"]
    corte = fecha_corte(con,b["id"],b["revision"])
    if emision.get("corte"):
        exigir(corte and emision["corte"] < datos["fecha"] <= corte,
               "Verifica con un corte posterior a la emisión que cubra la fecha del acta.")
        exigir(emision["cantidad"]==p["cantidad"] and emision["unidad"]==p["unidad"],
               "El alcance cambió. Revisa la cantidad comprometida.")
        if datos["estado"]=="incumplida":
            exigir(datos["fecha"]>=emision["meta"], "La meta aún no vence en el acta.")
    if emision.get("decision"):
        exigir(type(b.get("ejecutada")) is bool, "Indica si se ejecutó la medida.")
        datos["ejecutada"] = b["ejecutada"]
    final = p["avance"]==p["cantidad"] and p["pendiente"]==0
    datos.update(corte=corte, costo_real=p["real"] if final else None)


def resumen(con, oid):
    """Proyección de eventos sin escritura. La clave única es obra + id de promesa."""
    origen = sintetico(con,oid)
    pendientes = {}
    muestras = []
    exclusiones = Counter()
    filas = con.execute("""SELECT id,partida,revision,tipo,resumen,contenido FROM memoria_obra
        WHERE obra=? AND tipo IN ('promesa','resultado') ORDER BY id""",(oid,))
    for evento, partida, revision, tipo, texto, contenido in filas:
        d, local = json.loads(texto), json.loads(contenido)
        if tipo=="promesa":
            pendientes[(partida,evento)] = (revision,d,local)
            continue
        pid = d["promesa"]
        vinculo = pendientes.pop((partida,pid),None)
        if not vinculo:
            exclusiones["duplicado_o_sin_promesa"] += 1
            continue
        rev, emision, inicio = vinculo
        if not emision.get("corte") or not d.get("corte"):
            exclusiones["sin_cortes_fechados"] += 1
            continue
        if (emision.get("sintetico") is not origen or not local.get("evidencia")
                or not emision.get("variables") or rev>=revision
                or not emision["corte"] < d["fecha"] <= d["corte"]):
            exclusiones["sin_respaldo_valido"] += 1
            continue
        decision = emision.get("decision")
        if decision:
            decision = dict(decision,recomendacion=inicio["recomendacion"])
        previsto = emision.get("pronostico",{})
        muestras.append(dict(obra=oid, partida=partida, promesa=pid, resultado=evento,
            humano=inicio.get("humano_plazo"), modelo=previsto.get("indice"),
            frecuencia=previsto.get("historico"), version_modelo=previsto.get("modelo"),
            sintetico=origen, corte=emision["corte"], revision=rev, meta=emision["meta"],
            cantidad=emision["cantidad"], unidad=emision["unidad"], variables=emision["variables"],
            conocimiento=emision.get("conocimiento"),
            decision=decision, fecha=d["fecha"], cumplida=d["estado"]=="cumplida",
            evidencia=local["evidencia"], costo_real=d.get("costo_real"), ejecutada=d.get("ejecutada"),
            corte_cierre=d["corte"], revision_cierre=revision))
    if pendientes:
        exclusiones["pendiente_de_acta"] = len(pendientes)
    return dict(obra=oid, sintetico=origen, muestras=muestras, exclusiones=dict(exclusiones))
