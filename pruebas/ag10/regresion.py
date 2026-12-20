"""Umbrales locales de AG10. Solo se publican categorías conocidas y métricas agregadas."""

import argparse
import os
from statistics import mean
from unittest.mock import patch

import evaluar
import repetir_correcciones
from medir_fusion import calidad

# main 0975d11. Recall@5 (%), MRR@10 y nDCG@10, sin modelos opcionales.
REFERENCIA = {
    "códigos": (100, 1, 1),
    "informal": (70, 0.6429, 0.7262),
    "semanas": (100, 1, 1),
    "rectificaciones": (100, 0.5, 0.6309),
    "abastecimiento": (100, 0.75, 0.8467),
    "productividad": (100, 1, 1),
    "costos": (100, 1, 1),
    "decisiones": (100, 0.7333, 0.8),
    "seguimientos": (100, 0.5, 0.6309),
    "ausencia": None,
}
TOLERANCIA = 0.02


def comparar(casos, resultados):
    lineas = [
        "## AG10 · Recuperación local",
        "",
        (
            "Se exige cobertura y respaldo completos a 10, ausencias correctas, cero fugas y cero fuentes obsoletas. "
            "R@5 debe mantener la referencia. Se admite una caída de hasta 0,02 en MRR y nDCG."
        ),
        "",
        "| Categoría | R@5 % (mín.) | R@10 % | Respaldo % | MRR@10 (Δ) | nDCG@10 (Δ) | Vacías % | Fugas | Obsoletas | Control |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    esperados = {c["id"]: c for c in casos}
    ids = {r["id"] for r in resultados}
    if (
        len(casos) != 100
        or len(resultados) != 100
        or len(ids) != 100
        or ids != esperados.keys()
        or any(esperados[r["id"]]["categoria"] != r["categoria"] for r in resultados)
        or any(sum(r["categoria"] == k for r in resultados) != 10 for k in REFERENCIA)
    ):
        return "## AG10 · Cobertura de casos incorrecta. Se requieren 100 casos de 10 categorías.", False
    tasas = evaluar.resumen(resultados)
    pasa = True
    for categoria, base in REFERENCIA.items():
        t = tasas[categoria]
        cumple = not t["fuga"] and not t["obsoletas"]
        if base is None:
            cumple &= t["vacia"] == 100
            celdas = f"— | — | — | — | — | {t['vacia']:.2f}"
        else:
            r5, mrr, ndcg = base
            medidas = [
                calidad(esperados[r["id"]]["obligatorias"], r["fuentes"])
                for r in resultados
                if r["categoria"] == categoria
            ]
            rr, dcg = (round(mean(v), 4) for v in zip(*medidas))
            cumple &= (
                t["R5"] >= r5
                and t["R10"] == t["respaldo"] == 100
                and rr >= mrr - TOLERANCIA
                and dcg >= ndcg - TOLERANCIA
            )
            celdas = (
                f"{t['R5']:.2f} ({r5}) | {t['R10']:.2f} | {t['respaldo']:.2f} | "
                f"{rr:.4f} ({rr - mrr:+.4f}) | {dcg:.4f} ({dcg - ndcg:+.4f}) | —"
            )
        pasa &= cumple
        lineas.append(
            f"| {categoria} | {celdas} | {t['fuga']:d} | {t['obsoletas']:d} | "
            f"{'OK' if cumple else 'REGRESIÓN'} |"
        )
    return "\n".join(lineas), pasa


def main(local=False):
    patrones = repetir_correcciones.locales() if local else repetir_correcciones.catalogo()
    with patch.dict(os.environ, {"ODINIA_E5": "", "ODINIA_RERANKER": ""}):
        casos, resultados, _ = evaluar.ejecutar()
        informe, pasa = comparar(casos, resultados)
        if pasa:
            revision, pasa = repetir_correcciones.ejecutar(patrones)
            informe += "\n\n" + revision
    print(informe)
    if not local and (salida := os.getenv("GITHUB_STEP_SUMMARY")):
        with open(salida, "a", encoding="utf-8") as archivo:
            print(informe, file=archivo)
    return 0 if pasa else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--correcciones", action="store_true",
                        help="Para AG19, seleccionar solo patrones validados en OBRA_DB. Sin publicar el informe.")
    raise SystemExit(main(parser.parse_args().correcciones))
