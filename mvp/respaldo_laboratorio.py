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
_SIN_MUESTRAS = re.compile(
    rf"(?:^|[.;] )(?:no se recibieron muestras|no se recibio muestra) del? (?:lote )?({LOTE.pattern})(?=[.;]|$)")
_EXCLUSION = re.compile(
    r"\b(?:fuera del muestreo|excluid[oa] del muestreo|sin muestras?|no (?:se )?recib(?:io|ieron) muestras?"
    r"|no (?:fue|se) muestread[oa]|no se (?:incluyo|tomo en cuenta) en el muestreo)\b")


def cantidad(s):
    if s.isdigit():
        return str(int(s))
    return "1" if s == "una" else str(NUMEROS.index(s))


def _documento(fila):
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
    texto = normalizar(fila.get("contenido") or "")
    if (re.search(r"\b(?:anulad[ao]|borrador|rectific\w*|sustituid[ao]|preliminar)\b", asunto+" "+texto)
            or fila.get("contradiccion")
            or fila.get("contradicciones") not in (None, "", [], "Sin diferencias registradas")):
        return
    return asunto, texto


def extraer(fila):
    documento = _documento(fila)
    if not documento or not re.fullmatch(r"laboratorio\s*[·:]\s*(?:informe|resultados?)\b.*", documento[0]):
        return
    texto = documento[1]
    m = _RESULTADO.match(texto)
    if m and int(cantidad(m[1])) and len(RECUENTO.findall(texto)) == 1:
        return cantidad(m[1]), m[2].upper()


def sin_muestras(fila):
    """Exigir constancia negativa explícita. No restar lotes de bodega y laboratorio."""
    documento = _documento(fila)
    if not documento or not re.fullmatch(r"laboratorio\s*[·:]\s*(?:muestras|muestreo|recepcion de muestras)\b.*",
                                        documento[0]):
        return
    texto = documento[1]
    lotes = _SIN_MUESTRAS.findall(texto)
    if len(lotes) == 1 and LOTE.findall(texto).count(lotes[0]) == 1:
        return lotes[0].upper()


def comprobar(frase, contexto, vincular):
    """El número de probetas no se hereda de un folio, revisión o informe de otro lote."""
    if _EXCLUSION.search(frase) and LOTE.search(frase):
        lotes = {l.upper() for l in LOTE.findall(frase)}
        if len(lotes) != 1 or re.search(
                r"\b(?:no (?:quedo|esta|fue excluido)|no es cierto|fall\w*|defect\w*|causa|"
                r"incumpl\w*|cumpl\w*|aprobad\w*|rechazad\w*)\b", frase):
            raise ValueError("Separa el lote sin muestras de cualquier resultado o conclusión sobre su calidad.")
        opciones = [(k, h) for k, h in contexto if h.indicador == "lote_sin_muestras" and h.orden in lotes]
        if len(opciones) != 1:
            raise ValueError("Cita el registro de laboratorio que identifica expresamente el lote sin muestras.")
        vincular(opciones, "lote sin muestras")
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
