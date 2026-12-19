"""Resultados observados de decisiones de una partida. No estima efectos causales."""
from collections import Counter, defaultdict
from datetime import date
from statistics import median

MIN_CASOS = 5
TIPOS = ("refuerzo", "suministro", "secuencia", "mantener")


def dias(fin, referencia):
    return (date.fromisoformat(fin) - date.fromisoformat(referencia)).days


def detalle(m):
    """Diferencia positiva significa más días o más gasto que el escenario indicado."""
    d = m["decision"]
    real = m["costo_real"]
    # En un incumplimiento solo consta la fecha de verificación.
    fin = m["fecha"] if m["cumplida"] else None
    return dict(promesa=m["promesa"], resultado=m["resultado"], tipo=d["tipo"],
                recomendacion=d["recomendacion"], evidencia=m["evidencia"],
                corte=m["corte"], revision=m["revision"], cumplida=m["cumplida"],
                verificacion=m["fecha"], fin_real=fin, costo_real=real,
                fin_base=d["fin_base"], fin_previsto=d["fin_previsto"],
                costo_base=d["costo_base"], costo_previsto=d["costo_previsto"],
                dias_vs_base=dias(fin,d["fin_base"]) if fin else None,
                dias_vs_prevision=dias(fin,d["fin_previsto"]) if fin else None,
                costo_vs_base=real-d["costo_base"] if real is not None else None,
                costo_vs_prevision=real-d["costo_previsto"] if real is not None else None)


def agrupar(casos):
    costos = [x["costo_vs_prevision"] for x in casos if x["costo_vs_prevision"] is not None]
    cumplidas = sum(x["cumplida"] for x in casos)
    return dict(tipo=casos[0]["tipo"], n=len(casos), cumplidas=cumplidas,
                tasa=round(100*cumplidas/len(casos),1) if len(casos)>=MIN_CASOS else None,
                costos=len(costos), mediana_desvio=median(costos) if len(costos)>=MIN_CASOS else None,
                casos=sorted(casos,key=lambda x:x["resultado"],reverse=True))


def comparar(resumen, partida):
    """Considera solo el alcance vigente y los cierres de la obra ya autorizada."""
    grupos = defaultdict(list)
    excluidas = Counter()
    filas = [m for m in resumen["muestras"] if m["obra"]==resumen["obra"]
             and m["sintetico"] is resumen["sintetico"] and m["partida"]==partida["codigo"]]
    promesas = Counter(m["promesa"] for m in filas)
    resultados = Counter(m["resultado"] for m in filas)
    for m in filas:
        d = m.get("decision")
        if promesas[m["promesa"]]!=1 or resultados[m["resultado"]]!=1:
            excluidas["identificador duplicado"] += 1
        elif not d or d.get("tipo") not in TIPOS:
            excluidas["sin decisión comparable"] += 1
        elif m.get("ejecutada") is not True:
            excluidas["sin ejecución confirmada"] += 1
        elif not m.get("evidencia","").strip() or type(m.get("cumplida")) is not bool:
            excluidas["sin verificación"] += 1
        elif (m.get("unidad"),m.get("cantidad"))!=(partida["unidad"],partida["cantidad"]):
            excluidas["alcance distinto"] += 1
        else:
            grupos[d["tipo"]].append(detalle(m))
    return dict(sintetico=resumen["sintetico"], minimo=MIN_CASOS, cierres=len(filas),
                excluidas=dict(excluidas), grupos=[agrupar(grupos[k]) for k in sorted(grupos)])
