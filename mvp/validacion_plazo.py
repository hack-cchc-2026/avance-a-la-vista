"""Seguimiento prospectivo por obra. Nunca reconstruye una predicción tras el cierre."""
from indice_obra import MIN_PRUEBA, VERSION

FUENTES = ("modelo","frecuencia","humano")


def _resumen(filas, fuente):
    pares = [(m[fuente]/100, int(m["cumplida"])) for m in filas]
    bandas = []
    for i in range(5):
        grupo = [(p,y) for p,y in pares if min(int(p*5),4)==i]
        if grupo:
            bandas.append(dict(desde=i*20, casos=len(grupo),
                               prevista=round(100*sum(p for p,_ in grupo)/len(grupo),1),
                               observada=round(100*sum(y for _,y in grupo)/len(grupo),1)))
    return dict(brier=round(sum((p-y)**2 for p,y in pares)/len(pares),5),bandas=bandas)


def evaluar(muestras):
    filas = [m for m in muestras["muestras"] if m.get("sintetico") is muestras["sintetico"]
             and m.get("obra")==muestras["obra"]]
    comunes = [m for m in filas if m["version_modelo"]==VERSION and
               all(m[k] is not None for k in FUENTES)]
    cobertura = {k:sum(m[k] is not None and (k!="modelo" or m["version_modelo"]==VERSION)
                       for m in filas) for k in FUENTES}
    r = dict(experimental=True, modelo=VERSION, cierres=len(filas), cobertura=cobertura,
             comunes=len(comunes), comparacion=None,
             origen="Simulación" if muestras["sintetico"] else "Cartera sin validación independiente")
    if len(comunes)<MIN_PRUEBA or len({m["cumplida"] for m in comunes})<2:
        return dict(r,aviso=f"Para comparar se requieren {MIN_PRUEBA} cierres con los tres pronósticos y ambos resultados.")
    return dict(r,comparacion={k:_resumen(comunes,k) for k in FUENTES},
                aviso="Comparación descriptiva de esta obra. Falta validar con obras independientes.")
