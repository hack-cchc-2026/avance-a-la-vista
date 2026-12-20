"""Estado derivado del historial inmutable de una obra y partida."""
from obras import cadena, exigir


def reemplazos(registros):
    return {r["datos"]["sustituye"]:r["id"] for r in registros
            if r["tipo"] in ("acta","anulacion") and r["datos"].get("sustituye")}


def vigentes(registros):
    anteriores = reemplazos(registros)
    return [r for r in registros if r["tipo"]=="acta" and r["id"] not in anteriores]


def conflictos(registros):
    # La posición de una diferencia es estable dentro del evento de alta.
    cambios = reemplazos(registros)
    eventos = {}
    for r in reversed(registros):
        if r["tipo"] in ("solicitud","resolucion"):
            eventos.setdefault(r["datos"]["clave"],[]).append(r)
    for r in registros:
        if r["tipo"]!="acta":
            continue
        for i,x in enumerate(r["datos"]["diferencias"]):
            clave = f"{r['id']}-{i}"
            historial = eventos.get(clave,[])
            sustituida = cambios.get(r["id"]) or cambios.get(x["anterior"])
            estado = historial[-1]["datos"]["estado"] if historial else "pendiente"
            yield dict(clave=clave,actual=r["id"],corte=r["datos"]["corte"],dato=x,
                       estado="sustituida" if sustituida else estado,
                       sustituta=sustituida,historial=historial)


def activos(registros):
    return (x for x in conflictos(registros) if x["estado"] in ("pendiente","solicitada"))


def movimiento(b,registros):
    clave = cadena(b.get("clave"),3,40)
    caso = next((x for x in activos(registros) if x["clave"]==clave),None)
    solicitar = b["accion"]=="solicitud"
    exigir(caso and caso["estado"]==("pendiente" if solicitar else "solicitada"),
           "La diferencia no está disponible para esta acción.")
    dato = caso["dato"]
    datos = dict(clave=clave,estado="solicitada" if solicitar else "resuelta",
                 fuentes=[dato["anterior"],caso["actual"]],campo=dato["campo"],
                 referencias=[dato["ref_anterior"],dato["ref"]])
    local = dict(motivo=cadena(b.get("motivo"),5,300))
    if solicitar:
        local["destinatario"] = cadena(b.get("destinatario"),2,100)
    else:
        datos["solicitud"] = caso["historial"][0]["id"]
        local["respaldo"] = cadena(b.get("respaldo"),3,300)
    return datos,local
