"""Una aprobación es la identidad de su tarea. Los cierres son eventos posteriores."""
from datetime import date
import json

import evidencia_obra
from obras import cadena, exigir, numero


def tareas(registros):
    cierres = {}
    sustituidas = evidencia_obra.reemplazos(registros)
    for r in registros:
        if r["tipo"]=="control":
            cierres.setdefault(r["datos"]["decision"],r)
    for r in registros:
        if r["tipo"]!="decision":
            continue
        cierre = cierres.get(r["id"])
        corregida = bool(cierre and cierre["datos"]["acta"] in sustituidas)
        yield dict(decision=r,cierre=None if corregida else cierre,corregida=corregida)


def candidatos(registros,tarea):
    r = tarea["decision"]
    d = r["datos"]
    disputadas = {id_ for c in evidencia_obra.activos(registros)
                  if c["dato"]["campo"] in ("avance","validado","ac_clp")
                  for id_ in (c["actual"],c["dato"]["anterior"])}
    for a in evidencia_obra.vigentes(registros):
        if a["id"]<=r["id"] or a["id"] in disputadas or a["datos"]["corte"]<d["desde"]:
            continue
        hechos = a["datos"]["hechos"]
        # Los controles exigen medición expresa vinculada al costo del acta.
        avance = [h for h in hechos if h["campo"] in ("avance","validado") and h.get("metodo") != "documental"]
        costo = [h for h in hechos if h["campo"]=="ac_clp"]
        if len(avance)!=1 or len(costo)!=1:
            continue
        unidades,real = avance[0]["valor"],costo[0]["valor"]
        if not d["avance"]<=unidades<=d["cantidad"] or real<d["real"]:
            continue
        yield dict(acta=a["id"],fecha=a["datos"]["corte"],avance=unidades,real=real,
                   referencias=[avance[0]["ref"],costo[0]["ref"]])


def estado(registros):
    lista = list(tareas(registros))
    for t in lista:
        t["actas"] = [] if t["cierre"] else list(candidatos(registros,t))
    return lista


def cartera(con,oid):
    filas = con.execute("""SELECT * FROM memoria_obra WHERE obra=? AND tipo IN
        ('decision','control','acta','anulacion','solicitud','resolucion') ORDER BY id DESC""",(oid,))
    grupos = {}
    for r in filas:
        k = r["partida"]
        evento = dict(id=r["id"],tipo=r["tipo"],datos=json.loads(r["resumen"]),autor=r["autor"],
                      fecha=r["fecha"],verificada=bool(r["observacion"]))
        if r["tipo"]=="decision":
            evento.update(json.loads(r["contenido"]))
        grupos.setdefault(k,[]).append(evento)
    return [dict(t,partida=k) for k,grupo in grupos.items() for t in estado(grupo)]


def aprobar(con,b,u):
    import agentes_obra
    import gestion
    import intervencion

    gestion.permitir(gestion.admin(u))
    oid = numero(b.get("id"),1)
    codigo = cadena(b.get("partida"),1,20)
    fuente = numero(b.get("fuente"),1)
    responsable = cadena(b.get("responsable"),2,100)
    fecha = date.fromisoformat(cadena(b.get("fecha"),10,10)).isoformat()
    meta = numero(b.get("meta"),1)
    exigir(b.get("aprobar") is True,"Confirma la aprobación de la intervención.")
    solicitud = dict(revision=numero(b.get("revision"),1),fuente=fuente,
                     reducir=numero(b.get("reducir")),pendiente=numero(b.get("pendiente")),
                     meta=meta,fecha=fecha)
    # BEGIN IMMEDIATE en gestión serializa aprobaciones y reintentos.
    for t in cartera(con,oid):
        if t["partida"]!=codigo:
            continue
        r = t["decision"]
        if r["datos"]["fuente"]==fuente:
            gestion.permitir(all(r["datos"][k]==v for k,v in solicitud.items()) and
                             r["responsable"]==responsable,"Esta entrada ya tiene otra decisión.",409)
            return dict(tarea=r["id"])
        gestion.permitir(t["cierre"],"Cierra primero la tarea pendiente de esta partida.",409)
    sim = intervencion.simular(con,b,u)
    exigir(sim["avance"]<meta<=sim["cantidad"],"La meta acumulada debe superar el avance y respetar la cantidad.")
    exigir(fecha>=sim["desde"],"El control es anterior al inicio o al corte vigente.")
    datos = dict(sim,estado="aprobada",fecha=fecha,meta=meta,caso=b.get("caso"))
    agentes_obra.registrar(con,oid,sim["revision"],codigo,u["usuario"],"decision",datos,
                           dict(responsable=responsable))
    return dict(tarea=con.execute("SELECT last_insert_rowid()").fetchone()[0])


def cerrar(b,registros):
    decision = numero(b.get("decision"),1)
    acta = numero(b.get("acta"),1)
    tarea = next((t for t in tareas(registros) if t["decision"]["id"]==decision and not t["cierre"]),None)
    exigir(tarea,"Selecciona una tarea abierta de la partida.")
    dato = next((a for a in candidatos(registros,tarea) if a["acta"]==acta),None)
    exigir(dato,"Se requiere un acta vigente posterior a la aprobación con avance y costo sin diferencias abiertas.")
    d = tarea["decision"]["datos"]
    cumple = dato["avance"]>=d["meta"] and dato["fecha"]<=d["fecha"] and dato["real"]<=d["tope"]
    return dict(dato,decision=decision,estado="cumplida" if cumple else "incumplida",
                saldo=dato["avance"]-d["meta"],desvio=dato["real"]-d["tope"],
                dias=(date.fromisoformat(dato["fecha"])-date.fromisoformat(d["fecha"])).days)
