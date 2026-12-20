"""Contrasta la petición original con los hechos publicados, incluso si el plan omitió una meta."""
import re

from afirmaciones import normalizar
from inventario import GUIA

_TRASLADO = re.compile(r"\b(?:traslado|destino|guia de despacho|gd-\d+|traslado_conciliado)\b")
_RECEPCION = re.compile(r"\b(?:recepcion|recibio|recibieron|acuse)\b")
_SALIDA = re.compile(r"\b(?:que|cuanto|cuanta|cuantas|cuantos)\b.{0,50}\bsali(?:o|eron) del patio\b")
_PORCENTAJE = re.compile(r"\b(?:que|cual (?:es|fue) (?:el|la)) (?:proporcion|porcentaje)\b")
_CANTIDAD = re.compile(r"\b(?:cuant[oa]s?|que (?:monto|cantidad|importe|valor|saldo|tonelaje))\b")
_TARIFA = re.compile(r"\b(?:cuesta|cuestan|costo|coste|tarifa|valor|precio|vale)\b")
_POR_DIA = re.compile(r"\b(?:(?:cada|por|por cada) dia|diari[oa])\b")
_EXCLUSION = re.compile(
    r"\b(?:fuera del muestreo|excluid[oa] del muestreo|sin muestras?|no (?:fue muestread[oa]|"
    r"se (?:muestreo|recibieron muestras)|tuvo muestras))\b")
_AMBIGUA = "¿Qué recepción quieres verificar, la de origen o la del traslado en destino?"


def _recepcion(consulta, historial, texto, fuentes, vinculados):
    # El antecedente identifica la operación. Solo la conciliación del turno acredita el acuse.
    pide_saldo = (_CANTIDAD.search(consulta) and re.search(r"\b(?:pendiente|saldo|sin aclarar)\b", consulta)
                  and re.search(r"\b(?:(?:con|tras) (?:el )?|despues del )acuse\b", consulta))
    anterior = next((normalizar(m["content"]) for m in reversed(historial) if m["role"] == "user"), "")
    if not (_TRASLADO.search(consulta) or GUIA.search(consulta)):
        if not re.fullmatch(r"¿?(?:ya )?(?:se acredito|se confirmo|consta|esta acreditada) la recepcion[?.]?", consulta):
            return ""
        if not (_TRASLADO.search(anterior) or GUIA.search(anterior)):
            return _AMBIGUA
        consulta = anterior
    solicitadas = set(GUIA.findall(consulta))
    movimientos = [
        (guia.lower(), movimiento, ref)
        for ref, fuente in fuentes.items()
        if fuente["codigo"] == "INV" and fuente["datos"].get("estado") == "conciliado"
        for guia, movimiento in fuente["datos"].get("guias", {}).items()
        if not solicitadas or guia.lower() in solicitadas
    ]
    if len(movimientos) != 1 or len(solicitadas) > 1:
        return "¿Qué guía y acuse de destino corresponden al traslado?"
    guia, movimiento, ref = movimientos[0]
    if set(GUIA.findall(texto)) - {guia}:
        return "¿Qué guía identifica el traslado que quieres comprobar?"
    negativa = re.search(
        r"\b(?:no (?:se )?(?:acredit|confirm|consta|hay|recib)|sin acuse|falta (?:el )?acuse|"
        r"pendiente de recepcion|recepcion (?:en [\w -]+? )?(?:sigue |esta )?pendiente)", texto)
    # En una pregunta de saldo el acuse es una condición, no la medida solicitada.
    if pide_saldo and solicitadas:
        if movimiento["estado"] != "recibida" or negativa:
            return "¿Qué acuse acredita la recepción en destino de esa guía?"
        if not any(h["indicador"] in ("pendiente", "pendiente_clp") and h.get("valor") is not None
                   for h in vinculados.get(ref, [])):
            return "¿Qué saldo queda pendiente después del acuse de esa guía?"
        return ""
    if not (_TRASLADO.search(texto) or movimiento["destino"] in texto or "acuse" in texto):
        return _AMBIGUA
    positiva = re.search(r"\b(?:recibio|recibieron|recibida|acreditada|confirmada|con acuse|"
                         r"se acredito|se confirmo|traslado conciliado|hay acuse)\b", texto)
    if movimiento["estado"] == "sin_acuse":
        if not negativa:
            return "¿Qué acuse acredita la recepción en destino de esa guía?"
    elif negativa or not positiva:
        return "¿Puedes precisar qué recepción del traslado quieres comprobar?"
    return ""


def pedir_medida(pregunta):
    if _PORCENTAJE.search(normalizar(pregunta)):
        return "¿Qué fuente permite verificar el porcentaje solicitado y su base de cálculo?"
    if _SALIDA.search(normalizar(pregunta)):
        return "¿Qué registro permite verificar la cantidad total que salió del patio?"
    return "¿Qué documento o folio puedo consultar para comprobar el dato pendiente?"


def pendiente(pregunta, historial, texto, evidencias, referencias, vinculados):
    """Devuelve la aclaración necesaria. No convierte cualquier interpretación en una medición."""
    consulta = normalizar(re.split(r"Partida seleccionada [^ ]+\. ", pregunta, maxsplit=1)[-1].strip())
    respuesta = normalizar(texto)
    if _RECEPCION.search(consulta):
        fuentes = {r: evidencias[r] for r in referencias}
        falta = _recepcion(consulta, historial, respuesta, fuentes, vinculados)
        if falta:
            return falta
    hechos = [h for r in referencias for h in vinculados.get(r, []) if h.get("valor") is not None]
    medidas = {h["indicador"] for h in hechos
               if h["indicador"] not in ("corte", "referencia_documental", "lote_sin_muestras", "costo_por_conciliar")}
    if (_TARIFA.search(consulta) and _POR_DIA.search(consulta)
            and not any(h.get("unidad") == "clp/dia" and h["indicador"] in medidas for h in hechos)):
        return "¿Qué fuente respalda el costo por día y en qué condiciones se aplica?"
    if ("lote" in consulta and "muestr" in consulta and _EXCLUSION.search(consulta)
            and not any(h["indicador"] == "lote_sin_muestras" for h in hechos)):
        return "¿Qué registro de laboratorio identifica el lote sin muestras?"
    if _SALIDA.search(consulta) and "salida_patio" not in medidas:
        return pedir_medida(consulta)
    if _PORCENTAJE.search(consulta):
        porcentajes = {h["indicador"] for h in hechos
                       if h.get("unidad") == "%" and h["indicador"] in medidas}
        if "observacion" in consulta and "superficie" in consulta:
            porcentajes &= {"observado_lote_pct"}
        elif "aceptad" in consulta and "instalad" in consulta:
            porcentajes &= {"aceptado_pct"}
        if not porcentajes:
            return pedir_medida(consulta)
    pide_dato = re.search(r"¿[^¿?]*(?:cuanto|cantidad|tonelaje|porcentaje|proporcion|monto|importe)[^¿?]*\?", respuesta)
    if pide_dato and (_CANTIDAD.search(consulta) or _PORCENTAJE.search(consulta) or _SALIDA.search(consulta)):
        return "¿Qué fuente permite comprobar la medida que quedó pendiente?"
    if _CANTIDAD.search(consulta) and not medidas:
        return "¿Qué fuente permite verificar la cantidad solicitada y su unidad?"
    return ""
