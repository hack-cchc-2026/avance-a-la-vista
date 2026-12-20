"""Embeddings E5 multilingües locales y opcionales. Sin descarga ni proveedor."""
from functools import lru_cache
import os
from pathlib import Path


@lru_cache(maxsize=1)
def _modelo(ruta):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizador = Tokenizer.from_file(str(ruta / "tokenizer.json"))
    tokenizador.enable_truncation(max_length=256)
    opciones = ort.SessionOptions()
    opciones.intra_op_num_threads = 2
    opciones.inter_op_num_threads = 1
    sesion = ort.InferenceSession(str(ruta / "model_quantized.onnx"), opciones,
                                  providers=["CPUExecutionProvider"])
    return tokenizador, sesion


@lru_cache(maxsize=2048)
def _pasaje(proyecto, ruta, contenido):
    return _codificar(ruta, "passage: " + contenido)


def _codificar(ruta, texto):
    import numpy as np

    tokenizador, sesion = _modelo(ruta)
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
        consulta_v = _codificar(ruta, "query: " + consulta)
        valores = [float(consulta_v @ _pasaje(proyecto, ruta, t[:1800])) for t in textos]
        return valores, "multilingual-e5-small"
    except Exception:
        # Dependencias opcionales o pesos locales ausentes/dañados. Nunca mezclar resultados parciales.
        return [], "no_disponible"
