"""RRF por fragmento autorizado y reordenamiento opcional en CPU, sin red."""

import logging
import math
import os
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from threading import Lock

# Las listas son cortas. Se favorecen los primeros puestos frente a vecinos del grafo.
K = 5
_turno = Lock()
_cpu = ThreadPoolExecutor(max_workers=1, thread_name_prefix="grail-rerank")


@lru_cache(maxsize=1)
def _cargar(ruta):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    raiz = Path(ruta)
    tokenizador = Tokenizer.from_file(str(raiz / "tokenizer.json"))
    tokenizador.enable_truncation(max_length=192)
    tokenizador.enable_padding(pad_id=1, pad_token="<pad>")
    opciones = ort.SessionOptions()
    opciones.intra_op_num_threads = 2
    modelo = ort.InferenceSession(
        str(raiz / "model_quint8_avx2.onnx"), opciones, providers=["CPUExecutionProvider"]
    )
    return tokenizador, modelo


def _puntuar(ruta, consulta, candidatos):
    import numpy as np

    tokenizador, modelo = _cargar(ruta)
    lote = tokenizador.encode_batch([(consulta, c["texto"][:4096]) for c in candidatos])
    entradas = {
        "input_ids": np.asarray([e.ids for e in lote], dtype=np.int64),
        "attention_mask": np.asarray([e.attention_mask for e in lote], dtype=np.int64),
    }
    return modelo.run(None, entradas)[0].reshape(-1).tolist()


def _lote(ruta, consulta, candidatos):
    try:
        return _puntuar(ruta, consulta, candidatos)
    finally:
        _turno.release()


def _reordenar(consulta, orden):
    ruta = os.getenv("ODINIA_RERANKER")
    if not ruta or len(orden) < 2:
        return
    # Un único lote por proceso evita multiplicar el consumo o encolar otros turnos.
    try:
        n = min(32, int(os.getenv("ODINIA_RERANK_TOP", "10")), len(orden))
        ms = min(5000, int(os.getenv("ODINIA_RERANK_MS", "500")))
        if n < 2 or ms <= 0:
            return
        if not _turno.acquire(blocking=False):
            return
        try:
            lote = _cpu.submit(_lote, ruta, consulta, orden[:n])
        except RuntimeError:
            _turno.release()
            raise
        scores = lote.result(timeout=ms / 1000)
        if len(scores) != n or not all(map(math.isfinite, scores)):
            return
        for candidato, score in zip(orden, scores):
            candidato["procedencia"]["logit"] = round(score, 5)
        orden[:n] = [orden[i] for i in sorted(range(n), key=scores.__getitem__, reverse=True)]
    except TimeoutError:
        # ONNX puede seguir en CPU. Hasta que termine, otros turnos reciben RRF.
        return
    except Exception as exc:  # noqa: BLE001
        # Los errores del backend opcional pueden incluir entradas o rutas privadas.
        logging.getLogger(__name__).warning("Se mantiene RRF (%s)", type(exc).__name__)


def fusionar(consulta, listas):
    """Solo reordena candidatos de este turno. El modelo no aporta fuentes ni identificadores."""
    candidatos = {}
    for canal, filas in listas.items():
        for rango, fila in enumerate(filas, 1):
            clave = fila["fuente"], fila["fragmento"]
            if clave not in candidatos:
                candidatos[clave] = {**fila, "procedencia": {"rangos": {}, "rrf": 0.0}}
            registro = candidatos[clave]["procedencia"]
            if canal in registro["rangos"]:
                continue
            registro["rangos"][canal] = rango
            registro["rrf"] += (0.2 if canal == "grafo" else 1.0) / (K + rango)
    orden = sorted(candidatos.values(), key=lambda c: -c["procedencia"]["rrf"])
    for candidato in orden:
        candidato["procedencia"]["rrf"] = round(candidato["procedencia"]["rrf"], 8)
    _reordenar(consulta, orden)
    return orden
