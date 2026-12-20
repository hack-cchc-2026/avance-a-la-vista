"""Fragmentos de actas. El texto queda en la obra y la huella se coteja con GRAIL."""
import hashlib
import json
import re

import resguardo


def huella(fragmentos):
    # Mismo orden y codificación que las actas archivadas antes de incorporar la búsqueda.
    return hashlib.sha256(json.dumps(fragmentos).encode()).hexdigest()


def sello(digest):
    return "\nActa SHA256 " + digest if isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest) else ""


_FOLIO = re.compile(r"^(?:Folio\s*[:#]?\s*)?([A-Z0-9][A-Z0-9._/-]{0,31})\s*\|\s*(\d{4}-\d\d-\d\d)\s*\|\s*(.+)$", re.I)
_PARTIDA = re.compile(r"^Partida(?: vinculada)?\s*:\s*([A-Z0-9_-]+)\s*$", re.I)
_PRIVADO = re.compile(r"\b(?:privad[ao]s?|reservad[ao]s?|confidencial(?:es)?|notas? internas?|uso interno)\b", re.I)
_ROTULO = re.compile(
    r"^(?:(?:membrete|obra|fecha|folio|sector|firma|página)\s*[:#]|"
    r"(?:registro|oficina técnica|membrete|documento|acta)\b[^.]*·|"
    r"(?:acta|informe|documento|membrete|firma)(?:\s+[A-Z_-]*\d+)?$)", re.I)
_CODIGO = re.compile(r"(?<![\w-])[A-Za-z0-9_-]+(?![\w-])")


def fragmentos(local, partida, otros, corte):
    """Solo texto y localizadores generados por documentos.extraer, nunca notas, nombres o llamadas."""
    filas = local.get("fragmentos")
    if not isinstance(filas, dict) or not filas or local.get("huella") != huella(filas):
        return []
    candidatos = []
    folio = asunto = None
    for ref, fila in filas.items():
        if not re.fullmatch(r"F[1-9]\d{0,2}", ref) or not isinstance(fila, dict):
            continue
        origen, texto = fila.get("origen"), fila.get("texto")
        if not (isinstance(texto, str) and 0 < len(texto.strip()) <= 500
                and isinstance(origen, str) and re.fullmatch(r"(línea|párrafo|página) \d+", origen)):
            continue
        if _PRIVADO.search(texto):
            # No propagar el resto de una sección privada, tampoco al ampliar la cita.
            break
        if resguardo.reservado(fila):
            continue
        if re.match(r"^Partida(?: vinculada)?\s*:", texto, re.I):
            m = _PARTIDA.fullmatch(texto)
            if not m or m[1].upper() != partida:
                return []
            continue
        if m := _FOLIO.fullmatch(texto):
            if folio is not None or m[2] != corte:
                return []  # Múltiples documentos o un corte distinto del registro.
            if any((c if len(c) == 1 else c.upper()) in otros for c in _CODIGO.findall(m[3])):
                return []
            folio, asunto = m[1], m[3]
            candidatos.clear()  # El membrete anterior no acredita hechos.
            continue
        if _ROTULO.search(texto) or not re.search(r"[^\W\d_]", texto):
            continue
        if any((c if len(c) == 1 else c.upper()) in otros for c in _CODIGO.findall(texto)):
            continue
        # El folio se obtiene del documento. Si falta, el evento identifica el acta.
        candidatos.append(dict(ref=ref, origen=origen, texto=texto, folio=folio, asunto=asunto))
    return candidatos
