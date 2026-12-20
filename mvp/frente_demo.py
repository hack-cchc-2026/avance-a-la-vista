"""Partida con ofertas de refuerzo. Se lee de los datos de la obra, nunca del código.

Para estudiar otra partida se cambian ofertas_refuerzo.csv y supuestos_ruta.csv.
"""
import csv
from datetime import date, timedelta

from instalacion import raiz


def _leer(nombre):
    with (raiz() / "datos" / nombre).open(encoding="utf-8-sig", newline="") as archivo:
        return list(csv.DictReader(archivo))


OBRA = _leer("obras.example.csv")[0]
OFERTAS = _leer("soporte/ofertas_refuerzo.csv")
_REGLAS = {r["codigo"]: r for r in _leer("soporte/supuestos_ruta.csv")}
_partidas = {r["partida_id"] for r in OFERTAS}
if len(_partidas) != 1:
    raise ValueError("Las ofertas de refuerzo deben corresponder a una sola partida.")

PARTIDA = _partidas.pop()
DOTACIONES = tuple(int(r["personas_base"]) + 2 * int(r["pares_adicionales"]) for r in OFERTAS)
INICIAL = int(_REGLAS["RC-09"]["valor"])
MATERIAL = _REGLAS["RC-10"]["aplica_a"]
CONTROL = date.fromisoformat(OBRA["corte"]) + timedelta(days=int(_REGLAS["RC-11"]["valor"]))
_MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
DIA_CONTROL = f"{CONTROL.day} de {_MESES[CONTROL.month - 1]}"
if INICIAL not in DOTACIONES:
    raise ValueError("La dotación inicial debe figurar entre las ofertas.")
