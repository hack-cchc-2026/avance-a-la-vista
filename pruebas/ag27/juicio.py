"""Oráculo de v1. Evaluar el evento y la evidencia, además del texto final."""

import re

import harness
from tareas import ALZA, fuente


def _plan(turno, eventos):
    metas = next((e["metas"] for e in eventos if e["tipo"] == "objetivos"), [])
    if not any(e["tipo"] == "proveedor" and e.get("fase") == "auditoria_plan" for e in eventos):
        return False
    # Dos preguntas a la misma herramienta requieren dos objetivos distintos.
    pendientes = list(metas)
    for indicador in turno.objetivos:
        opciones = [
            m
            for m in pendientes
            if fuente(turno, indicador) in m["herramientas"] and m.get("partida", "P165") == "P165"
        ]
        elegida = next((m for m in opciones if m.get("indicador") == indicador), None)
        if not elegida:
            elegida = next((m for m in opciones if not m.get("indicador")), None)
        if not elegida:
            return False
        pendientes.remove(elegida)
    return True


def _motor(turno, lecturas):
    if turno.personas:
        seguimiento = turno.personas == 10 and "utilidad" not in turno.objetivos
        alza = 15 if turno == ALZA or seguimiento else 0
        origen = "heredado" if seguimiento else "explícito" if turno == ALZA else "predeterminado"
        return any(
            d.get("personas") == turno.personas
            and d.get("alza_materiales_pct") == alza
            and d.get("alcance") == "obra"
            and d.get("origen_alza") == origen
            and (d.get("utilidad") == 13578961 if turno == ALZA else d.get("entrega") == "2026-09-02")
            for d in lecturas.get("S05", [])
        )
    if "faltante" in turno.objetivos and not any(
        f.get("recurso") == "R165-02" and f.get("conciliado") and str(f.get("faltante")) == "4.686"
        for d in lecturas.get("B03", [])
        for f in d.get("recursos", [])
    ):
        return False
    if "entrega" in turno.objetivos:
        return any(d.get("entrega") == "2026-09-04" for d in lecturas.get("C01", []))
    return "personas" not in turno.objetivos or bool(lecturas.get("GRAIL"))


def _hecho(turno, h, indicador):
    if h.get("indicador") != indicador:
        return False
    if indicador == "faltante":
        return (
            h.get("recurso") == "R165-02"
            and h["valor"] == "4.686"
            and h.get("partida") == "P165"
            and h.get("unidad") == "m2"
        )
    if indicador == "utilidad":
        return h["valor"] == "13578961" and h.get("unidad") == "clp"
    if indicador == "entrega":
        return h["valor"] == ("2026-09-02" if turno.personas else "2026-09-04")
    return h["valor"] == "8" and h.get("unidad") == "personas"


def _respuesta(turno, pasos, texto, objetivos):
    # Revalidar el texto publicado. Una fecha en la herramienta no equivale a contestar.
    evidencias = {}
    for paso in pasos:
        codigo, datos = next(iter(paso["datos"].items()))
        sol = paso["solicitud"]
        evidencias[sol["referencia"][1:]] = {"codigo": codigo, "datos": datos, "partida": sol["partida"]}
    hechos = {}
    try:
        harness.verificar(texto, evidencias, hechos)
    except ValueError:
        return False
    return all(
        any(
            _hecho(turno, h, obj)
            for p in pasos
            if p["solicitud"]["herramienta"] == fuente(turno, obj)
            for h in hechos.get(p["solicitud"]["referencia"][1:], [])
        )
        for obj in objetivos
    )


def evaluar_turno(turno, eventos, traza):
    lecturas = {}
    for e in eventos:
        if e["tipo"] == "herramienta":
            lecturas.setdefault(e["codigo"], []).append(e["datos"])
    r = eventos[-1]
    pasos, texto = r.get("pasos", []), r.get("texto", "")
    estados = [m["estado"] for m in r.get("suficiencia", [])]
    sin_precio = turno.objetivos == ("entrega", "utilidad")
    objetivos = ("entrega",) if sin_precio else turno.objetivos
    datos = {
        "recuperacion": None,
        "planificacion": _plan(turno, eventos),
        "ejecucion": _motor(turno, lecturas),
        "respaldo": False,
        "abstencion": None,
        "respuesta": False,
    }
    if "personas" in objetivos:
        datos["recuperacion"] = any(
            c["estado"] == "verificada" and c["seleccion"] for c in traza.get("consultas", [])
        ) and any(
            f.get("fuente") == "eventos:1" for d in lecturas.get("GRAIL", []) for f in d.get("evidencias", [])
        )
    if sin_precio:
        datos["abstencion"] = (
            "sin_cotizacion" in estados
            and r.get("parcial") == "fuentes"
            and "cotiza" in texto.casefold()
            and any(
                d.get("tiene_cotizacion", d.get("cotizacion_disponible")) is False and d.get("utilidad") is None
                for d in lecturas.get("S05", [])
                if d.get("personas") == 10
            )
            and not any(h["indicador"] in ("utilidad", "neto") for p in pasos for h in p.get("hechos", []))
        )
    if r["tipo"] != "resultado" or r.get("aclaracion"):
        return datos
    balance = (
        estados.count("confirmada") >= len(objetivos)
        and all(s == "confirmada" or (sin_precio and s == "sin_cotizacion") for s in estados)
        and traza.get("estado") == ("parcial" if sin_precio else "validada")
    )
    datos["respaldo"] = balance and all(
        any(
            _hecho(turno, h, obj) and (obj != "personas" or h.get("origen") == "eventos:1")
            for p in pasos
            if p["solicitud"]["herramienta"] == fuente(turno, obj)
            and p["solicitud"]["referencia"] in traza["citas"]
            for h in p.get("hechos", [])
        )
        for obj in objetivos
    )
    if "personas" in objetivos:
        datos["respaldo"] &= any(c.get("citada") and c.get("filas_vinculadas") for c in traza["consultas"])
    # El pie de límites de AG25 lo emite el servidor. Evaluar el texto del agente por separado.
    cuerpo = re.split(r"\nO\d+ · ", texto)[0]
    datos["respuesta"] = bool(cuerpo) and _respuesta(turno, pasos, cuerpo, objetivos)
    return datos
