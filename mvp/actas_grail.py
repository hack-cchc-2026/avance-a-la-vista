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
_RESERVA_DE_STOCK = re.compile(
    r"\b(?:saldo|lote|stock|inventario|material)\s+(?:[A-Z_-]*\d[\w-]*\s+)?reservado\s+para\b", re.I)
_ROTULO = re.compile(
    r"^(?:(?:membrete|obra|fecha|folio|sector|firma|página)\s*[:#]|"
    r"(?:registro|oficina técnica|membrete|documento|acta)\b[^.]*·|"
    r"(?:acta|informe|documento|membrete|firma)(?:\s+[A-Z_-]*\d+)?$)", re.I)
_CODIGO = re.compile(r"(?<![\w-])[A-Za-z0-9_-]+(?![\w-])")


def rotulo(texto):
    return bool(_ROTULO.search(texto))


def aviso(texto):
    """Una leyenda independiente puede condicionar tanto el cuerpo como el pie de firma."""
    return bool(re.fullmatch(
        r"(?:(?:acta|documento|medici[oó]n|versi[oó]n|orden)(?: [\w-]*\d+)? )?"
        r"(?:sin firma(?: de [\w ]{1,50})?|sin firmar|no firmad[ao]|"
        r"(?:borrador|propuesta)(?: de [\w ]{1,50})?|firma\s*[:#]?\s*(?:pendiente|ausente)|"
        r"pendiente de (?:firma|validaci[oó]n|aprobaci[oó]n|confirmaci[oó]n)|"
        r"anulad[ao]|hist[oó]ric[ao]|(?:sustituid[ao]|reemplazad[ao])(?: por [\w-]+)?)\.?",
        texto, re.I))


def menciona_otra(texto, otros, vinculada=False):
    for token in _CODIGO.finditer(texto):
        codigo = token[0]
        if (codigo if len(codigo) == 1 else codigo.upper()) not in otros:
            continue
        # Un sustantivo con artículo puede coincidir con un código alfabético.
        # Exigir vínculo explícito y excluir rótulos, siglas y códigos compuestos.
        prefijo = texto[:token.start()]
        if (vinculada and codigo.isalpha() and codigo.islower()
                and re.search(r"\b(?:el|la|los|las|un|una|unos|unas)\s+$", prefijo, re.I)
                and not re.search(r"\b(?:partida|código|codigo|frente|ítem|item|actividad|sector)\b", prefijo, re.I)):
            continue
        return True
    return False


def fragmentos(local, partida, otros, corte):
    """Solo texto y localizadores generados por documentos.extraer, nunca notas, nombres o llamadas."""
    filas = local.get("fragmentos")
    if not isinstance(filas, dict) or not filas or local.get("huella") != huella(filas):
        return []
    candidatos = []
    folio = asunto = None
    vinculada = False
    restringida = False
    for ref, fila in filas.items():
        if not re.fullmatch(r"F[1-9]\d{0,2}", ref) or not isinstance(fila, dict):
            continue
        origen, texto = fila.get("origen"), fila.get("texto")
        if not (isinstance(texto, str) and 0 < len(texto.strip()) <= 500
                and isinstance(origen, str) and re.fullmatch(r"(línea|párrafo|página) \d+", origen)):
            continue
        # Una reserva de inventario no es una clasificación de privacidad.
        # Solo se omite esa expresión al buscar marcas, nunca se modifica la cita.
        if _PRIVADO.search(_RESERVA_DE_STOCK.sub("", texto)):
            # No propagar el resto de una sección privada, tampoco al ampliar la cita.
            break
        if resguardo.reservado(fila):
            continue
        if re.match(r"^Partida(?: vinculada)?\s*:", texto, re.I):
            m = _PARTIDA.fullmatch(texto)
            if not m or m[1].upper() != partida:
                return []
            vinculada = True
            continue
        if m := _FOLIO.fullmatch(texto):
            if folio is not None or m[2] != corte:
                return []  # Múltiples documentos o un corte distinto del registro.
            if menciona_otra(m[3], otros):
                return []
            folio, asunto = m[1], m[3]
            candidatos.clear()  # El membrete anterior no acredita hechos.
            continue
        if aviso(texto):
            # Una advertencia al pie alcanza también a las líneas anteriores del acta.
            for fila in candidatos:
                fila["restringida"] = True
            restringida = True
        elif re.match(r"^sector\s*[:#]", texto, re.I):
            restringida = True
        if rotulo(texto) or not re.search(r"[^\W\d_]", texto):
            continue
        if menciona_otra(texto, otros, vinculada):
            continue
        # El folio se obtiene del documento. Si falta, el evento identifica el acta.
        candidatos.append(dict(ref=ref, origen=origen, texto=texto, folio=folio, asunto=asunto,
                               restringida=restringida))
    return candidatos
