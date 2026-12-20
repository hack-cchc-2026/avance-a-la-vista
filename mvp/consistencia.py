"""AG27. El panel solo recibe agregados de tareas sintéticas de catálogo cerrado."""

import json
import math
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

import perfil_ia
import resguardo

VERSION = "p165-v1"
FASES = ("recuperacion", "planificacion", "ejecucion", "respaldo", "abstencion", "respuesta")
ESTRATEGIAS = {"normal": 32768, "compacta": 24576}
TAREAS = {
    "alza": ("Utilidad con alza de materiales", "Simulación"),
    "seguimiento": ("Cambio de cuadrilla en el mismo hilo", "Simulación"),
    "bodega": ("Disponibilidad de placa", "Inventario"),
    "doble": ("Faltante y entrega de la obra", "Planificación"),
    "cotizacion": ("Utilidad sin cotización de refuerzo", "Abstención"),
    "grail": ("Dotación del cierre en GRAIL", "Memoria"),
}


def modelo_publico(nombre):
    return (
        isinstance(nombre, str)
        and bool(re.fullmatch(r"[a-zA-Z0-9._:@+/-]{1,180}", nombre))
        and not resguardo.reservado(nombre)
    )


def _exigir(condicion):
    if not condicion:
        raise ValueError("Medición de consistencia no válida.")


def _porcentaje(valores):
    return round(100 * sum(valores) / len(valores), 2) if valores else None


def _fila(nombre, por_tarea):
    filas = [f for grupo in por_tarea for f in grupo]
    exitos = sum(f["exito"] for f in filas)
    completas = all(len(grupo) == 5 for grupo in por_tarea)
    # Las cinco ejecuciones de una misma tarea deben haber tenido éxito.
    estables = [all(f["exito"] for f in grupo) for grupo in por_tarea] if completas else []
    proveedor = sum(f["proveedor"] for f in filas)
    tokens = [f["tokens"] for f in filas]
    costes = [f["usd"] for f in filas]
    return {
        "nombre": nombre,
        "intentos": len(filas),
        "exitos": exitos,
        "tasa": _porcentaje([f["exito"] for f in filas]),
        "pass5": _porcentaje(estables),
        "ms": round(sum(f["ms"] for f in filas) / len(filas), 2),
        "tokens": sum(tokens) if None not in tokens else None,
        "usd_por_exito": round(sum(costes) / exitos, 9) if exitos and None not in costes else None,
        "fallos_proveedor": proveedor,
        "fallos_agente": len(filas) - proveedor - exitos,
        "fases": {k: _porcentaje([f["fases"][k] for f in filas if f["fases"][k] is not None]) for k in FASES},
    }


def informe(lote):
    """Derivar todos los totales de los mismos intentos. Nunca reenviar el JSON almacenado."""
    _exigir(set(lote) == {"fecha", "version", "modo", "modelo", "estrategia", "intentos"})
    _exigir(lote["version"] == VERSION and lote["modo"] in ("simulado", "real"))
    _exigir(modelo_publico(lote["modelo"]) and lote["estrategia"] in ESTRATEGIAS)
    fecha = datetime.strptime(lote["fecha"], "%Y-%m-%dT%H:%M:%SZ")
    grupos = {}
    for f in lote["intentos"]:
        _exigir(set(f) == {"tarea", "fases", "ms", "tokens", "usd", "proveedor"})
        _exigir(f["tarea"] in TAREAS and type(f["proveedor"]) is bool)
        _exigir(set(f["fases"]) == set(FASES))
        _exigir(all(v is None or type(v) is bool for v in f["fases"].values()))
        _exigir(
            all(f["fases"][k] is not None for k in ("planificacion", "ejecucion", "respaldo", "respuesta"))
        )
        _exigir(f["tokens"] is None or (type(f["tokens"]) is int and 0 <= f["tokens"] < 2**40))
        for n in [f["ms"]] + ([] if f["usd"] is None else [f["usd"]]):
            _exigir(type(n) in (int, float) and math.isfinite(n) and 0 <= n < 10**12)
        exito = not f["proveedor"] and False not in f["fases"].values()
        grupos.setdefault(f["tarea"], []).append(dict(f, exito=exito))
    _exigir(grupos and len({len(g) for g in grupos.values()}) == 1 and len(next(iter(grupos.values()))) <= 5)
    categorias = {}
    for k, g in grupos.items():
        categorias.setdefault(TAREAS[k][1], []).append(g)
    return {
        "fecha": fecha.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "version": VERSION,
        "modo": lote["modo"],
        "modelo": lote["modelo"],
        "estrategia": lote["estrategia"],
        "total": _fila("Todas las tareas", grupos.values()),
        "tareas": [_fila(TAREAS[k][0], [g]) for k, g in grupos.items()],
        "categorias": [_fila(k, gs) for k, gs in categorias.items()],
    }


def lote(modo, modelo, estrategia, intentos):
    fecha = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "fecha": fecha,
        "version": VERSION,
        "modo": modo,
        "modelo": modelo,
        "estrategia": estrategia,
        "intentos": intentos,
    }


def _ruta():
    perfil, _ = perfil_ia.rutas()
    ruta = perfil.with_name(perfil.name.removesuffix(".ia.sqlite3") + ".ag27.sqlite3")
    if ruta.parent.is_symlink() or ruta.is_symlink() or (ruta.exists() and ruta.stat().st_nlink != 1):
        raise ValueError("Ruta de métricas no disponible.")
    return ruta


def guardar(lotes):
    """Solo en la CLI con --guardar. Los intentos contienen identificadores fijos y números."""
    filas = []
    for datos in lotes:
        informe(datos)
        filas.append((json.dumps(datos, allow_nan=False),))
    _exigir(1 <= len(filas) <= 12)
    ruta = _ruta()
    ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(ruta, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    os.close(fd)
    with closing(sqlite3.connect(ruta)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS lotes(id INTEGER PRIMARY KEY, datos TEXT NOT NULL)")
        db.executemany("INSERT INTO lotes(datos) VALUES(?)", filas)
        db.execute("DELETE FROM lotes WHERE id NOT IN (SELECT id FROM lotes ORDER BY id DESC LIMIT 12)")


def leer():
    informes = []
    ruta = _ruta()
    if ruta.exists():
        with closing(sqlite3.connect(ruta.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            for (texto,) in db.execute(
                "SELECT datos FROM lotes WHERE length(datos)<=65536 ORDER BY id DESC LIMIT 12"
            ):
                try:
                    informes.append(informe(json.loads(texto)))
                except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
                    continue
    return {"informes": informes}
