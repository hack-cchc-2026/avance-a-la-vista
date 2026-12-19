import csv
import json
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from datos import DIMENSIONES, etiquetas, simular
from experimento import entrenar, generar, indice


class Pruebas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.filas = list(simular())

    def test_limites(self):
        p, r, _ = self.filas[0]
        justo = dict(r, disponible=p["necesidad"], aceptacion=p["meta"],
                     rendimiento_real=p["rendimiento_meta"], costo_final_clp=p["presupuesto_clp"])
        self.assertEqual(etiquetas(p, justo), dict.fromkeys(DIMENSIONES, 1))
        tarde = dict(justo, disponible=p["necesidad"] + timedelta(days=1),
                     aceptacion=p["meta"] + timedelta(days=1),
                     rendimiento_real=p["rendimiento_meta"] - 0.0001,
                     costo_final_clp=p["presupuesto_clp"] + 1)
        self.assertEqual(etiquetas(p, tarde), dict.fromkeys(DIMENSIONES, 0))

    def test_consistencia(self):
        self.assertEqual(len({p["promesa_id"] for p, _, _ in self.filas}), 1800)
        for p, r, _ in self.filas:
            self.assertEqual(p["promesa_id"], r["promesa_id"])
            self.assertLessEqual(p["emision"], r["disponible"])
            self.assertLess(max(p["necesidad"], r["disponible"]), r["aceptacion"])
            self.assertEqual(round(p["cantidad_m2"]/r["hh_productivas"], 4), r["rendimiento_real"])
            self.assertGreater(r["costo_final_clp"], 0)
            self.assertFalse(set(r).intersection(p) - {"promesa_id"})

    def test_cortes(self):
        grupos = [[p for p, _, g in self.filas if g == nombre]
                  for nombre in ("entrenamiento", "calibracion", "prueba")]
        vistas = set()
        for grupo in grupos:
            obras = {p["obra_id"] for p in grupo}
            self.assertTrue(vistas.isdisjoint(obras))
            vistas.update(obras)
        for a, b in zip(grupos, grupos[1:]):
            self.assertLess(max(p["meta"] for p in a), min(p["emision"] for p in b))

    def test_sin_fuga_prueba(self):
        otras = [(p, dict(r, aceptacion=p["emision"]) if g == "prueba" else r, g)
                 for p, r, g in self.filas]
        self.assertEqual(entrenar(self.filas), entrenar(otras))

    def test_exportacion(self):
        with TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "datos"
            resumen = generar(ruta)
            modelo = json.loads((ruta / "modelo_plazo.json").read_text())
            with (ruta / "promesas.csv").open() as archivo:
                datos = {p["promesa_id"]: p for p in csv.DictReader(archivo)}
            self.assertEqual(len(datos), resumen["promesas"])
            with (ruta / "indices_prueba.csv").open() as archivo:
                tabla = list(csv.DictReader(archivo))
            self.assertEqual(len(tabla), 360)
            for fila in tabla:
                valor = indice(datos[fila["promesa_id"]], modelo)
                self.assertTrue(0 <= valor <= 100)
                self.assertAlmostEqual(valor, float(fila["indice_plazo"]), places=4)
            with self.assertRaises(ValueError):
                indice({"obra_id": "DEMO-01"}, modelo)

    def test_repetible(self):
        self.assertEqual(list(simular()), self.filas)
