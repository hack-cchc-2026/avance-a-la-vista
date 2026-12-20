import csv
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from datos import simular
from plazo_costo import evaluar, leer_reales, resultado, variables


class PlazoCosto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.filas = list(simular())

    def test_metricas_temporales(self):
        for d in ("plazo", "costo"):
            r = evaluar(self.filas, d, sintetico=True)
            self.assertTrue(r["experimental"])
            self.assertEqual(r["abstencion"], "Solo simulación")
            self.assertIsNone(r["comparacion_humana"])
            self.assertLess(r["brier_modelo"], r["brier_frecuencia"])
            self.assertEqual(sum(b["casos"] for b in r["bandas"]), 360)
            if d == "plazo":
                self.assertAlmostEqual(r["brier_modelo"], .1465, places=4)
            else:
                self.assertEqual(r["excluidas"]["cierre_posterior_al_corte"], 25)
                self.assertAlmostEqual(r["brecha_maxima"],0.21091,places=5)
                self.assertLess(r["error_calibracion"],r["brecha_maxima"])

    def test_emision_y_limites(self):
        p, r, _ = self.filas[0]
        for d in ("plazo", "costo"):
            self.assertEqual(variables(p, d), variables(dict(p, **r), d))
            self.assertIsNone(variables(dict(p, cantidad_m2=0), d))
            self.assertIsNone(resultado(p, r, d, False))
        justo = dict(r, costo_final_clp=p["presupuesto_clp"])
        self.assertEqual(resultado(p, justo, "costo", True)[0], 1)
        justo["costo_final_clp"] += 1
        self.assertEqual(resultado(p, justo, "costo", True)[0], 0)

    def test_no_aceptada_con_respaldo(self):
        p = dict(emision="2030-01-01",meta="2030-01-15")
        r = dict(sin_aceptacion="1",evidencia_plazo="Acta 42",verificado_plazo=p["meta"])
        self.assertEqual(resultado(p,r,"plazo",False)[0],0)
        for cambio in (dict(verificado_plazo=p["emision"]),dict(aceptacion=p["meta"]),
                       dict(evidencia_plazo=""),dict(sin_aceptacion="")):
            self.assertIsNone(resultado(p,dict(r,**cambio),"plazo",False))

    def test_origen_y_obra_normalizados(self):
        p, r, g = self.filas[0]
        for codigo in ("syn-001", "demo-01", " SYN-001", "   "):
            with self.assertRaises(ValueError):
                evaluar([(dict(p, obra_id=codigo), r, g)], "plazo", sintetico=False)
        p2, r2, _ = self.filas[-1]
        with self.assertRaises(ValueError):
            evaluar([(dict(p, obra_id="Obra1"), r, g),
                     (dict(p2, obra_id="obra1"), r2, "prueba")], "costo", sintetico=False)

    def test_marca_sintetica_con_identificador_operativo(self):
        p, r, grupo = self.filas[0]
        p = dict(p, obra_id="Edificio", origen="real")
        for cambio in (dict(sintetico=True), dict(sintetico='1'), dict(solo_simulacion="True"),
                       dict(origen="sintetico"), dict(sintetico="sin confirmar")):
            for promesa, cierre in ((dict(p, **cambio), r), (p, dict(r, **cambio))):
                with self.assertRaisesRegex(ValueError, "Procedencia"):
                    evaluar([(promesa, cierre, grupo)], "plazo", sintetico=False)
        with TemporaryDirectory() as tmp:
            datos = Path(tmp)
            (datos / "resultados.csv").write_text("origen,sintetico,promesa_id\nreal,true,1\n")
            with self.assertRaisesRegex(ValueError, "Procedencia"):
                leer_reales(datos)

    def test_aislamiento(self):
        p, r, g = self.filas[0]
        with self.assertRaises(ValueError):
            evaluar(self.filas, "costo", sintetico=False)
        with self.assertRaises(ValueError):
            evaluar(self.filas + [(p, r, g)], "costo", sintetico=True)
        with self.assertRaises(ValueError):
            evaluar([(p, r, g), (*self.filas[1][:2], "prueba")], "plazo", sintetico=True)
        ultima = self.filas[-1]
        with self.assertRaises(ValueError):
            evaluar([(p, r, "prueba"), (*ultima[:2], "entrenamiento")], "plazo", sintetico=True)
        self.assertIsNotNone(evaluar([], "costo", sintetico=False)["abstencion"])

    def test_csv_muestras_ficticias_formato_operativo(self):
        # Solo un fixture local para comprobar lectura, cobertura y comparación apareada.
        ps, rs = [], []
        for i, (p, r, g) in enumerate(self.filas):
            if g == "excluida":
                continue
            ps.append(dict(p, origen="real", obra_id=p["obra_id"].replace("SYN-", "TEST-"),
                           grupo=g, humano_plazo=0.5,
                           fecha_humano_plazo=p["emision"] + timedelta(days=i % 2)))
            if i != len(self.filas)-1:
                rs.append(dict(r, origen="real", verificado_plazo=r["aceptacion"], evidencia_plazo="acta"))
        with TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            for nombre, filas in (("promesas", ps), ("resultados", rs)):
                with (carpeta / (nombre+".csv")).open("w", newline="") as archivo:
                    salida = csv.DictWriter(archivo, fieldnames=list(filas[0]))
                    salida.writeheader()
                    salida.writerows(filas)
            filas = leer_reales(carpeta)
            r = evaluar(filas, "plazo", sintetico=False)
            self.assertEqual(r["prueba_total"], 360)
            self.assertEqual(r["casos"], 359)
            self.assertEqual(r["comparacion_humana"]["casos"], 180)
            self.assertEqual(r["comparacion_humana"]["brier_humano"], 0.25)
            self.assertEqual(r["cobertura_pareada_total"],0.5)
            for k in ("bandas_modelo","bandas_frecuencia","bandas_humano"):
                self.assertEqual(sum(b["casos"] for b in r["comparacion_humana"][k]),180)
            self.assertEqual(evaluar(filas, "costo", sintetico=False)["grupos"]["prueba"], 0)
            with (carpeta / "resultados.csv").open("a") as archivo:
                archivo.write("promesa_sin_origen\n")
            with self.assertRaises(ValueError):
                leer_reales(carpeta)
