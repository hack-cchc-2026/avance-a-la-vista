import json
import unittest
from unittest.mock import patch

import gateway
import test_mvp


from test_harness import fin, llamadas, peticion


class Autonomia(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)

    def ciclo(self, proveedor="deepseek", **kw):
        kw.setdefault("consentimiento",proveedor!="reglas")
        return self.app.req("controller", modo="investigar", proveedor=proveedor, **kw)

    def test_dos_rondas(self):
        self.app.accion("responder_gemelo", gemelo="bodega", clave="material", partida="P165",
                        respuesta="no", referencia="Folio-confidencial")
        antes = self.app.req("estado")
        consulta = llamadas(peticion("a","consultar_evidencia",clave="ritmo"))
        with patch.object(gateway,"turno",side_effect=[consulta,fin("Revisar bloqueo [E1].")]) as llamar:
            r = self.ciclo()
        self.assertEqual(r["origen"], "deepseek")
        self.assertEqual(r["conclusion"],"Revisar bloqueo [E1].")
        self.assertEqual(r["analisis"]["evidencias"]["E1"]["clave"],"ritmo")
        self.assertIn("h/m²", r["simulacion"])
        self.assertTrue(any("Bodega" in c["roles"] for c in r["contrastes"]))
        estados = {f["rol"]:f["estado"] for f in r["consultas"]}
        self.assertEqual(len(estados),4)
        self.assertEqual(estados["bodega"], "Bloqueado")
        self.assertEqual(antes, self.app.req("estado"))
        self.assertEqual(llamar.call_count, 2)
        self.assertNotIn("Folio-confidencial", str(llamar.call_args_list))
        evidencia = json.loads(llamar.call_args.args[1][-1]["content"])["datos"]
        self.assertNotIn("historial", str(evidencia))
        self.assertNotIn("referencia", str(evidencia))

    def test_rechazo_de_planes(self):
        for error in [llamadas(peticion("a","aprobar")),
                      llamadas(peticion("a","consultar_evidencia",clave="ejecutar")),
                      gateway.NoDisponible(),fin("¿Qué obra?")]:
            with patch.object(gateway,"turno",side_effect=[error]) as llamar:
                self.ciclo(code=422,consentimiento=False)
                llamar.assert_not_called()
                self.ciclo(code=422)
                self.assertEqual(llamar.call_count, 1)

    def test_concurrencia(self):
        def cambiar(*args,**kwargs):
            self.app.accion("dotacion", personas=12)
            return llamadas(peticion("a","consultar_evidencia",clave="ruta"))
        with patch.object(gateway,"turno",side_effect=cambiar) as llamar:
            self.ciclo(version=0, code=409)
            llamar.assert_not_called()
            self.ciclo(code=409)
            self.assertEqual(llamar.call_count, 1)

    def test_cambio_de_ruta(self):
        self.app.aplicar("04_ruta.xlsx")
        with patch.object(gateway, "turno") as llamar:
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
