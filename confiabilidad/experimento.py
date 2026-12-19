"""Entrena el índice sintético de plazo y exporta conjuntos separados."""
import argparse
import csv
import json
from pathlib import Path

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss

from datos import DIMENSIONES, SEMILLA, etiquetas, simular

from inferencia import VARIABLES, entradas, indice


def entrenar(filas):
    def conjunto(grupo):
        pares = [(entradas(p), etiquetas(p, r)["plazo"]) for p, r, g in filas if g == grupo]
        return list(zip(*pares))

    x, y = conjunto("entrenamiento")
    xc, yc = conjunto("calibracion")
    modelo = LogisticRegression().fit(x, y)
    ajuste = LogisticRegression().fit(modelo.decision_function(xc).reshape(-1, 1), yc)
    factor = ajuste.coef_[0, 0]
    return dict(version="plazo-sintetico-v2", solo_simulacion=True,
                intercepto=float(ajuste.intercept_[0] + factor * modelo.intercept_[0]),
                pesos=dict(zip(VARIABLES, (factor * modelo.coef_[0]).tolist())),
                frecuencia=sum(y) / len(y))


def evaluar(filas, modelo):
    predicciones = []
    for p, r, grupo in filas:
        if grupo == "prueba":
            predicciones.append(dict(promesa_id=p["promesa_id"], indice_plazo=round(indice(p, modelo), 4),
                                     plazo=etiquetas(p, r)["plazo"]))
    y = [f["plazo"] for f in predicciones]
    prob = [f["indice_plazo"]/100 for f in predicciones]
    bandas = []
    for i in range(5):
        pares = [(a, b) for a, b in zip(prob, y) if min(int(a*5), 4) == i]
        if pares:
            a, b = zip(*pares)
            bandas.append(dict(desde=20*i, casos=len(a), indice_medio=round(100*sum(a)/len(a), 2),
                               cumplimiento_pct=round(100*sum(b)/len(b), 2)))
    return predicciones, dict(brier_modelo=brier_score_loss(y, prob),
                              brier_frecuencia=brier_score_loss(y, [modelo["frecuencia"]]*len(y)),
                              bandas=bandas)


def csv_salida(ruta, filas):
    with ruta.open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(filas[0]))
        escritor.writeheader()
        escritor.writerows(filas)


def generar(destino, semilla=SEMILLA):
    filas = list(simular(semilla))
    modelo = entrenar(filas)
    predicciones, metricas = evaluar(filas, modelo)
    resultados = [dict(**r, **etiquetas(p, r), grupo_plazo=g) for p, r, g in filas]
    resumen = dict(sintetico=True, semilla=semilla, obras=len({p["obra_id"] for p, _, _ in filas}),
                   promesas=len(filas), cumplidas={k: sum(r[k] for r in resultados) for k in DIMENSIONES},
                   grupos={k: sum(g == k for _, _, g in filas) for k in
                           ("entrenamiento", "calibracion", "prueba", "excluida")}, **metricas)
    destino.mkdir(parents=True, exist_ok=False)
    csv_salida(destino / "promesas.csv", [p for p, _, _ in filas])
    csv_salida(destino / "resultados.csv", resultados)
    csv_salida(destino / "indices_prueba.csv", predicciones)
    for nombre, contenido in [("modelo_plazo", modelo), ("resumen", resumen)]:
        (destino / f"{nombre}.json").write_text(json.dumps(contenido, indent=2) + "\n", encoding="utf-8")
    return resumen


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destino", type=Path, help="Directorio nuevo para datos sintéticos")
    parser.add_argument("--semilla", type=int, default=SEMILLA)
    args = parser.parse_args()
    print("SIMULACIÓN SINTÉTICA", json.dumps(generar(args.destino, args.semilla), indent=2))
