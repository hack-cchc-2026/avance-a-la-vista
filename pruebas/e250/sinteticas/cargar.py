"""Crea una cartera sintética nueva con las fuentes disponibles en una fase, sin contactar al modelo."""

import argparse
import getpass
import os
import secrets
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

if __package__:
    from .expedientes import cargar_obra, expediente, registrar
else:
    from expedientes import cargar_obra, expediente, registrar


def cargar(raiz, destino, fase, clave):
    paquetes = {f"DEMO-0{i}": expediente(raiz / "obras" / f"DEMO-0{i}", fase) for i in range(2, 7)}
    destino.mkdir(mode=0o700, parents=True, exist_ok=False)
    db = destino.resolve() / "ensayo.sqlite3"
    with patch.dict(os.environ, OBRA_DB=str(db)):
        import gestion

        api, sid = registrar(gestion, "equipo", clave)
        for obra, paquete in paquetes.items():
            cargar_obra(api, paquete)
            print(obra, len(paquete[0]), "cortes,", len(paquete[1]), "documentos")
        panel, _ = gestion.operar("GET", "/api/gestion", "", sid)
        if any("sintetico" not in o for o in panel["obras"]):
            print(
                "Esta versión del servidor carece del indicador sintético. Mantén la cartera aislada.",
                file=sys.stderr,
            )
        elif not all(o["sintetico"] is True for o in panel["obras"]):
            raise ValueError("No se conservó la procedencia sintética tras las revisiones.")
    print("OBRA_DB=", db, sep="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mvp", type=Path, default=Path(__file__).resolve().parents[3] / "mvp")
    parser.add_argument("--entrega", type=Path, required=True)
    parser.add_argument(
        "--destino", type=Path, help="Carpeta nueva. Sin este argumento el ensayo es temporal."
    )
    parser.add_argument("--fase", type=int, choices=range(4), default=0)
    args = parser.parse_args()
    sys.path.insert(0, str(args.mvp.resolve()))
    if args.destino:
        if args.destino.exists():
            parser.error("Se requiere una carpeta nueva.")
        cargar(
            args.entrega,
            args.destino,
            args.fase,
            getpass.getpass("Clave nueva de equipo (mínimo 12 caracteres) "),
        )
    else:
        with tempfile.TemporaryDirectory() as d:
            cargar(args.entrega, Path(d) / "cartera", args.fase, secrets.token_urlsafe(24))
        print("Ensayo temporal eliminado.")
