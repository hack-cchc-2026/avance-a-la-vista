"""Probabilidad experimental de terminar la partida dentro del presupuesto de emisión."""
import json

import indice_obra
import muestras_obra
from obras import cadena, exigir, numero

VERSION = "costo-bernoulli-1"
MAX_BRECHA = 0.20


def historial(con,oid,*,hasta_evento=None):
    origen = muestras_obra.sintetico(con,oid)
    filas = con.execute("""SELECT id,partida,tipo,resumen FROM memoria_obra
        WHERE obra=? AND tipo IN ('promesa','costo_final') AND (? IS NULL OR id<=?)
        ORDER BY id""",(oid,hasta_evento,hasta_evento))
    promesas = {}
    casos = []
    for evento,k,tipo,texto in filas:
        d = json.loads(texto)
        if tipo=="promesa":
            if d.get("sintetico") is origen and d.get("costo",{}).get("modelo")==VERSION:
                promesas[(k,evento)] = d
            continue
        pid = d["promesa"]
        emision = promesas.pop((k,pid),None)
        if not emision or not emision["corte"] < d["corte"]:
            continue
        c = emision["costo"]
        casos.append(dict(partida=k,promesa=pid,evento=evento,desde=emision["corte"],hasta=d["corte"],
                          variables=c["variables"],cumple=int(d["real"]<=c["presupuesto"]),
                          indice=c["indice"],frecuencia=c["historico"]))
    return casos


def metricas(pares):
    bandas = []
    for i in range(5):
        grupo = [(p,y) for p,y in pares if min(int(p*5),4)==i]
        if grupo:
            n = len(grupo)
            prevista = sum(p for p,_ in grupo)/n
            observada = sum(y for _,y in grupo)/n
            bandas.append(dict(desde=20*i,casos=n,prevista=round(prevista*100,1),
                               observada=round(observada*100,1),brecha=abs(prevista-observada)))
    return dict(brier=round(sum((p-y)**2 for p,y in pares)/len(pares),5),bandas=bandas)


def evaluar(casos):
    # Cada fila empareja el evento de emisión con su verificación financiera.
    n = len(casos)
    r = dict(modelo=VERSION,indice=None,verificadas=n,experimental=True,
             historico=round(100*sum(c["cumple"] for c in casos)/n,1) if n else None)
    if n<indice_obra.MIN_ENTRENO+indice_obra.MIN_PRUEBA:
        return dict(r,aviso="Se requieren al menos 40 costos finales verificados en esta obra.")
    orden = sorted(casos,key=lambda c:c["promesa"])
    prueba = orden[-max(indice_obra.MIN_PRUEBA,n//4):]
    base = [c for c in orden if c["evento"]<prueba[0]["promesa"] and c["hasta"]<prueba[0]["desde"]]
    r.update(entrenamiento=len(base),prueba=len(prueba))
    if len(base)<indice_obra.MIN_ENTRENO or any(len({c["cumple"] for c in g})<2 for g in (base,prueba)):
        return dict(r,aviso="Faltan cierres anteriores a la prueba o variedad de resultados.")
    modelo = entrenar(base)
    media = sum(c["cumple"] for c in base)/len(base)
    pares = [(indice_obra.predecir(modelo,c["variables"]),c["cumple"]) for c in prueba]
    r.update(metricas(pares),referencia=round(sum((media-y)**2 for _,y in pares)/len(pares),5))
    if r["brier"]>=r["referencia"]:
        return dict(r,aviso="El índice no mejora la frecuencia histórica.")
    if any(b["brecha"]>MAX_BRECHA for b in r["bandas"]):
        return dict(r,aviso="La brecha de calibración supera 20 puntos en una banda.")
    return dict(r,habilitado=True,aviso="Estimación experimental por obra, sin validación independiente.")


def entrenar(casos):
    return indice_obra.entrenar([(c["promesa"],c["evento"],c["variables"],c["cumple"]) for c in casos])


def emitir(con,oid,p,d):
    presupuesto = p["precio"]*p["cantidad"]
    if not d["corte"] or not presupuesto:
        return
    previsto = d.get("decision",{}).get("costo_previsto",p["real"]+p["pendiente"])
    x = [int(previsto>presupuesto),int(p["real"]>p["avance"]*p["precio"]),
         int(p["avance"]*2>=p["cantidad"]),d["variables"][0],d["variables"][3]]
    hasta = d.get("conocimiento",{}).get("hasta_evento")
    casos = [c for c in historial(con,oid,hasta_evento=hasta) if c["hasta"]<d["corte"]]
    r = evaluar(casos)
    if p["real"]>presupuesto:
        r.update(habilitado=False,aviso="El costo ya registrado supera el presupuesto de emisión.")
    elif r.get("habilitado"):
        r["indice"] = round(100*indice_obra.predecir(entrenar(casos),x),1)
    d["costo"] = dict(r,presupuesto=presupuesto,real=p["real"],previsto=previsto,variables=x)


def pendiente(registros):
    for r in registros:
        if r["tipo"]=="costo_final":
            return None
        if r["tipo"]=="promesa":
            return r if "costo" in r["datos"] else None


def verificar(con,b,p,registros):
    promesa = pendiente(registros)
    exigir(promesa and promesa["id"]==numero(b.get("promesa"),1),"Revisa la última promesa de la partida.")
    d = promesa["datos"]
    c = d["costo"]
    corte = muestras_obra.fecha_corte(con,b["id"],b["revision"])
    exigir(corte and corte>d["corte"],"Registra un corte posterior al compromiso.")
    exigir(p["cantidad"]==d["cantidad"] and p["unidad"]==d["unidad"],"Cambió el alcance de la partida.")
    exigir(p["avance"]==p["cantidad"] and p["pendiente"]==0,"Falta completar el avance o liquidar el saldo.")
    exigir(p["real"]>=c["real"] and numero(b.get("real"))==p["real"],"El costo final no coincide con la ficha o disminuyó.")
    desvio = p["real"]-c["presupuesto"]
    return dict(promesa=promesa["id"],corte=corte,real=p["real"],presupuesto=c["presupuesto"],
                desvio=desvio,estado="dentro del presupuesto" if desvio<=0 else "sobrecosto"),dict(
                    evidencia=cadena(b.get("evidencia"),3,300))


def estado(con,oid):
    casos = historial(con,oid)
    r = evaluar(casos)
    comunes = [c for c in casos if c["indice"] is not None and c["frecuencia"] is not None]
    r["comparables"] = len(comunes)
    if len(comunes)>=indice_obra.MIN_PRUEBA and len({c["cumple"] for c in comunes})==2:
        r["emitidos"] = {k:metricas([(c[k]/100,c["cumple"]) for c in comunes])
                         for k in ("indice","frecuencia")}
    return r
