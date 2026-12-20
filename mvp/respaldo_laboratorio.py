"""Alcance de un recuento de muestras en el informe vigente de laboratorio."""
import re

from archivo import normalizar
from semantica import NUMEROS


LOTE = re.compile(r"\bl[0-9]+(?:-[a-z0-9]+)*\b")
RECUENTO = re.compile(r"(?<![\w.,+-])(\d{1,6}|una|" + "|".join(NUMEROS) + r") muestras?\b")
_RESULTADO = re.compile(
    rf"^(?:las? )?{RECUENTO.pattern} (?:del? (?:lote )?)?({LOTE.pattern}) "
    r"cumple(?:n)? (?:con )?los parametros ensayados(?:\.|$)"
)


def cantidad(s):
    if s.isdigit():
        return str(int(s))
    return "1" if s == "una" else str(NUMEROS.index(s))


def extraer(fila):
    ubicacion = fila.get("ubicacion") or {}
    if (fila.get("tipo") != "acta" or not isinstance(ubicacion, dict)
            or not fila.get("folio") or not fila.get("fragmento")
            or not re.fullmatch(r"memoria_obra:\d+", str(fila.get("fuente")))
            or not fila.get("partida") or not fila.get("fecha_hecho")
            or fila.get("truncado") or fila.get("restringida") or ubicacion.get("restringida")
            or ubicacion.get("folio") != fila["folio"] or ubicacion.get("ref") != fila["fragmento"]
            or ubicacion.get("corte") != fila["fecha_hecho"] or fila.get("estado") != "vigente"
            or fila.get("vigencia") != "revision_actual"):
        return
    asunto = normalizar(ubicacion.get("asunto") or "")
    if not re.fullmatch(r"laboratorio\s*[·:]\s*(?:informe|resultados?)\b.*", asunto):
        return
    texto = normalizar(fila.get("contenido") or "")
    m = _RESULTADO.match(texto)
    if (m and int(cantidad(m[1])) and len(RECUENTO.findall(texto)) == 1
            and not re.search(r"\b(?:anulad[ao]|borrador|rectific\w*|sustituid[ao]|preliminar)\b", asunto+" "+texto)):
        return cantidad(m[1]), m[2].upper()


def comprobar(frase, contexto, vincular):
    """El número de probetas no se hereda de un folio, revisión o informe de otro lote."""
    recuentos = list(RECUENTO.finditer(frase))
    if not recuentos or not re.search(r"\b(?:cumple\w*|ensayad\w*|conformes?)\b", frase):
        return frase
    lotes = {l.upper() for l in LOTE.findall(frase)}
    if (len(recuentos) != 1 or len(lotes) != 1
            or re.search(r"\b(?:no (?:son )?(?:cumplen?|conformes?)|incumple\w*|todo el lote|"
                         r"lote (?:completo|conforme)|(?:acepta|acredita|libera|aprueba) (?:el )?lote|"
                         r"defecto confirmado|causa acreditada)\b", frase)):
        raise ValueError("Separa el resultado de las muestras por lote de las hipótesis de causa y alcance.")
    m = recuentos[0]
    opciones = [(k, h) for k, h in contexto if h.indicador == "muestras_ensayadas"
                and h.orden in lotes and h.valor == cantidad(m[1])]
    vincular(opciones, "recuento de muestras y lote del informe de laboratorio")
    return frase[:m.start()] + frase[m.end():]
