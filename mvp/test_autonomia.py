import json
import unittest
from unittest.mock import patch

import gateway
import test_mvp


ORDEN = ["terreno", "direccion", "administracion", "bodega"]
PLAN = dict(orden=ORDEN, prueba="ritmo")
DATOS = dict.fromkeys(ORDEN, 1)


class Autonomia(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)

    def ciclo(self, proveedor="deepseek", **kw):
        return self.app.req("controller", modo="investigar", proveedor=proveedor, **kw)

    def test_dos_rondas(self):
        self.app.accion("responder_gemelo", gemelo="bodega", clave="material", partida="P165",
                        respuesta="no", referencia="Folio-confidencial")
        antes = self.app.req("estado")
        with patch.object(gateway, "solicitar", side_effect=[PLAN, dict(DATOS, prioridad=1)]) as llamar:
            r = self.ciclo()
        self.assertEqual(r["origen"], "deepseek")
        self.assertEqual([f["rol"] for f in r["consultas"]], ORDEN)
        self.assertIn("h/m²", r["simulacion"])
        self.assertIn("Bodega", r["contrastes"][0]["roles"])
        self.assertEqual(r["consultas"][-1]["estado"], "Bloqueado")
        self.assertEqual(antes, self.app.req("estado"))
        self.assertEqual(llamar.call_count, 2)
        self.assertNotIn("Folio-confidencial", str(llamar.call_args_list))
        self.assertNotIn("historial", json.loads(llamar.call_args.args[2]))
        self.assertNotIn("referencia", llamar.call_args.args[2])

    def test_rechazo_de_planes(self):
        for plan in [dict(PLAN, orden=["terreno"]*4), dict(PLAN, aprobar=True),
                     dict(PLAN, prueba="ejecutar"), gateway.NoDisponible()]:
            with patch.object(gateway, "solicitar", side_effect=[plan]) as llamar:
                r = self.ciclo()
                self.assertEqual(llamar.call_count, 1)
                self.assertEqual(r["origen"], "reglas")
                self.assertTrue(r["aviso"])
        for dato in [False, -1, 99, "autorizar"]:
            with patch.object(gateway, "solicitar", side_effect=[PLAN, dict(DATOS, prioridad=dato)]):
                self.assertEqual(self.ciclo()["origen"], "reglas")

    def test_concurrencia(self):
        def cambiar(*args):
            self.app.accion("dotacion", personas=12)
            return PLAN
        with patch.object(gateway, "solicitar", side_effect=cambiar) as llamar:
            self.ciclo(version=0, code=409)
            llamar.assert_not_called()
            self.ciclo(code=409)
            self.assertEqual(llamar.call_count, 1)

    def test_cambio_de_ruta(self):
        self.app.aplicar("04_ruta.xlsx")
        with patch.object(gateway, "solicitar") as llamar:
            r = self.ciclo("reglas")
            llamar.assert_not_called()
        self.assertEqual(r["partida"], "P040")
        self.assertEqual(r["prueba"], "ruta")
        self.assertIn("P040", r["simulacion"])
        self.assertNotIn("800.000", str(r))

    def test_cambio_reporte_grail(self):
        import autonomia
        ficha = dict(nombre="Bodega", estado="Confirmado",
                     historial=[dict(version=3, estado="Confirmado"), dict(version=2, estado="Bloqueado")])
        cruces = autonomia.contrastar(self.app.req("estado"), {"bodega": ficha})
        self.assertIn("Bloqueado en v2 a Confirmado en v3", cruces[0]["hecho"])
