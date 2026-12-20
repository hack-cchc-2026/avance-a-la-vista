"""Rendimiento por hora-persona entre cortes de una misma obra."""
from collections import defaultdict
from decimal import Decimal
import json
import re

import indice_obra
import muestras_obra
from obras import cadena, exigir, numero

VERSION = "productividad-bernoulli-1"
TIPOS = ("Estructuras","Terminaciones","Electricidad","Sanitaria","Excavación",
         "Hormigón","Enfierradura","Moldajes","Albañilería","Pavimentos")
UNIDADES = {"m2":"m²","m²":"m²","m3":"m³","m³":"m³","m":"m","ml":"m",
            "kg":"kg","t":"t","un":"un"}


def positivo(valor):
    exigir(re.fullmatch(r"[0-9]{1,8}(?:[.,][0-9]{1,4})?",str(valor)),
           "Ingresa un valor positivo con hasta cuatro decimales.")
    n = Decimal(str(valor).replace(",","."))
    exigir(n>0,"El rendimiento y las horas deben ser positivos.")
    return n


def grupos(con,oid,*,hasta_evento=None):
    origen = muestras_obra.sintetico(con,oid)
    grupos = defaultdict(list)
    promesas = {}
    for evento,k,tipo,texto in con.execute("""SELECT id,partida,tipo,resumen FROM memoria_obra
            WHERE obra=? AND tipo IN ('promesa','productividad') AND (? IS NULL OR id<=?)
            ORDER BY id""",(oid,hasta_evento,hasta_evento)):
        d = json.loads(texto)
        if tipo=="promesa":
            a = d.get("productividad")
            if not a or d.get("sintetico") is not origen or a["modelo"]!=VERSION:
                continue
            fila = dict(id=evento,desde=d["corte"],emision=a,medicion=None)
            grupos[a["tipo"],a["unidad"]].append(fila)
            promesas[k,evento] = fila
        else:
            fila = promesas.pop((k,d["promesa"]),None)
            if fila and fila["desde"]<d["corte"]:
                fila.update(medicion=d,evento=evento)
    return grupos


