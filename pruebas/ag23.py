"""Comparar el mismo seguimiento bajo dos presupuestos con datos sintéticos."""

import argparse
import asyncio
import json
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mvp"))

import memoria_chat
import observabilidad
import proyector
import servicio
import test_mvp
from test_chat import enviar, flujo, simulacion
from test_contrato_escenario import ALZA, PREGUNTA, RESPUESTA
from test_harness import alcance, conforme


def preparar(app, hilo):
    """Escenario emitido por el motor, con respuesta controlada. El historial es desechable."""
    with patch(
        "gateway.turno", side_effect=[alcance(12, supuestos=[ALZA]), conforme(), simulacion(12), RESPUESTA]
    ):
        enviar(app, PREGUNTA, hilo=hilo)
    for i in range(16):
        ok = memoria_chat.guardar(
            servicio.DB,
            usuario=1,
            obra=0,
            ensayo=1,
            version=1,
            hilo=hilo,
            pregunta=f"¿Qué registra el archivo histórico del sector secundario {i}?",
            respuesta="Antecedente sustituido de P040. La antigua fecha de entrega era 2031-01-09. "
            + "El acta de archivo describe las labores de pintura y aseo del sector, sin efecto en el programa. "
            * 12,
            supuestos=[],
            referencias=[],
        )
        if not ok:
            raise ValueError("No se pudo generar el historial de prueba.")


def ejecutar(app, ventana):
    hilo = str(uuid4())
    preparar(app, hilo)
    with (
        tempfile.TemporaryDirectory() as carpeta,
        patch.dict(
            os.environ, ODINIA_PRESUPUESTOS=json.dumps({"*": {"ventana": ventana}}), ODINIA_TRAZAS=carpeta
        ),
    ):
        r = list(
            flujo(
                app,
                "¿Y la entrega de la obra si cambio solo a 10 personas en P165, manteniendo los supuestos de materiales?",
                hilo=hilo,
            )
        )[-1]
        registros = observabilidad._almacen(carpeta)
    if not registros:
        raise ValueError("No se recibió la traza de la consulta.")
    t = registros[0]
    datos = [p["datos"]["S05"] for p in r.get("pasos", []) if "S05" in p["datos"]]
    correcto = (
        t["estado"] == "validada"
        and t["objetivos"] == t["confirmados"] > 0
        and "2026-09-02" in r.get("texto", "")
        and "2031-01-09" not in r["texto"]
        and any(
            d.get("personas") == 10
            and d.get("alza_materiales_pct") == 15
            and d.get("alcance") == "obra"
            and d.get("origen_alza") == "heredado"
            and d.get("entrega") == "2026-09-02"
            for d in datos
        )
    )
    llamadas = t["presupuestos"]
    return {
        "ventana": ventana,
        "correcto": correcto,
        "estado": t["estado"],
        "ms": t["ms"],
        "llamadas": len(llamadas),
        "pares_omitidos_max": max((c["pares_omitidos"] for c in llamadas), default=0),
        "abreviadas_max": max((c["abreviadas"] for c in llamadas), default=0),
        **{
            k: sum(c[k] for c in llamadas) if llamadas and all(k in c for c in llamadas) else None
            for k in ("entrada", "prompt_tokens", "completion_tokens", "total_tokens")
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--proveedor-real",
        action="store_true",
        required=True,
        help="Autorizar dos seguimientos con el proveedor configurado. Puede generar costo.",
    )
    parser.parse_args()
    app = test_mvp.Pruebas()
    try:
        app.setUp()
        db = Path(servicio.DB)
        with closing(sqlite3.connect(db)) as con:
            asyncio.run(proyector.procesar(con, db.parent / ".grail" / db.name))
        filas = [ejecutar(app, n) for n in (65536, 24576)]
        print(json.dumps(filas, indent=2))
        return 0 if all(f["correcto"] for f in filas) and filas[-1]["pares_omitidos_max"] else 1
    finally:
        app.doCleanups()


if __name__ == "__main__":
    sys.exit(main())
