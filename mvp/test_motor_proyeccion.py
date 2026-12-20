"""Proyecciones de prueba sin regla de cuadrilla, calendario ni inventario de la demo."""
import importlib.util
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch


class Proyeccion(unittest.TestCase):
    def setUp(self):
        # Otro proyecto puede calcular antes de que esté instalada la demo.
        bloqueo = patch.dict(sys.modules, {"base": None, "frente_demo": None, "reglas_demo": None})
        bloqueo.start()
        self.addCleanup(bloqueo.stop)
        spec = importlib.util.spec_from_file_location("motor_aislado", Path(__file__).with_name("motor.py"))
        self.motor = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.motor)

    def calcular(self, dias, *, venta=10_000, presupuesto=8_000):
        orden = ("E01", "E02", "Fin")
        pred = {"E01": [], "E02": [], "Fin": ["E01", "E02"]}
        succ = {"E01": ["Fin"], "E02": ["Fin"], "Fin": []}
        inicio = date(2027, 2, 1)
        plazos = {"E01": (inicio, dias), "E02": (inicio, 3), "Fin": (inicio, 1)}
        programa = self.motor.programar(orden, pred, succ, "Fin", plazos)
        return self.motor.proyectar(
            programa, partida="E01", hito="Fin", objetivo=date(2027, 2, 4),
            venta=venta, presupuesto=presupuesto, costo_base=8_200, costo_dia=100, refuerzo=300,
        )

    def test_cambia_la_ruta_y_el_costo_de_extension(self):
        previa = self.calcular(5)
        self.assertEqual((previa["fin"], previa["entrega"]), ("2027-02-05", "2027-02-06"))
        self.assertEqual((previa["atraso"], previa["extension"], previa["utilidad"]), (2, 200, 1300))
        self.assertEqual([p["id"] for p in previa["ruta"]], ["E01", "Fin"])
        reducida = self.calcular(2)
        self.assertEqual(reducida["entrega"], "2027-02-04")
        self.assertEqual([p["id"] for p in reducida["ruta"]], ["E02", "Fin"])
        self.assertEqual((reducida["extension"], reducida["costo"], reducida["utilidad"]), (0, 8500, 1500))
        self.assertEqual((reducida["margen"], reducida["conservada"]), (15, 75))

    def test_evitar_cocientes_sin_base(self):
        self.assertIsNone(self.calcular(5, venta=0)["margen"])
        self.assertIsNone(self.calcular(5, venta=8_000)["conservada"])


if __name__ == "__main__":
    unittest.main()
