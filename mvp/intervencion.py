"""Impacto entre cortes y alternativas de solo lectura para el dueño."""
from datetime import date
import json

from obras import exigir, numero, validar


def variacion(antes, despues):
    dias = (date.fromisoformat(despues["entrega"]) - date.fromisoformat(antes["entrega"])).days
    return dict(dias=dias, utilidad=despues["utilidad"]-antes["utilidad"],
                venta=despues["contrato"]-antes["contrato"], costo=despues["costo"]-antes["costo"])


def impacto(con, oid, tendencia):
    if not tendencia or not tendencia.get("desde"):
        return None
    revisiones = [tendencia["revision_anterior"], tendencia["revision"]]
    cortes = []
    for rev in revisiones:
        fila = con.execute("SELECT contenido FROM cambios WHERE obra=? AND revision=?", (oid,rev)).fetchone()
        obra = json.loads(fila[0])
        cortes.append({k:obra[k] for k in ("entrega","termino","atraso","contrato","utilidad","costo")})
    return dict(antes=cortes[0], despues=cortes[1], **variacion(*cortes))


def parametros(obra, partida, fecha):
    p = next(p for p in obra["partidas"] if p["codigo"] == partida)
    # La duración incluye los días ya transcurridos en los ensayos semanales.
    transcurridos = (date.fromisoformat(fecha)-date.fromisoformat(p["inicio"])).days+1 if fecha else 0
    saldo = p["avance"] < p["cantidad"]
    maximo = max(0,p["dias"]-max(0,transcurridos)-1) if saldo else 0
    return dict(pendiente=p["pendiente"], maximo=maximo, saldo=saldo, holgura=p["holgura"])


def simular(con,b,u):
    import gestion
    import seguimiento
    import tendencias

    oid = numero(b.get("id"),1)
    gestion.permitir(gestion.acceso(u,oid))
    rev = numero(b.get("revision"),1)
    fila = con.execute("SELECT contenido FROM proyectos WHERE id=? AND revision=? AND archivada=0",
                       (oid,rev)).fetchone()
    gestion.permitir(fila,"La obra cambió. Actualiza el informe.",409)
    obra = validar(json.loads(fila[0]))
    codigo = b.get("partida")
    p = next((p for p in obra["partidas"] if p["codigo"]==codigo),None)
    exigir(p is not None,"Revisa la partida.")
    fuente = numero(b.get("fuente"),1)
    actual,huella,informe = seguimiento.analizar(con,oid,obra,date.today().isoformat())[codigo]
    gestion.permitir(actual==fuente and informe["alertas"],"La evidencia cambió. Actualiza el informe.",409)
    caso = seguimiento.anteriores_obra(con,oid).get(codigo)
    if caso and caso["huella"]==huella and caso["estado"]=="revisado":
        raise gestion.Acceso("El caso ya fue revisado. Actualiza el informe.",409)
    if b.get("caso") is not None:
        numero(b["caso"],1)
        gestion.permitir(caso and caso["id"]==b["caso"] and caso["estado"]=="abierto"
                         and caso["huella"]==huella,"El caso cambió. Actualiza el informe.",409)
    tendencia = tendencias.ultimo(con,oid)
    limites = parametros(obra,codigo,tendencia["fecha"] if tendencia else None)
    exigir(limites["saldo"],"La partida está terminada. Revisa el costo real.")
    reducir = numero(b.get("reducir"),0,limites["maximo"])
    pendiente = numero(b.get("pendiente"))
    exigir(reducir or pendiente!=p["pendiente"],"Modifica al menos un supuesto.")
    alternativa = validar(dict(obra,partidas=[
        dict(x,dias=x["dias"]-reducir,pendiente=pendiente) if x is p else x
        for x in obra["partidas"]]))
    nuevas = [x["codigo"] for x,y in zip(alternativa["partidas"],obra["partidas"])
              if not x["holgura"] and y["holgura"]]
    desde = max(p["inicio"],tendencia["fecha"] if tendencia else p["inicio"])
    return dict(id=oid,revision=rev,partida=codigo,fuente=fuente,nuevas=nuevas,
                desde=desde,unidad=p["unidad"],cantidad=p["cantidad"],avance=p["avance"],
                real=p["real"],tope=p["real"]+pendiente,entrega_base=obra["entrega"],
                utilidad_base=obra["utilidad"],
                reducir=reducir,pendiente=pendiente,entrega=alternativa["entrega"],
                atraso=alternativa["atraso"],proyeccion=alternativa["utilidad"],
                **variacion(obra,alternativa))
