"""Recalcula una predicción sintética sin consultar resultados posteriores."""
import argparse
import csv
import json
from pathlib import Path

from experimento import indice


def consultar(ruta, clave):
    modelo = json.loads((ruta / "modelo_plazo.json").read_text(encoding="utf-8"))
    with (ruta / "promesas.csv").open(encoding="utf-8") as archivo:
        for p in csv.DictReader(archivo):
            if p["promesa_id"] == clave:
                return f"SIMULACIÓN | {clave} | Meta {p['meta']} | Índice de plazo {indice(p, modelo):.1f}/100"
    raise SystemExit("Identificador de promesa desconocido")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("carpeta", type=Path)
    parser.add_argument("promesa")
    args = parser.parse_args()
    print(consultar(args.carpeta, args.promesa))
