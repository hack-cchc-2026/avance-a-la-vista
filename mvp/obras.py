"""Validación y cálculo de obras propias, independientes del escenario DEMO-01."""
from datetime import date, timedelta
from graphlib import CycleError, TopologicalSorter
import re


def exigir(condicion, mensaje):
    if not condicion:
        raise ValueError(mensaje)


def cadena(valor, minimo=0, maximo=100):
    exigir(isinstance(valor,str) and valor.isprintable() and minimo<=len(valor.strip())<=maximo,
           f"Usa texto de {minimo} a {maximo} caracteres.")
    return valor.strip()


def numero(valor, minimo=0, maximo=10**12):
    exigir(type(valor) is int and minimo<=valor<=maximo, f"Se requiere un entero entre {minimo} y {maximo}.")
    return valor


def validar(b):
    exigir(isinstance(b,dict),"Ficha inválida.")
    obra = {k:cadena(b.get(k,""),2 if k=="nombre" else 0) for k in ("nombre","ubicacion","responsable")}
    for k in ("inicio","termino"):
        dia = date.fromisoformat(cadena(b.get(k),10,10))
        exigir(1900<=dia.year<=2200,"Revisa las fechas de la obra.")
        obra[k] = dia.isoformat()
    exigir(obra["inicio"]<=obra["termino"],"El término es anterior al inicio.")
    for k in ("contrato","generales"):
        obra[k] = numero(b.get(k))
    filas = b.get("partidas")
    exigir(isinstance(filas,list) and len(filas)<=1000,"Se admiten hasta 1.000 partidas por obra.")
    items = {}
    for f in filas:
        exigir(isinstance(f,dict),"Partida inválida.")
        codigo = cadena(f.get("codigo"),1,20).upper()
        exigir(re.fullmatch("[A-Z0-9_-]+",codigo) and codigo not in items,"Código inválido o repetido · "+codigo)
        p = dict(codigo=codigo,actividad=cadena(f.get("actividad"),1),unidad=cadena(f.get("unidad"),1,12))
        for k in ("cantidad","precio","avance","real","pendiente","dias"):
            p[k] = numero(f.get(k),int(k in ("cantidad","dias")),3650 if k=="dias" else 10**12)
        exigir(p["avance"]<=p["cantidad"],"El avance supera la cantidad en "+codigo)
        exigir(p["cantidad"]*p["precio"]<=10**15,"Presupuesto excesivo en "+codigo)
        pre = f.get("pre",[])
        exigir(isinstance(pre,list) and len(pre)<=1000,"Revisa las predecesoras.")
        p["pre"] = list(dict.fromkeys(cadena(x,1,20).upper() for x in pre))
        if "desfase" in f:
            p["desfase"] = numero(f["desfase"],-36500,36500)
        items[codigo] = p
    red = {k:p["pre"] for k,p in items.items()}
    for k,deps in red.items():
        exigir(all(d in items for d in deps),"Predecesora inexistente en "+k)
    try:
        orden = list(TopologicalSorter(red).static_order())
    except CycleError:
        raise ValueError("Hay un ciclo en las dependencias de las partidas.") from None
    fin = {}
    inicio = date.fromisoformat(obra["inicio"])
    for k in orden:
        p = items[k]
        desde = max((fin[d] for d in red[k]),default=0)+p.get("desfase",0)
        exigir(desde>=0,"El desfase sitúa la actividad antes del inicio de obra.")
        fin[k] = desde+p["dias"]
        exigir(fin[k]<=36500,"El programa supera 100 años.")
        p.update(inicio=str(inicio+timedelta(days=desde)),fin=str(inicio+timedelta(days=fin[k]-1)))
    plazo = max(fin.values(),default=0)
    entrega = inicio+timedelta(days=max(0,plazo-1))
    # Recorrido inverso para calcular holguras contra el final del programa.
    limites = dict.fromkeys(items,plazo)
    for k in reversed(orden):
        p = items[k]
        p["holgura"] = limites[k]-fin[k]
        for pre in p["pre"]:
            limites[pre] = min(limites[pre],limites[k]-p["dias"]-p.get("desfase",0))
    partidas = list(items.values())
    presupuesto = obra["generales"]+sum(p["precio"]*p["cantidad"] for p in partidas)
    exigir(presupuesto<=10**15,"El presupuesto excede el máximo admitido.")
    costo = obra["generales"]+sum(p["real"]+p["pendiente"] for p in partidas)
    ganado = sum(p["precio"]*p["avance"] for p in partidas)
    directo = presupuesto-obra["generales"]
    avance_pct = round(100*ganado/directo,2) if directo else None
    return dict(**obra,avance_pct=avance_pct,partidas=partidas,presupuesto=presupuesto,costo=costo,utilidad=obra["contrato"]-costo,
                entrega=str(entrega) if plazo else None,atraso=max(0,(entrega-date.fromisoformat(obra["termino"])).days))
