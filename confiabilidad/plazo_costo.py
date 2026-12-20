"""Evaluación temporal experimental de cumplimiento de plazo y presupuesto."""
import argparse
import csv
from datetime import date
import json
from math import exp, isfinite
from pathlib import Path

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss

from datos import simular
from inferencia import entradas

GRUPOS = ("entrenamiento", "calibracion", "prueba")
MINIMOS = (30, 10, 10)


def fecha(valor):
    return date.fromisoformat(str(valor))


def variables(p, dimension):
    """Solo campos de emisión. La unidad de alcance es m² y la moneda es CLP."""
    try:
        if not isfinite(float(p["cantidad_m2"])):
            return None
        if not fecha(p["emision"]) <= fecha(p["necesidad"]) < fecha(p["meta"]):
            return None
        x = entradas(p)
        if (int(p["equipo_plan"]) <= 0 or int(p["equipo_confirmado"]) <= 0
                or float(p["cantidad_m2"]) <= 0 or float(p["rendimiento_previo"]) <= 0
                or x[2] not in (0, 1) or x[3] not in (0, 1)):
            return None
        if dimension == "costo":
            presupuesto = int(p["presupuesto_clp"])
            if presupuesto <= 0:
                return None
            x.extend([presupuesto / float(p["cantidad_m2"]) / 100000,
                      1 / float(p["rendimiento_previo"])])
        return x if all(map(isfinite, x)) else None
    except (ValueError, TypeError, KeyError, ArithmeticError):
        return None


def resultado(p, r, dimension, sintetico):
    """Devuelve etiqueta y primera fecha en que el resultado era comprobable."""
    if not r:
        return None
    try:
        if dimension == "plazo":
            # Una no aceptación verificada al vencer también es una etiqueta.
            if not sintetico and not r.get("aceptacion") and r.get("sin_aceptacion")=="1":
                conocida = fecha(r["verificado_plazo"])
                if conocida < fecha(p["meta"]) or not str(r.get("evidencia_plazo") or "").strip():
                    return None
                return 0, conocida
            if r.get("sin_aceptacion")=="1":
                return None
            aceptacion = fecha(r["aceptacion"])
            valor = int(aceptacion <= fecha(p["meta"]))
            conocida = min(aceptacion, fecha(p["meta"])) if sintetico else fecha(r["verificado_plazo"])
            if aceptacion < fecha(p["emision"]) or (not sintetico and conocida < aceptacion):
                return None
        else:
            costo = int(r["costo_final_clp"])
            if costo < 0:
                return None
            valor = int(costo <= int(p["presupuesto_clp"]))
            conocida = fecha(r["aceptacion"] if sintetico else r["verificado_costo"])
        if dimension == "costo" and r.get("aceptacion") and conocida < fecha(r["aceptacion"]):
            return None
        if conocida < fecha(p["emision"]):
            return None
        if not sintetico and not str(r.get("evidencia_" + dimension) or "").strip():
            return None
        return valor, conocida
    except (ValueError, KeyError, TypeError):
        return None


def exigir_operativa(fila):
    # Las columnas de procedencia son opcionales en los CSV históricos. Si existen
    # deben coincidir con el lote real, tanto en la promesa como en el resultado.
    if fila.get("origen", "real") != "real" or any(
        str(fila.get(campo, False)).strip().lower() not in {"false", "0"}
        for campo in ("sintetico", "solo_simulacion")
    ):
        raise ValueError("Procedencia incompatible con una evaluación de terreno")


def particiones(filas, sintetico):
    obras, ids = {}, set()
    fechas = {g: [] for g in GRUPOS}
    for p, r, g in filas:
        if not sintetico:
            exigir_operativa(p)
            if r is not None:
                exigir_operativa(r)
        obra, clave = p["obra_id"], p["promesa_id"]
        if not isinstance(obra,str) or not obra.strip() or obra != obra.strip():
            raise ValueError("Identificador de obra inválido")
        obra = obra.upper()
        if obra == "DEMO-01" or obra.startswith("SYN-") != sintetico:
            raise ValueError("Mezcla de orígenes o proyecto sin identificar")
        if not clave or clave in ids or (r and r["promesa_id"] != clave):
            raise ValueError("Promesa repetida o cierre mal vinculado")
        ids.add(clave)
        if g == "excluida" and sintetico:
            continue
        if g not in GRUPOS or obras.setdefault(obra, g) != g:
            raise ValueError("Cada obra debe pertenecer a un único grupo")
        fechas[g].append(fecha(p["emision"]))
    grupos = [fechas[g] for g in GRUPOS if fechas[g]]
    if any(max(a) >= min(b) for a, b in zip(grupos, grupos[1:])):
        raise ValueError("Se superponen los períodos de emisión")
    return {g: min(fechas[siguiente], default=date.min)
            for g, siguiente in zip(GRUPOS, GRUPOS[1:])}


def humano(p, dimension):
    try:
        if fecha(p["fecha_humano_" + dimension]) > fecha(p["emision"]):
            return None
        valor = float(p["humano_" + dimension])
        return valor if 0 <= valor <= 1 else None
    except (KeyError, TypeError, ValueError):
        return None


def metricas(y, prob, frecuencia):
    return dict(casos=len(y), brier_modelo=float(brier_score_loss(y, prob)),
                brier_frecuencia=float(brier_score_loss(y, [frecuencia] * len(y))))


