"""Condiciones de una simulación. El modelo interpreta, el servidor fija los parámetros."""

import frente_demo
import re
from dataclasses import dataclass
from decimal import Decimal

GUIA = """Para simular dotación, en supuestos incluye solo CAMBIOS solicitados en el último mensaje.
Cada fila indica alza_materiales (porcentaje, 0 para retirar el alza) y/o alcance ('obra' o
'P165' si se restringe el alza a esa partida). Adjunta para cada cambio el fragmento literal
mínimo del mensaje en texto_alza o texto_alcance. Mencionar la cuadrilla de P165 no limita el
alza a esa partida. Si las condiciones son comunes usa una fila sin personas. Si difieren,
una por dotación con personas. Si solo cambia la dotación omite supuestos, el servidor hereda
las condiciones del mismo hilo. No inventes tasas. En otros_porcentajes enumera solo los
porcentajes explícitos que miden otros conceptos. Ante dos interpretaciones pide aclaración.""".replace("P165", frente_demo.PARTIDA)

# Las citas del mensaje solo se validan en planificación. No pasan al motor ni a sus hechos.
TASA = {"type": "number", "minimum": 0, "maximum": 1000}
LITERAL = {"type": "string", "maxLength": 180}
CAMPOS = {
    "personas": {"type": "integer", "minimum": 0, "maximum": 100000},
    "alza_materiales": TASA,
    "alcance": {"type": "string", "enum": ["obra", frente_demo.PARTIDA]},
    "texto_alza": LITERAL,
    "texto_alcance": LITERAL,
}
ESQUEMA = {
    "supuestos": {
        "type": "array",
        "maxItems": 12,
        "items": {"type": "object", "additionalProperties": False, "properties": CAMPOS},
    },
    "otros_porcentajes": {"type": "array", "maxItems": 12, "items": TASA},
}
# Comprobar literales numéricos, sin decidir a qué indicador pertenecen.
PORCENTAJE = re.compile(r"(?<![\w.,])([+-]?\d+(?:[.,]\d+)?)\s*(?:%|por\s+ciento\b)", re.IGNORECASE)


def porcentajes(texto):
    return {Decimal(v.replace(",", ".")) for v in PORCENTAJE.findall(texto.replace("−", "-"))}


def habilitado(catalogo):
    h = catalogo.get("simular_dotacion")
    return h is not None and {"alza_materiales", "alcance"} <= h.parametros.keys()


def tasa(v):
    return type(v) in (int, float) and 0 <= v <= 1000


def validar(plan):
    filas, otros = plan.get("supuestos", []), plan.get("otros_porcentajes", [])
    if not (
        isinstance(filas, list)
        and len(filas) <= 12
        and isinstance(otros, list)
        and len(otros) <= 12
        and all(tasa(v) for v in otros)
    ):
        raise ValueError("Supuestos de simulación inválidos.")
    for fila in filas:
        if not isinstance(fila, dict) or not fila.keys() <= CAMPOS.keys():
            raise ValueError("Hay campos ajenos al contrato de simulación.")
        if (
            "personas" in fila
            and (type(fila["personas"]) is not int or fila["personas"] not in plan["personas"])
            or "alza_materiales" in fila
            and not tasa(fila["alza_materiales"])
            or "alcance" in fila
            and fila["alcance"] not in ("obra", frente_demo.PARTIDA)
        ):
            raise ValueError("Condiciones fuera del alcance autorizado.")
        for k in ("texto_alza", "texto_alcance"):
            if k in fila and (
                not isinstance(fila[k], str)
                or not 0 < len(fila[k].strip()) <= 180
                or not fila[k].isprintable()
            ):
                raise ValueError("Fragmento de respaldo inválido.")


@dataclass(frozen=True)
class Condiciones:
    alza_materiales: float
    alcance: str
    origen_alza: str
    origen_alcance: str

    def argumentos(self, personas):
        return {"personas": personas, "alza_materiales": self.alza_materiales, "alcance": self.alcance}

    def comprobar(self, datos, n):
        if (
            not isinstance(datos, dict)
            or datos.get("personas") != n
            or datos.get("partida") != frente_demo.PARTIDA
            or not tasa(datos.get("alza_materiales_pct"))
            or datos["alza_materiales_pct"] != self.alza_materiales
            or datos.get("alcance") != self.alcance
            or (not self.alza_materiales and datos.get("alza_aplicada") is True)
        ):
            raise ValueError("El motor devolvió otro escenario. Se descartó la simulación.")
        if self.alza_materiales and datos.get("alza_aplicada") is not True:
            # La rectificación invalida la base de materiales. El resultado original
            # incluye importes sin alza que nunca deben pasar por la nueva proyección.
            return {
                "personas": n,
                "partida": frente_demo.PARTIDA,
                "alza_aplicada": False,
                "motivo": datos.get("motivo", "No se pudo comprobar el ajuste de materiales."),
            }
        return {**datos, "origen_alza": self.origen_alza, "origen_alcance": self.origen_alcance}


class Ambiguedad(ValueError):
    """Falta un supuesto verificable. Replanificar o preguntar antes de consultar."""


def resolver(plan, pregunta, anterior):
    """Devuelve condiciones por dotación. La clave None se aplica a todos los escenarios."""
    filas = plan.get("supuestos") or [{}]
    if len(filas) > 1 or "personas" in filas[0]:
        equipos = [f.get("personas") for f in filas]
        if len(set(equipos)) != len(filas) or set(equipos) != set(plan["personas"]):
            raise Ambiguedad(
                "Usa condiciones comunes o una por cada dotación. Si son ambiguas pide precisión."
            )
    presentes = porcentajes(pregunta)
    otros = {Decimal(str(t)) for t in plan.get("otros_porcentajes", [])}
    declaradas = {Decimal(str(f["alza_materiales"])) for f in filas if "alza_materiales" in f}
    if presentes - declaradas - otros or not otros <= presentes or otros & declaradas:
        raise Ambiguedad(
            "Revisa los porcentajes del mensaje y declara qué cambia en materiales y qué mide otro concepto."
        )
    contratos = {}
    for f in filas:
        if anterior.get("ambiguo") and not {"alza_materiales", "alcance"} <= f.keys():
            raise Ambiguedad("Hay varios supuestos anteriores. Pide aclarar el porcentaje y el alcance.")
        origen = {}
        for campo, cita in (("alza_materiales", "texto_alza"), ("alcance", "texto_alcance")):
            literal = f.get(cita, "")
            if literal:
                if campo not in f or literal.casefold() not in pregunta.casefold():
                    raise Ambiguedad("Cita literalmente el cambio de materiales en el mensaje actual.")
                if (
                    campo == "alza_materiales"
                    and porcentajes(literal)
                    and Decimal(str(f[campo])) not in porcentajes(literal)
                ):
                    raise Ambiguedad("El porcentaje de materiales difiere del fragmento citado.")
                origen[campo] = "explícito"
            elif campo in f and f[campo] != anterior.get(campo):
                raise Ambiguedad("Falta el texto del cambio de materiales. Omite condiciones que se heredan.")
            else:
                origen[campo] = "heredado" if campo in anterior else "predeterminado"
        contratos[f.get("personas")] = Condiciones(
            f.get("alza_materiales", anterior.get("alza_materiales", 0)),
            f.get("alcance", anterior.get("alcance", "obra")),
            origen["alza_materiales"],
            origen["alcance"],
        )
    return contratos
