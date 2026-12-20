"""Medir en serie preguntas de obras sintéticas, sin escribir en la obra de la instalación."""

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "mvp"))

import consistencia
import despliegue
import escenario
import gateway
import gestion
import lote


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--lote", required=True, type=Path, help="Directorio privado de este ensayo.")
    modo = p.add_mutually_exclusive_group(required=True)
    modo.add_argument("--estado", action="store_true", help="Consultar el registro local sin llamadas.")
    modo.add_argument(
        "--proveedor-real",
        action="store_true",
        help="Autoriza el envío de preguntas y fragmentos sintéticos al modelo configurado.",
    )
    p.add_argument("--max-llamadas", type=int, help="Tope de POST para esta invocación, incluidos fallos.")
    p.add_argument("--entrega", type=Path, help="Carpeta sintética con obras y evaluacion.")
    p.add_argument("--id", action="append", help="ID de control, se puede repetir con otros ID.")
    p.add_argument("--reanudar", action="store_true", help="Autoriza nuevos intentos de casos pendientes.")
    a = p.parse_args(argv)
    if a.proveedor_real and (not a.entrega or not a.id or not 1 <= (a.max_llamadas or 0) <= 4000):
        p.error("Indica --entrega, --id y --max-llamadas entre 1 y 4000.")
    try:
        if a.proveedor_real:
            os.environ.setdefault("OBRA_DB", str(RAIZ / ".local" / "ensayos.sqlite3"))
            perfil, clave = gateway._perfil("deepseek")
            modelo = perfil["modelo"]
            if (
                not consistencia.modelo_publico(modelo)
                or (clave and clave in modelo)
                or not despliegue.COMMIT
            ):
                raise ValueError
            casos, datos, huella = escenario.leer(a.entrega, a.id)
            destino = hashlib.sha256(perfil["base"].encode()).hexdigest()
            manifiesto = {
                "commit": despliegue.COMMIT,
                "modelo": modelo,
                "destino": destino,
                "huella": huella,
                "cantidad": len(casos),
                "concurrencia": 1,
            }
            print(f"Proveedor real · {modelo} · {len(casos)} preguntas en serie", file=sys.stderr)
            with lote.abrir(a.lote, manifiesto, a.reanudar) as db:
                serie = lote.Serie(db, perfil, clave, a.max_llamadas, lambda s: print(s, file=sys.stderr))
                serie.ejecutar(casos, datos)
        informe = lote.informe(a.lote)
        print(json.dumps(informe, ensure_ascii=False, indent=2))
        return int(bool(informe["pendientes"] or any(f["estado"] == "error" for f in informe["intentos"])))
    except lote.Pausa as exc:
        print(f"{exc} Consulta --estado con el mismo --lote.", file=sys.stderr)
        return 2
    except (ValueError, OSError, KeyError, IndexError, sqlite3.Error, gateway.NoDisponible, gestion.Acceso):
        print("Revisa la entrega sintética, el perfil y la carpeta del lote.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
