"""Evaluación B6 y B7 en obras independientes. Sin uso operativo."""
import argparse
from pathlib import Path
from collections import Counter, defaultdict
from datetime import date
import json
from math import isfinite, log
from statistics import mean

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss

from datos import SEMILLA, simular
from plazo_costo import calibracion, leer_reales, particiones

GRUPOS = ("entrenamiento", "calibracion", "prueba")
DIMENSIONES = ("productividad", "abastecimiento")


def fecha(valor):
    return date.fromisoformat(str(valor))


def positivo(valor):
    if isinstance(valor, bool) or not isfinite(float(valor)) or float(valor) <= 0:
        raise ValueError("Medición inválida")
    return float(valor)


class MaterialPendiente(ValueError):
    """Falta acreditar la disponibilidad total del material."""


def estado_material(r):
    """Los hitos son fechas. Solo disponible significa totalidad utilizable."""
    previo, estado = None, "sin_evidencia"
    for campo in ("despacho", "recepcion_parcial", "disponible"):
        if r.get(campo) not in (None, ""):
            actual = fecha(r[campo])
            if previo and actual < previo:
                raise ValueError("Hitos de suministro fuera de orden")
            previo, estado = actual, campo
    return estado


def entradas(p, dimension):
    """Variables disponibles en el instante de emisión. Nunca recibe el cierre."""
    if dimension == "productividad":
        if p.get("unidad", "m2") not in ("m2", "m²"):
            raise ValueError("Unidad de producción incompatible")
        previo = positivo(p["rendimiento_previo"])
        objetivo = positivo(p["rendimiento_meta"])
        return [log(previo / objetivo)]
    if dimension == "abastecimiento":
        dias = (fecha(p["necesidad"]) - fecha(p["emision"])).days
        if dias < 0 or str(p["pedido_confirmado"]) not in ("0", "1"):
            raise ValueError("Pedido o fecha de necesidad inválidos")
        return [int(p["pedido_confirmado"]), dias]
    raise ValueError("Dimensión desconocida")


def cierre(p, r, dimension):
    """Devuelve fecha de conocimiento, etiqueta y error de rendimiento si aplica."""
    if dimension == "productividad":
        if any(f.get("unidad", "m2") not in ("m2", "m²") for f in (p, r)):
            raise ValueError("Unidad de medición incompatible")
        real = round(positivo(p["cantidad_m2"]) / positivo(r["hh_productivas"]), 4)
        if real != positivo(r["rendimiento_real"]):
            raise ValueError("Rendimiento sin respaldo en horas")
        meta = positivo(p["rendimiento_meta"])
        return fecha(r["aceptacion"]), int(real >= meta), abs(real - meta)
    if dimension != "abastecimiento":
        raise ValueError("Dimensión desconocida")
    estado = estado_material(r)
    if estado != "disponible":
        raise MaterialPendiente(estado)
    disponible = fecha(r["disponible"])
    return disponible, int(disponible <= fecha(p["necesidad"])), None


