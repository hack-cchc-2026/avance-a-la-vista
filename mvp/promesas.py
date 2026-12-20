"""Registro de compromisos por ensayo. La emisión nunca se modifica."""
from datetime import date
import hashlib
import json
from math import isfinite
from pathlib import Path
import sys
import uuid

import motor

ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT.parent))
from confiabilidad.inferencia import indice

MODELO = ROOT / ".local" / "modelo_plazo.json"


def preparar(con):
    con.execute("""CREATE TABLE IF NOT EXISTS promesas (
        id TEXT PRIMARY KEY, ensayo INTEGER NOT NULL, partida TEXT NOT NULL,
        emision INTEGER UNIQUE NOT NULL REFERENCES eventos(version),
        cierre INTEGER UNIQUE REFERENCES eventos(version))""")
    con.execute("""CREATE UNIQUE INDEX IF NOT EXISTS abierta
                   ON promesas(ensayo, partida) WHERE cierre IS NULL""")


def listar(con, ensayo):
    filas = con.execute("""SELECT a.detalle,b.detalle,p.emision,p.cierre
        FROM promesas p JOIN eventos a ON a.version=p.emision
        LEFT JOIN eventos b ON b.version=p.cierre
        WHERE p.ensayo=? ORDER BY p.emision DESC""", (ensayo,))
    return [dict(**json.loads(a)["promesa"], resultado=json.loads(b)["promesa"] if b else None,
                 version_emision=v, version_cierre=w) for a, b, v, w in filas]


def texto(b, k):
    x = b.get(k)
    if not isinstance(x, str) or not 2 <= len(x.strip()) <= 120:
        raise ValueError(f"Completa {k} con 2 a 120 caracteres.")
    return x.strip()


def numero(b, k, maximo, decimal=False):
    x = b.get(k)
    if type(x) not in ((float, int) if decimal else (int,)) or not 0 < x <= maximo or not isfinite(x):
        raise ValueError(f"Valor inválido para {k}.")
    return x


def pronosticar(p):
    dias = (date.fromisoformat(p["meta"]) - date.fromisoformat(p["necesidad"])).days
    capacidad = dias * 8 * p["equipo_plan"] * p["rendimiento_previo"] / p["cantidad"]
    if not 0.79 <= capacidad <= 1.57 or p["unidad"] != "m2" or not 7 <= dias <= 28 or p["equipo_plan"] not in (6, 8, 12) or (
        p["equipo_plan"] - p["equipo_confirmado"] > 2 or not 0.11 <= p["rendimiento_previo"] <= 0.35
    ):
        return dict(indice=None, aviso="Fuera del ámbito del simulador de plazo.")
    try:
        raw = MODELO.read_bytes()
        modelo = json.loads(raw)
        valor = indice(p, modelo, demo=True)
        return dict(indice=round(valor, 1), modelo=modelo["version"],
                    huella=hashlib.sha256(raw).hexdigest())
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError):
        return dict(indice=None, aviso="Índice local ausente o incompatible.")


def emitir(con, estado, b):
    k = texto(b, "partida")
    fila = next((r for r in motor.calcular(estado)["partidas"] if r["id"] == k), None)
    if not fila or fila["avance"] >= fila["total"]:
        raise ValueError("Elige una partida abierta.")
    if con.execute("SELECT 1 FROM promesas WHERE ensayo=? AND partida=? AND cierre IS NULL",
                   (estado["ronda"], k)).fetchone():
        raise ValueError("La partida ya tiene una promesa abierta.")
    inicio = date.fromisoformat(texto(b, "necesidad"))
    meta = date.fromisoformat(texto(b, "meta"))
    if not motor.CUT < inicio < meta:
        raise ValueError("El inicio debe ser posterior al corte y anterior a la meta.")
    plan = numero(b, "equipo_plan", 500)
    rol = texto(b, "rol")
    if rol not in ("Administración", "Terreno", "Dirección", "Bodega"):
        raise ValueError("Rol desconocido.")
    if any(type(b.get(x)) is not bool for x in ("pedido_confirmado", "bloqueo")):
        raise ValueError("Confirma suministro y restricciones.")
    p = dict(id=uuid.uuid4().hex, obra_id=motor.OBRA, partida=k, emision=str(motor.CUT),
             responsable=texto(b, "responsable"), rol=rol, evidencia=texto(b, "evidencia"),
             necesidad=str(inicio), meta=str(meta), cantidad=fila["total"]-fila["avance"],
             unidad=fila["unidad"], equipo_plan=plan, equipo_confirmado=numero(b, "equipo_confirmado", plan),
             presupuesto_clp=numero(b, "presupuesto_clp", 10**12),
             rendimiento_previo=numero(b, "rendimiento_previo", 100000, True),
             pedido_confirmado=b["pedido_confirmado"], bloqueo=b["bloqueo"],
             version_base=b["version"], fin_motor=fila["proyectado"])
    if p["unidad"] == "m2":
        p["cantidad_m2"] = p["cantidad"]
    return dict(**p, **pronosticar(p))


def cerrar(con, estado, b):
    p = next((x for x in listar(con, estado["ronda"]) if x["id"] == b.get("id")), None)
    if not p or p["resultado"]:
        raise ValueError("Promesa inexistente o ya verificada en este ensayo.")
    fecha = date.fromisoformat(texto(b, "aceptacion"))
    if fecha < date.fromisoformat(p["necesidad"]):
        raise ValueError("La aceptación no puede anteceder al inicio.")
    return dict(id=p["id"], partida=p["partida"], meta=p["meta"], aceptacion=str(fecha),
                acta=texto(b, "acta"), verificador=texto(b, "verificador"),
                plazo=int(str(fecha) <= p["meta"]), atraso=(fecha-date.fromisoformat(p["meta"])).days)


def guardar(con, estado, b, anotar):
    alta = b["accion"] == "prometer"
    p = (emitir if alta else cerrar)(con, estado, b)
    tipo = "Promesa emitida" if alta else "Promesa verificada"
    v = anotar(con, tipo + " · " + p["partida"], estado, {"promesa": p})
    if alta:
        con.execute("INSERT INTO promesas(id,ensayo,partida,emision) VALUES(?,?,?,?)",
                    (p["id"], estado["ronda"], p["partida"], v))
    else:
        con.execute("UPDATE promesas SET cierre=? WHERE id=?", (v, p["id"]))


def ejemplos(con, ensayo):
    # Una etiqueta requiere un acta. No exportar personas, archivos ni texto libre.
    filas = []
    for p in listar(con, ensayo):
        r = p["resultado"]
        if not r or p["unidad"] != "m2":
            continue
        campos = ("obra_id", "partida", "emision", "necesidad", "meta", "cantidad_m2",
                  "equipo_plan", "equipo_confirmado", "rendimiento_previo",
                  "pedido_confirmado", "bloqueo", "presupuesto_clp")
        filas.append(dict(promesa_id=p["id"], sintetico=True, entradas=dict(sintetico=True, **{k:p[k] for k in campos}),
                          resultado=dict(aceptacion=r["aceptacion"], plazo=r["plazo"])))
    return dict(ensayo=ensayo, sintetico=True, solo_simulacion=True, ejemplos=filas)
