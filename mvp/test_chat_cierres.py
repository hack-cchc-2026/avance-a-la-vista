"""DEMO-01. Cierres con la misma fecha, memoria real sin enviar consultas a un proveedor."""
import importlib.util
import unittest
from unittest.mock import patch

import harness
import supervisor_grail
import test_consulta_grail


@unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
class VigenciaChat(unittest.TestCase):
    def setUp(self):
        self.caso = test_consulta_grail.Lectura()
        self.caso.setUp()
        self.addCleanup(self.caso.doCleanups)
        self.app = self.caso.app
        self.enterContext(patch.object(supervisor_grail, "habilitado", True))

    def test_cuatro_cierres_en_un_mismo_corte(self):
        for n in (12, 8, 12):
            self.app.accion("dotacion", personas=n)
        self.caso.proyectar()
        datos = self.caso.buscar()
        filas = datos["evidencias"]
        self.assertEqual([f["version"] for f in filas], [4, 3, 2, 1])
        self.assertTrue(all('"corte": "2026-04-15"' in f["contenido"] for f in filas))
        self.assertEqual([f.get("vigencia") for f in filas], ["revision_actual"] + ["historica"] * 3)
        fuente = {"1": dict(codigo="GRAIL", datos=datos)}
        with self.assertRaises(ValueError):
            harness.verificar("Entrega proyectada 2026-09-04 [E1].", fuente)
        with self.assertRaises(ValueError):
            harness.verificar("En un cierre anterior, con 8 personas, la entrega era el 2026-08-31 [E1].", fuente)
        hechos = {}
        texto = "En el cierre anterior, con 8 personas, la entrega era el 2026-09-04 [E1]."
        harness.verificar(texto, fuente, hechos)
        self.assertTrue(all(h["historico"] for h in hechos["1"]))
        hechos = {}
        texto = "Con 12 personas, la entrega proyectada es el 2026-08-31 [E1]."
        harness.verificar(texto, fuente, hechos)
        self.assertFalse(any(h.get("historico") for h in hechos["1"]))
