"""Reaplica la comprobación de cierre a cálculos archivados, sin consultar al proveedor."""
import argparse
import csv
import json
from pathlib import Path
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mvp"))

import cierre_respuesta
import harness


def revisar(r):
    fuentes = {}
    for paso in r["pasos"]:
        (codigo, datos), = json.loads(paso["dato"]).items()
        fuentes[paso["referencia"][1:]] = dict(codigo=codigo, datos=datos,
                                                partida=paso["argumentos"].get("partida", ""))
    hechos = {}
    refs = harness.verificar(r["conclusion"], fuentes, hechos)
    historial = [dict(role="user", content=p) for p in r["previos"]]
    return cierre_respuesta.pendiente(r["pregunta"], historial, r["conclusion"], fuentes, refs, hechos)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carpeta", type=Path)
    args = parser.parse_args()
    with (args.carpeta / "comparativa.csv").open(encoding="utf-8-sig") as archivo:
        casos = [fila["Caso"] for fila in csv.DictReader(archivo, delimiter=";")
                 if fila["Ahora"] == "Final" and fila["CifraAhora"] == "Sí"]
    if not casos or len(set(casos)) != len(casos):
        parser.error("Se requieren cálculos originales sin duplicados.")
    fallos = 0
    with zipfile.ZipFile(args.carpeta / "trazas.zip") as trazas:
        for caso in casos:
            respuesta = json.loads(trazas.read(f"nativo/{caso}.json"))
            try:
                motivo = revisar(respuesta)
            except ValueError as exc:
                motivo = f"No se pudo revalidar la cita archivada. {exc}"
            print(caso, motivo or "OK")
            fallos += bool(motivo)
    print(f"{len(casos)-fallos}/{len(casos)} cierres conservados")
    return int(bool(fallos))


if __name__ == "__main__":
    sys.exit(main())
