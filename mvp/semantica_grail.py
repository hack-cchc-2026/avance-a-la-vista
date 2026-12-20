"""Embeddings E5 multilingües locales y opcionales. Sin descarga ni proveedor."""
from functools import lru_cache
import os
from pathlib import Path


def _revision(ruta):
    """Distingue reemplazos locales sin volver a leer todos los pesos por búsqueda."""
    archivos = []
    for nombre in ("tokenizer.json", "model_quantized.onnx"):
        info = (ruta / nombre).stat()
        archivos.append((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns))
    return ruta, tuple(archivos)


@lru_cache(maxsize=1)
def _modelo(revision):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    ruta, _ = revision
    tokenizador = Tokenizer.from_file(str(ruta / "tokenizer.json"))
    tokenizador.enable_truncation(max_length=256)
    opciones = ort.SessionOptions()
    opciones.intra_op_num_threads = 2
    opciones.inter_op_num_threads = 1
    sesion = ort.InferenceSession(str(ruta / "model_quantized.onnx"), opciones,
                                  providers=["CPUExecutionProvider"])
    return tokenizador, sesion


@lru_cache(maxsize=2048)
def _pasaje(proyecto, revision, contenido):
    return _codificar(revision, "passage: " + contenido)


def _codificar(revision, texto):
    import numpy as np

    tokenizador, sesion = _modelo(revision)
    tokens = tokenizador.encode(texto)
    campos = {"input_ids": tokens.ids, "attention_mask": tokens.attention_mask,
              "token_type_ids": tokens.type_ids}
    entradas = {k: np.asarray([v], dtype=np.int64) for k, v in campos.items()}
    # No se añade padding. Todos los tokens participan en el promedio.
    vector = sesion.run(["last_hidden_state"], entradas)[0][0].mean(axis=0)
    norma = np.linalg.norm(vector)
    if not np.isfinite(norma) or not norma:
        raise ValueError("Vector local inválido")
    return vector / norma


def reconstruir():
    _modelo.cache_clear()
    _pasaje.cache_clear()


def similitudes(proyecto, consulta, textos):
    direccion = os.getenv("ODINIA_E5")
    if not direccion or not textos:
        return [], "desactivada" if not direccion else "sin_candidatos"
    try:
        ruta = Path(direccion).resolve()
        revision = _revision(ruta)
        consulta_v = _codificar(revision, "query: " + consulta)
        valores = [float(consulta_v @ _pasaje(proyecto, revision, t[:1800])) for t in textos]
        if _revision(ruta) != revision:
            return [], "no_disponible"
        return valores, "multilingual-e5-small"
    except Exception:
        # Dependencias opcionales o pesos locales ausentes/dañados. Nunca mezclar resultados parciales.
        return [], "no_disponible"