def evaluar_tipo(filas, dimension, limites, *, terreno=False):
    grupos = {g: [] for g in GRUPOS}
    descartes = Counter()
    for p, r, grupo in filas:
        if grupo == "excluida":
            descartes["excluida_por_simulador"] += 1
            continue
        try:
            x = entradas(p, dimension)
            if terreno:
                r = r or {}
                if any(fecha(r[k]) <= fecha(p["emision"])
                       for k in ("despacho", "recepcion_parcial", "disponible") if r.get(k)):
                    raise ValueError("Hito anterior o simultáneo a la emisión")
            conocida, y, error = cierre(p, r, dimension)
            if terreno:
                verificada = fecha(r["verificado_abastecimiento"])
                if verificada < conocida or not (r.get("evidencia_abastecimiento") or "").strip():
                    raise ValueError("Falta respaldo de disponibilidad")
                conocida = verificada
            if conocida < fecha(p["emision"]):
                raise ValueError("Fecha inconsistente")
        except MaterialPendiente as fallo:
            descartes[str(fallo)] += 1
            continue
        except (KeyError, ValueError, TypeError, OverflowError):
            descartes["datos_incompletos_o_incompatibles"] += 1
            continue
        if grupo in limites and conocida >= limites[grupo]:
            descartes["resultado_posterior_al_corte"] += 1
            continue
        grupos[grupo].append((x, y, error))

    resumen = dict(operativo=False, descartes=dict(descartes),
                   muestras={g: len(v) for g, v in grupos.items()},
                   promesas_prueba=sum(g == "prueba" for _, _, g in filas))
    total = resumen["promesas_prueba"]
    resumen["cobertura_resultados"] = len(grupos["prueba"]) / total if total else None
    if any(len(grupos[g]) < minimo or len({y for _, y, _ in grupos[g]}) < 2
           for g, minimo in zip(GRUPOS, (30, 10, 10))):
        return dict(resumen, abstencion="Faltan muestras o variedad de resultados por grupo.")

    x, y, _ = zip(*grupos["entrenamiento"])
    xc, yc, _ = zip(*grupos["calibracion"])
    xt, yt, errores = zip(*grupos["prueba"])
    modelo = LogisticRegression().fit(x, y)
    ajuste = LogisticRegression().fit(modelo.decision_function(xc).reshape(-1, 1), yc)
    pred = ajuste.predict_proba(modelo.decision_function(xt).reshape(-1, 1))[:, 1]
    brier = float(brier_score_loss(yt, pred))
    referencia = float(brier_score_loss(yt, [mean(y)] * len(yt)))
    resumen.update(brier_modelo=brier, brier_frecuencia=referencia,
                   cumplimiento=mean(yt), probabilidad_media=float(pred.mean()))
    if dimension == "productividad":
        resumen["error_absoluto_medio_meta_m2_hh"] = mean(errores)
    if dimension == "abastecimiento":
        bandas = calibracion(yt, pred.tolist())
        resumen["calibracion"] = bandas
        resumen["error_calibracion"] = sum(
            b["casos"] * abs(b["prevista"] - b["observada"]) for b in bandas) / len(yt)
    if brier >= referencia:
        resumen["abstencion"] = "No mejora la frecuencia histórica."
    return resumen


def evaluar(filas):
    """Exige particiones disjuntas por obra y conserva el corte temporal global."""
    tipos = defaultdict(list)
    obras, emisiones, ids = {}, defaultdict(list), set()
    for p, r, grupo in filas:
        obra, clave = p["obra_id"], p["promesa_id"]
        if not obra.startswith("SYN-") or clave != r["promesa_id"] or clave in ids:
            raise ValueError("Se requieren pares sintéticos únicos.")
        ids.add(clave)
        if grupo != "excluida":
            if grupo not in GRUPOS or obras.setdefault(obra, grupo) != grupo:
                raise ValueError("Partición desconocida o cruce de obras.")
            emisiones[grupo].append(fecha(p["emision"]))
        tipos[p.get("tipo_partida", "terminaciones")].append((p, r, grupo))
    if any(not emisiones[g] for g in GRUPOS):
        return dict(operativo=False, abstencion="Falta una partición temporal independiente.")
    limites = {g: min(emisiones[sig]) for g, sig in zip(GRUPOS, GRUPOS[1:])}
    if any(max(emisiones[g]) >= limite for g, limite in limites.items()):
        raise ValueError("Las emisiones de grupos distintos se superponen.")
    return dict(sintetico=True, operativo=False, por_tipo={
        tipo: {d: evaluar_tipo(datos, d, limites) for d in DIMENSIONES}
        for tipo, datos in tipos.items()})


def evaluar_terreno(directorio):
    """Evalúa CSV privados y devuelve únicamente métricas agregadas por tipo."""
    filas = leer_reales(directorio)
    limites = particiones(filas, sintetico=False)
    tipos = defaultdict(list)
    for p, r, grupo in filas:
        tipo = (p.get("tipo_partida") or "").strip()
        if not tipo or p["obra_id"].upper().startswith("DEMO"):
            raise ValueError("Revisa tipo de partida y origen de la obra.")
        tipos[tipo].append((p, r, grupo))
    if not filas:
        raise ValueError("Faltan promesas.")
    return dict(sintetico=False, operativo=False, por_tipo={
        tipo: dict(abastecimiento=evaluar_tipo(datos, "abastecimiento", limites, terreno=True))
        for tipo, datos in tipos.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reales", type=Path, help="Directorio privado de abastecimiento")
    args = parser.parse_args()
    informe = evaluar_terreno(args.reales) if args.reales else dict(semilla=SEMILLA, **evaluar(simular()))
    print(json.dumps(informe, indent=2, ensure_ascii=False))
