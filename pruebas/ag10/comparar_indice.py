"""Compara una versión del índice por proceso, incluyendo SDK y modelo frío."""
import asyncio
import json
import os
import resource
import statistics
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import evaluar


def medir(observar=None):
    corpus, casos = evaluar.preparar()
    resultados, tiempos = [], []
    with TemporaryDirectory() as ruta, patch.dict(os.environ, {"OBRA_DB": str(Path(ruta)/"ensayo.db")}):
        asyncio.run(evaluar.poblar(corpus))
        for caso in casos:
            inicio = time.perf_counter()
            filas, estado = evaluar.recuperar(caso)
            tiempos.append(1000*(time.perf_counter()-inicio))
            resultados.append(evaluar.medir(caso, corpus, filas, estado))
            if observar:
                observar(caso, resultados[-1])
    return dict(indice=evaluar.indice_grail.EMBEDDING, resumen=evaluar.resumen(resultados),
                fria_ms=round(tiempos[0], 1), mediana_ms=round(statistics.median(tiempos), 1),
                media_ms=round(statistics.mean(tiempos), 1), p95_ms=round(sorted(tiempos)[94], 1),
                rss_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024, 1))


if __name__ == "__main__":
    print(json.dumps(medir(), ensure_ascii=False, indent=2))
