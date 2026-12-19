"""Ejecuta una suite completa y rechaza una instalación parcial en CI."""
import argparse
import os
from pathlib import Path
import sys
import unittest


def ejecutar(carpeta):
    raiz = Path(__file__).resolve().parents[1] / carpeta
    os.chdir(raiz)
    sys.path.insert(0, str(raiz))
    suite = unittest.defaultTestLoader.discover(".")
    resultado = unittest.TextTestRunner(verbosity=2).run(suite)
    resumen = (
        f"{carpeta} · {resultado.testsRun} pruebas · {len(resultado.failures)} fallos · "
        f"{len(resultado.errors)} errores · {len(resultado.skipped)} omisiones"
    )
    print(resumen)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as salida:
            print(resumen, file=salida)
    return bool(resultado.testsRun and resultado.wasSuccessful() and not resultado.skipped)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carpeta", choices=("mvp", "confiabilidad"))
    sys.exit(0 if ejecutar(parser.parse_args().carpeta) else 1)