def evaluar(filas):
    cerradas = [f for f in filas if f["medicion"]]
    observaciones = [(f["id"],f["evento"],f["emision"]["variables"],int(f["medicion"]["cumple"]))
                     for f in cerradas]
    n = len(cerradas)
    r = dict(medidas=n,total=len(filas),indice=None,
             error=round(sum(f["medicion"]["error"] for f in cerradas)/n,4) if n else None,
             frecuencia=round(100*sum(x[3] for x in observaciones)/n,1) if n else None)
    pares = [(f["emision"].get("indice"),f["emision"].get("frecuencia"),int(f["medicion"]["cumple"]))
             for f in cerradas if f["emision"].get("indice") is not None
             and f["emision"].get("frecuencia") is not None]
    r["comparables"] = len(pares)
    if len(pares)>=indice_obra.MIN_PRUEBA and len({p[2] for p in pares})==2:
        r["emitidos"] = {k:round(sum((p[i]/100-p[2])**2 for p in pares)/len(pares),5)
                         for i,k in enumerate(("modelo","frecuencia"))}
    if n<indice_obra.MIN_ENTRENO+indice_obra.MIN_PRUEBA:
        return dict(r,aviso="Sin estimación. Se necesitan 40 mediciones compatibles.")
    prueba = observaciones[-max(indice_obra.MIN_PRUEBA,n//4):]
    limite = cerradas[-len(prueba)]["desde"]
    base = [x for f,x in zip(cerradas,observaciones)
            if x[1]<prueba[0][0] and f["medicion"]["corte"]<limite]
    r.update(entrenamiento=len(base),prueba=len(prueba))
    if len(base)<indice_obra.MIN_ENTRENO or any(len({x[3] for x in g})<2 for g in (base,prueba)):
        return dict(r,aviso="Sin estimación. Faltan cierres previos o variedad de resultados.")
    modelo = indice_obra.entrenar(base)
    media = sum(x[3] for x in base)/len(base)
    r["brier"] = round(sum((indice_obra.predecir(modelo,x)-y)**2 for _,_,x,y in prueba)/len(prueba),5)
    r["referencia"] = round(sum((media-y)**2 for _,_,_,y in prueba)/len(prueba),5)
    if r["brier"]>=r["referencia"]:
        return dict(r,aviso="Sin estimación. No mejora la frecuencia histórica.")
    return dict(r,habilitado=True,aviso="Modelo experimental habilitado para nuevas promesas.")


def emitir(con,b,p,d):
    if "productividad" not in b:
        return
    a = b["productividad"]
    exigir(d["corte"] and isinstance(a,dict),"Registra un corte fechado para comprometer rendimiento.")
    tipo = a.get("tipo")
    unidad = UNIDADES.get(p["unidad"].lower())
    exigir(tipo in TIPOS and unidad,"Elige una especialidad y una unidad física compatible.")
    meta = positivo(a.get("meta"))
    previo = positivo(a.get("previo"))
    hasta = d.get("conocimiento",{}).get("hasta_evento")
    filas = grupos(con,b["id"],hasta_evento=hasta).get((tipo,unidad),[])
    anteriores = [f for f in filas if f["medicion"] and f["medicion"]["corte"]<d["corte"]]
    r = evaluar(anteriores)
    x = [int(previo>=meta),int(previo*10>=meta*12),int(p["avance"]>0),d["variables"][3]]
    if r.get("habilitado"):
        base = [(f["id"],f["evento"],f["emision"]["variables"],int(f["medicion"]["cumple"]))
                for f in anteriores]
        r["indice"] = round(100*indice_obra.predecir(indice_obra.entrenar(base),x),1)
    d["productividad"] = dict(r,modelo=VERSION,tipo=tipo,unidad=unidad,meta=float(meta),
                              previo=float(previo),avance=p["avance"],variables=x)


def pendiente(registros):
    for r in registros:
        if r["tipo"]=="productividad":
            return None
        if r["tipo"]=="promesa":
            return r if "productividad" in r["datos"] else None


def medir(con,b,p,registros):
    promesa = pendiente(registros)
    exigir(promesa and promesa["id"]==numero(b.get("promesa"),1),"Revisa la promesa pendiente de medición.")
    d = promesa["datos"]
    a = d["productividad"]
    corte = muestras_obra.fecha_corte(con,b["id"],b["revision"])
    exigir(corte and corte>d["corte"],"La medición requiere un corte posterior.")
    exigir(p["cantidad"]==d["cantidad"] and UNIDADES.get(p["unidad"].lower())==a["unidad"],
           "Cambió el alcance de la partida.")
    cantidad = p["avance"]-a["avance"]
    exigir(numero(b.get("produccion"))==cantidad,"La producción del período no coincide con el avance entre cortes.")
    hh = positivo(b.get("horas"))
    real = Decimal(cantidad)/hh
    meta = Decimal(str(a["meta"]))
    cumple = real>=meta
    datos = dict(promesa=promesa["id"],tipo=a["tipo"],unidad=a["unidad"],desde=d["corte"],
                 corte=corte,produccion=cantidad,horas=float(hh),meta=a["meta"],real=float(real),
                 error=float(abs(real-meta)),cumple=cumple,estado="cumplida" if cumple else "bajo meta")
    return datos,dict(evidencia=cadena(b.get("evidencia"),3,300))


def estado(con,oid,p,registros):
    filas = grupos(con,oid)
    return dict(tipos=TIPOS,unidad=UNIDADES.get(p["unidad"].lower()),pendiente=pendiente(registros),
                grupos=[dict(tipo=t,unidad=u,**evaluar(fs)) for (t,u),fs in sorted(filas.items())])
