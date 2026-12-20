"""Comparar conversaciones completas sobre la obra sintética sin modificar el perfil de IA."""

import argparse
import json
import math
import os
import sqlite3
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mvp"))

import ciclo
import consistencia
import gateway


def argumentos(argv):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--proveedor-real", action="store_true", help="Usar la API configurada. Puede generar coste."
    )
    p.add_argument(
        "--max-llamadas", type=int, help="Límite total de solicitudes reales de todas las variantes."
    )
    p.add_argument("--modelo", action="append", help="ID de modelo del mismo proveedor. Se puede repetir.")
    p.add_argument(
        "--estrategia", choices=consistencia.ESTRATEGIAS, action="append", help="Se puede repetir."
    )
    p.add_argument(
        "--tarea", choices=consistencia.TAREAS, action="append", help="Por defecto, las seis tareas."
    )
    p.add_argument("--repeticiones", type=int, choices=range(1, 6), default=5)
    p.add_argument(
        "--tarifa",
        nargs=3,
        metavar=("MODELO", "ENTRADA", "SALIDA"),
        action="append",
        help="USD por millón de tokens del modelo indicado. Se puede repetir.",
    )
    p.add_argument("--guardar", action="store_true", help="Guardar mediciones locales para administración.")
    args = p.parse_args(argv)
    if args.proveedor_real:
        if not args.max_llamadas or not 1 <= args.max_llamadas <= 2000:
            p.error("Define --max-llamadas entre 1 y 2000 para la ejecución real.")
    elif args.max_llamadas is not None or args.modelo or args.tarifa:
        p.error("Los modelos, las tarifas y el presupuesto requieren --proveedor-real.")
    if any(len(set(xs)) != len(xs) for xs in (args.tarea, args.estrategia, args.modelo) if xs):
        p.error("Cada tarea, modelo y estrategia debe aparecer una sola vez.")
    args.tarea = args.tarea or list(consistencia.TAREAS)
    args.estrategia = args.estrategia or ["normal"]
    if len(args.modelo or [None]) * len(args.estrategia) > 12:
        p.error("Se admiten hasta doce combinaciones por comparación.")
    return args


def comparar(args):
    if args.proveedor_real:
        perfil, clave = gateway._perfil("deepseek")
        modelos = args.modelo or [perfil["modelo"]]
        transporte = ciclo.Transporte(args.max_llamadas, gateway._enviar)
    else:
        perfil, clave = {"modelo": "control-local", "base": "http://localhost/v1"}, ""
        modelos = [perfil["modelo"]]
        transporte = ciclo.Transporte(None)
    if any(not consistencia.modelo_publico(m) or (clave and clave in m) for m in modelos):
        raise ValueError
    tarifas = {}
    for nombre, entrada, salida in args.tarifa or []:
        importe = float(entrada), float(salida)
        if (
            nombre not in modelos
            or nombre in tarifas
            or any(not math.isfinite(x) or x < 0 or x > 1_000_000 for x in importe)
        ):
            raise ValueError
        tarifas[nombre] = importe

    # Alternar el orden entre repeticiones evita favorecer siempre a la primera variante.
    variantes = {(m, e): [] for m in modelos for e in args.estrategia}
    with ciclo.obra() as db:
        for i in range(args.repeticiones):
            for tarea in args.tarea:
                for modelo, estrategia in reversed(variantes) if i % 2 else variantes:
                    temporal = dict(perfil, modelo=modelo, limitar_tokens=True)
                    if modelo != perfil["modelo"]:
                        temporal.pop("thinking", None)
                    intento = ciclo.ejecutar(
                        db, tarea, transporte, temporal, clave, estrategia, tarifas.get(modelo)
                    )
                    variantes[modelo, estrategia].append(intento)
    modo = "real" if args.proveedor_real else "simulado"
    lotes = [consistencia.lote(modo, m, e, datos) for (m, e), datos in variantes.items()]
    resumen = {"llamadas": transporte.llamadas, "informes": [consistencia.informe(lote) for lote in lotes]}
    if args.guardar:
        consistencia.guardar(lotes)
    return resumen


def main(argv=None):
    args = argumentos(argv)
    try:
        # Igual que iniciar.py (panel integrado). El arranque nativo tiene otra ruta por defecto.
        predeterminada = Path(__file__).resolve().parents[2] / ".local" / "ensayos.sqlite3"
        base = Path(os.environ.get("OBRA_DB", str(predeterminada))).expanduser()
        if not base.is_absolute():
            raise ValueError
        with patch.dict(os.environ, OBRA_DB=str(base.resolve())):
            resultados = comparar(args)
    except ciclo.SinPresupuesto:
        print("Se alcanzó el límite de llamadas. Comparación incompleta y sin guardar.", file=sys.stderr)
        return 2
    except (ValueError, OSError, sqlite3.Error, gateway.NoDisponible):
        print("Revisa el perfil, las tarifas, GRAIL y el almacenamiento local.", file=sys.stderr)
        return 2
    print(json.dumps(resultados, ensure_ascii=False, indent=2))
    return 0 if all(i["total"]["exitos"] == i["total"]["intentos"] for i in resultados["informes"]) else 1


if __name__ == "__main__":
    sys.exit(main())
