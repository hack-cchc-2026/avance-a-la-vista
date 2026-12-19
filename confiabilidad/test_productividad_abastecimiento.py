import unittest
from datetime import timedelta

from datos import simular
from productividad_abastecimiento import cierre, entradas, estado_material, evaluar


class ConfiabilidadTerreno(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.filas = list(simular())
        cls.informe = evaluar(cls.filas)["por_tipo"]["terminaciones"]

    def test_reserva_y_error(self):
        for d, informe in self.informe.items():
            self.assertFalse(informe["operativo"])
            self.assertEqual(informe["muestras"]["prueba"], 360)
            self.assertLess(informe["brier_modelo"], informe["brier_frecuencia"])
            self.assertNotIn("abstencion", informe)
        prod = self.informe["productividad"]
        self.assertEqual(prod["descartes"]["resultado_posterior_al_corte"], 25)
        self.assertAlmostEqual(prod["error_absoluto_medio_meta_m2_hh"], 0.03808556)

    def test_misma_unidad_e_igualdad(self):
        p, r, _ = self.filas[0]
        p = dict(p, rendimiento_meta=r["rendimiento_real"], unidad="m²")
        self.assertEqual(cierre(p, dict(r, unidad="m2"), "productividad")[1:], (1, 0))
        for cambio in (dict(hh_productivas=0), dict(rendimiento_real=99), dict(unidad="m3")):
            with self.assertRaises(ValueError):
                cierre(p, dict(r, **cambio), "productividad")
        for x in (None, 0, float("nan")):
            with self.assertRaises((TypeError, ValueError)):
                entradas(dict(p, rendimiento_previo=x), "productividad")

    def test_despacho_y_recepcion_no_bastan(self):
        p, _, _ = self.filas[0]
        r = {}
        for hito in ("sin_evidencia", "despacho", "recepcion_parcial"):
            if hito != "sin_evidencia":
                r[hito] = p["emision"]
            self.assertEqual(estado_material(r), hito)
            with self.assertRaises(ValueError):
                cierre(p, r, "abastecimiento")
        for dias, esperado in ((0, 1), (1, 0)):
            r.update(disponible=p["necesidad"] + timedelta(days=dias))
            self.assertEqual(estado_material(r), "disponible")
            self.assertEqual(cierre(p, r, "abastecimiento")[1], esperado)

    def test_hitos_invertidos(self):
        p, _, _ = self.filas[0]
        antes, despues = p["emision"], p["necesidad"]
        for r in (dict(despacho=despues, disponible=antes),
                  dict(despacho=despues, recepcion_parcial=antes),
                  dict(recepcion_parcial=despues, disponible=antes)):
            with self.assertRaisesRegex(ValueError, "fuera de orden"):
                cierre(p, r, "abastecimiento")

    def test_abstencion_por_tipo_y_mediciones(self):
        otras = []
        for i, (p, r, g) in enumerate(self.filas):
            if i == 0:
                p = dict(p, tipo_partida="otra")
            if g == "prueba":
                r = dict(r, hh_productivas=None, disponible=None, recepcion_parcial=p["necesidad"])
            otras.append((p, r, g))
        grupos = evaluar(otras)["por_tipo"]
        for tipo in ("terminaciones", "otra"):
            for informe in grupos[tipo].values():
                self.assertIn("abstencion", informe)
                self.assertNotIn("brier_modelo", informe)
        self.assertEqual(grupos["terminaciones"]["abastecimiento"]["descartes"]["recepcion_parcial"], 360)

    def test_sin_fuga_desde_prueba(self):
        otras = []
        for p, r, g in self.filas:
            if g == "prueba":
                dias = int(r["disponible"] <= p["necesidad"])
                r = dict(r, disponible=p["necesidad"] + timedelta(days=dias))
            otras.append((p, r, g))
        original = self.informe["abastecimiento"]
        nuevo = evaluar(otras)["por_tipo"]["terminaciones"]["abastecimiento"]
        self.assertNotEqual(original["cumplimiento"], nuevo["cumplimiento"])
        self.assertEqual(original["probabilidad_media"], nuevo["probabilidad_media"])

    def test_excluir_resultado_conocido_al_iniciar_calibracion(self):
        fecha = min(p["emision"] for p, _, g in self.filas if g == "calibracion")
        p, r, g = self.filas[0]
        otras = [(p, dict(r, disponible=fecha), g)] + self.filas[1:]
        informe = evaluar(otras)["por_tipo"]["terminaciones"]["abastecimiento"]
        self.assertEqual(informe["descartes"]["resultado_posterior_al_corte"], 1)

    def test_aislamiento(self):
        p, r, g = self.filas[0]
        for fila in ((dict(p, obra_id="REAL"), r, g), (p, dict(r, promesa_id="otra"), g),
                     (p, r, "prueba"), (dict(p, emision=self.filas[-1][0]["emision"]), r, g)):
            with self.assertRaises(ValueError):
                evaluar([fila] + self.filas[1:])
        with self.assertRaises(ValueError):
            evaluar(self.filas + [self.filas[0]])

    def test_cobertura_y_bandas(self):
        informe = self.informe["abastecimiento"]
        self.assertEqual(informe["cobertura_resultados"], 1)
        self.assertEqual(sum(b["casos"] for b in informe["calibracion"]), 360)
        self.assertTrue(0 <= informe["error_calibracion"] <= 1)

    def test_csv_privado(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from productividad_abastecimiento import evaluar_terreno

        with TemporaryDirectory() as carpeta:
            d = Path(carpeta)
            p = d / "promesas.csv"
            p.write_text("origen,obra_id,promesa_id,grupo,tipo_partida,emision,necesidad,pedido_confirmado\n"
                         "real,A,1,entrenamiento,EST,2030-01-01,2030-01-10,1\n"
                         "real,B,2,calibracion,EST,2030-02-01,2030-02-10,1\n" +
                         "".join(f"real,C,{i},prueba,EST,2030-03-01,2030-03-10,0\n" for i in range(3,7)))
            (d / "resultados.csv").write_text(
                "origen,promesa_id,despacho,recepcion_parcial,disponible,verificado_abastecimiento,evidencia_abastecimiento\n"
                "real,1,,,2030-01-08,2030-02-01,privado\n"
                "real,3,,,2030-03-10,2030-03-11,privado\n"
                "real,4,,2030-03-07,,,\n"
                "real,5,,,2030-03-10,2030-03-11,\n"
                "real,6,2030-02-20,,2030-03-10,2030-03-11,privado\n")
            informe = evaluar_terreno(d)
            self.assertNotIn("privado", str(informe))
            a = informe["por_tipo"]["EST"]["abastecimiento"]
            self.assertFalse(a["operativo"])
            self.assertIn("abstencion", a)
            self.assertEqual(a["cobertura_resultados"], .25)
            self.assertEqual(a["descartes"]["resultado_posterior_al_corte"], 1)
            self.assertEqual(a["descartes"]["sin_evidencia"], 1)
            p.write_text(p.read_text().replace("real,C", "real,A"))
            with self.assertRaises(ValueError):
                evaluar_terreno(d)
