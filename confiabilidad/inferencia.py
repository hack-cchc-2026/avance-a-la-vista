"""Inferencia sin dependencias de entrenamiento. Solo escenarios sintéticos."""
from datetime import date
from math import exp, isfinite

VARIABLES = ("capacidad_confirmada", "fraccion_confirmada", "pedido_confirmado",
             "bloqueo", "inverso_jornadas")


def entradas(p):
    dias = (date.fromisoformat(str(p["meta"])) - date.fromisoformat(str(p["necesidad"]))).days
    equipo = int(p["equipo_confirmado"])
    capacidad = dias * 8 * equipo * float(p["rendimiento_previo"]) / float(p["cantidad_m2"])
    return [capacidad, equipo / int(p["equipo_plan"]), int(p["pedido_confirmado"]),
            int(p["bloqueo"]), 1 / dias]


def indice(p, modelo, *, demo=False):
    obra = p["obra_id"]
    if not (obra.startswith("SYN-") or (demo and obra == "DEMO-01")):
        raise ValueError("Modelo exclusivo de simulaciones")
    if modelo["version"] != "plazo-sintetico-v2" or modelo["solo_simulacion"] is not True:
        raise ValueError("Modelo incompatible")
    z = modelo["intercepto"] + sum(modelo["pesos"][k] * v for k, v in zip(VARIABLES, entradas(p)))
    if not isfinite(z):
        raise ValueError("Coeficientes inválidos")
    return 100 / (1 + exp(-z))
