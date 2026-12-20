"""Avance físico de una ficha por fecha, con control documental del mismo corte."""

import re

from archivo import normalizar
import lectura_acta


DESCRIPCION = (
    "Consulta la cantidad física validada de la partida a una fecha ISO exacta, incluso histórica. "
    "Contrasta la ficha de ese corte con las actas verificadas en GRAIL. Usa indicador validado, "
    "partida, fecha e historica=true. Responde con fecha, valor y unidad de la ficha. "
    "Cero es una cantidad válida. No acredita instalación, aceptación ni pago."
)


def contrastar(p, origen, actas):
    if actas["estado"] not in ("verificada", "sin_resultados"):
        return {"estado": actas["estado"]}
    fuente = None
    for f in actas["evidencias"]:
        if f["corte"] != origen["corte"] or f["restringida"] or not f["folio"]:
            continue
        texto = normalizar(f["texto"])
        asunto = normalizar(f["asunto"] or "")
        if lectura_acta.situacion(asunto, texto)["estado"] != "constatado":
            continue
        for frase in re.split(r"\.\s+|;", texto.rstrip(".")):
            for campo, valor, unidad in lectura_acta.cifras(frase.strip(), p):
                if campo != "avance_control" or unidad != p["unidad"]:
                    continue
                if valor != p["avance"]:
                    return {"estado": "contradiccion"}
                fuente = {k: f[k] for k in ("folio", "evento", "ref")}
    if not fuente:
        return {"falta": "Sin acta de control verificable de esa partida y unidad en la fecha solicitada."}
    return dict(tipo="avance_corte", partida=p["codigo"], corte=origen["corte"], vigencia=origen["vigencia"],
                fuente=origen["fuente"], fuentes={"control": fuente},
                indicador="validado", valor=p["avance"], unidad=p["unidad"])


def unidad_citada(sufijo, unidad):
    equivalentes = {"un": r"un|unidad(?:es)?", "punto": r"puntos?", "t": r"t|toneladas?"}
    patron = equivalentes.get(unidad, re.escape(unidad))
    return bool(re.match(rf"\s*(?:{patron})(?![\w/])", sufijo))
