"""Medir la extracción local en el corpus sintético sin consultas, credenciales ni escrituras."""

import argparse
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mvp"))

import agentes_obra
import documentos
import escenario
import lectura_acta


def medir(raiz):
    cortes, actas = escenario.expediente(raiz, 3)
    partidas = cortes[-1][1]["partidas"]
    por_codigo = {p["codigo"]: p for p in partidas}
    resultados = Counter()
    # La entrega inicial vinculaba todas las actas a la primera partida de la obra.
    for *codigo, corte, archivo in actas:
        partida = por_codigo[codigo[0]] if codigo else partidas[0]
        otras = por_codigo.keys() - {partida["codigo"]}
        f = documentos.extraer(archivo)["fragmentos"]
        lectura = lectura_acta.leer(f, partida, corte, otras)
        hechos = agentes_obra.hechos(f, partida, corte, otras)
        resultados.update(actas=1, con_lectura=bool(lectura), con_hechos=bool(hechos), hechos=len(hechos))
    return resultados


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrega", type=Path, required=True, help="Raíz del conjunto sintético E250.")
    entrega = parser.parse_args().entrega
    total = Counter()
    for n in range(2, 7):
        obra = f"DEMO-{n:02}"
        filas = medir(entrega / "obras" / obra)
        print(obra, dict(filas))
        total.update(filas)
    print("Total", dict(total))