def calibracion(y,prob):
    bandas = []
    for i in range(5):
        pares = [(a, b) for a, b in zip(prob, y) if min(int(a*5), 4) == i]
        if pares:
            a, b = zip(*pares)
            bandas.append(dict(desde=i/5, casos=len(a), prevista=sum(a)/len(a),
                                           observada=sum(b)/len(b)))
    return bandas


def evaluar(filas, dimension, *, sintetico):
    if dimension not in ("plazo", "costo") or type(sintetico) is not bool:
        raise ValueError("Indica dimensión y origen")
    filas = list(filas)
    limites = particiones(filas, sintetico)
    grupos = {g: [] for g in GRUPOS}
    motivos = {}
    total = sum(g == "prueba" for _, _, g in filas)
    for p, r, g in filas:
        x = variables(p, dimension)
        cierre = resultado(p, r, dimension, sintetico)
        if g == "excluida":
            motivo = "excluida_generador"
        elif x is None:
            motivo = "emision_incompleta"
        elif cierre is None:
            motivo = "sin_cierre_verificado"
        elif g in limites and cierre[1] >= limites[g]:
            motivo = "cierre_posterior_al_corte"
        else:
            grupos[g].append((x, cierre[0], humano(p, dimension)))
            continue
        motivos[motivo] = motivos.get(motivo, 0) + 1
    informe = dict(dimension=dimension, experimental=True, sintetico=sintetico,
                   grupos={g: len(v) for g, v in grupos.items()}, excluidas=motivos,
                   prueba_total=total, cobertura_evaluable=len(grupos["prueba"])/total if total else None,
                   comparacion_humana=None, abstencion=None)
    humanos = sum(h is not None for _,_,h in grupos["prueba"])
    informe["cobertura_humana"] = humanos/len(grupos["prueba"]) if grupos["prueba"] else None
    informe["cobertura_pareada_total"] = 0 if total else None
    for g, minimo in zip(GRUPOS, MINIMOS):
        if len(grupos[g]) < minimo or len({f[1] for f in grupos[g]}) < 2:
            informe["abstencion"] = f"Faltan {minimo} casos o ambas clases en {g}"
            return informe
    x, y, _ = zip(*grupos["entrenamiento"])
    xc, yc, _ = zip(*grupos["calibracion"])
    xt, yt, personas = zip(*grupos["prueba"])
    modelo = LogisticRegression().fit(x, y)
    ajuste = LogisticRegression().fit(modelo.decision_function(xc).reshape(-1, 1), yc)
    logits = ajuste.decision_function(modelo.decision_function(xt).reshape(-1, 1))
    prob = [1 / (1 + exp(-max(-700, float(z)))) for z in logits]
    frecuencia = sum(y) / len(y)
    informe.update(metricas(yt, prob, frecuencia), bandas=[])
    informe["bandas"] = calibracion(yt,prob)
    if dimension=="costo":
        brechas = [abs(b["prevista"]-b["observada"]) for b in informe["bandas"]]
        informe["brecha_maxima"] = max(brechas)
        informe["error_calibracion"] = sum(b["casos"]*gap for b,gap in zip(informe["bandas"],brechas))/len(yt)
    comunes = [(a, b, c) for a, b, c in zip(yt, prob, personas) if c is not None]
    informe["cobertura_pareada_total"] = len(comunes)/total
    if comunes:
        obs, pred, hum = zip(*comunes)
        informe["comparacion_humana"] = dict(**metricas(obs, pred, frecuencia),
                                              brier_humano=float(brier_score_loss(obs, hum)),
                                              bandas_modelo=calibracion(obs,pred),
                                              bandas_humano=calibracion(obs,hum),
                                              bandas_frecuencia=calibracion(obs,[frecuencia]*len(obs)))
    if informe["brier_modelo"] >= informe["brier_frecuencia"]:
        informe["abstencion"] = "Sin mejora frente a la frecuencia histórica"
    elif sintetico:
        informe["abstencion"] = "Solo simulación"
    elif dimension=="costo" and informe["brecha_maxima"]>0.20:
        informe["abstencion"] = "La brecha de calibración supera 20 puntos en una banda"
    elif len(comunes)<MINIMOS[2] or len({fila[0] for fila in comunes})<2:
        informe["abstencion"] = "Faltan cierres comparables con pronóstico humano y ambas clases"
    return informe


def leer_reales(directorio):
    def leer(nombre):
        with (directorio / nombre).open(encoding="utf-8-sig", newline="") as archivo:
            for fila in csv.DictReader(archivo):
                if fila.get("origen") != "real":
                    raise ValueError("Solo se admiten filas de origen real explícito")
                exigir_operativa(fila)
                yield fila
    resultados = {}
    for r in leer("resultados.csv"):
        if r["promesa_id"] in resultados:
            raise ValueError("Cierre repetido")
        resultados[r["promesa_id"]] = r
    filas = [(p, resultados.pop(p["promesa_id"], None), p["grupo"]) for p in leer("promesas.csv")]
    if resultados:
        raise ValueError("Hay cierres sin promesa")
    return filas


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    origen = parser.add_mutually_exclusive_group(required=True)
    origen.add_argument("--sintetico", action="store_true")
    origen.add_argument("--reales", type=Path, metavar="DIRECTORIO")
    args = parser.parse_args()
    datos = list(simular()) if args.sintetico else leer_reales(args.reales)
    print(json.dumps([evaluar(datos, d, sintetico=args.sintetico) for d in ("plazo", "costo")],
                     ensure_ascii=False, indent=2, allow_nan=False))
