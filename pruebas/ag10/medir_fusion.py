"""Mide el buscador completo con las preguntas, permisos y relevancias de AG10 (Linux)."""

import json
from math import log2
from statistics import mean
from unittest.mock import patch

import comparar_indice
import evaluar


def calidad(obligatorias, recuperadas, k=10):
    """Cada fuente cuenta una vez, aunque se recuperen varios de sus fragmentos."""
    pendientes = set(obligatorias)
    ideal = sum(1 / log2(i + 2) for i in range(min(k, len(pendientes))))
    rr = dcg = 0
    for i, fuente in enumerate(recuperadas[:k], 1):
        if fuente in pendientes:
            rr = rr or 1 / i
            dcg += 1 / log2(i + 1)
            pendientes.remove(fuente)
    return rr, dcg / ideal


def medir():
    pares = []
    reordenadas = 0
    recuperar = evaluar.indice_grail.recuperar

    def observar(*args, **kwargs):
        nonlocal reordenadas
        r = recuperar(*args, **kwargs)
        reordenadas += int(any("logit" in e.get("procedencia", {}) for e in r["evidencias"]))
        return r

    def registrar(caso, resultado):
        if caso["obligatorias"]:
            pares.append(calidad(caso["obligatorias"], resultado["fuentes"]))

    with patch.object(evaluar.indice_grail, "recuperar", observar):
        informe = comparar_indice.medir(registrar)
    rr, ndcg = zip(*pares)
    return dict(
        informe,
        consultas_con_relevancia=len(pares),
        reordenadas=reordenadas,
        MRR10=round(mean(rr), 4),
        nDCG10=round(mean(ndcg), 4),
    )


if __name__ == "__main__":
    print(json.dumps(medir(), ensure_ascii=False, indent=2))
