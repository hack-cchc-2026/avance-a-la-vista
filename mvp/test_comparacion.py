import json
import unittest
from unittest.mock import patch

import comparacion
import gateway
import test_mvp

PREGUNTA = ("Si aumento la dotación de 8 a 12 trabajadores, pero tengo restricciones de abastecimiento "
            "y un sobrecosto de materiales del 15 %, ¿qué alternativa maximiza mi utilidad "
            "sin comprometer la fecha contractual?")
ORDEN = dict(orden=list(reversed(comparacion.FUENTES)))
CORRECTO = dict(netos={"8":0, "12":800000}, mejor_en_plazo=12, fuentes=list(comparacion.FUENTES))


class Comparacion(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)

    def chat(self, pregunta=PREGUNTA, **kw):
        return self.app.req("controller", modo="chat", pregunta=pregunta, **kw)

    def test_plan_y_sensibilidad(self):
        antes = self.app.req("estado")
        with patch.object(gateway, "solicitar", side_effect=[ORDEN, CORRECTO]) as consulta:
            r = self.chat()
            contexto = json.loads(consulta.call_args.args[2])
        self.assertNotIn("neto", contexto["filas"][0])
        self.assertFalse(r["respaldo_local"])
        self.assertEqual(r["comparativa"]["extra"], 31147465)
        self.assertEqual([f["personas"] for f in r["comparativa"]["filas"]], [8, 12])
        self.assertEqual(r["operacion"]["motor"],800000)
        self.assertEqual(r["fuentes"], ORDEN["orden"])
        for esperado in ("$31.147.465","$12.778.961","$13.578.961","2030-08-31","4.686","Sin memoria"):
            self.assertIn(esperado, r["texto"])
        self.assertEqual(antes, self.app.req("estado"))

    def test_correccion_o_respaldo(self):
        for error in (dict(netos={"12":800000}), dict(mejor_en_plazo=8),
                      dict(fuentes=["C01"]), dict(netos={"8":False,"12":800000}),
                      dict(netos={"8":0,"12":999999}), dict(texto="Apruebo")):
            malo = dict(CORRECTO, **error)
            with patch.object(gateway, "solicitar", side_effect=[ORDEN,malo,CORRECTO]) as llamada:
                self.assertFalse(self.chat()["respaldo_local"])
                self.assertEqual(llamada.call_count,3)
            with patch.object(gateway, "solicitar", side_effect=[ORDEN,malo,malo]):
                r = self.chat()
                self.assertTrue(r["respaldo_local"])
                self.assertIsNone(r["salida_modelo"])
                self.assertIn("$800.000",r["texto"])

    def test_ruta_bloqueada_y_falta_de_precio(self):
        self.app.aplicar("04_ruta.xlsx", "02_costo.xlsx")
        with patch.object(gateway, "solicitar", side_effect=gateway.NoDisponible):
            r = self.chat("Compara 6, 8 y 12 personas con alza de materiales de 15 %")
        self.assertTrue(r["respaldo_local"])
        for esperado in ("P040","−$1.000.000","$920.000","Ninguna opción","No se aplicó el alza"):
            self.assertIn(esperado,r["texto"])

    def test_sin_oferta_y_porcentaje_ambiguo(self):
        with patch.object(gateway,"solicitar") as llamada:
            r = self.app.req("controller",pregunta="Compara 10 personas con alza del 12 % en mano de obra")
            llamada.assert_not_called()
        self.assertIn("Con 10 personas",r["bloques"][0]["texto"])
        self.assertIn("No se aplicó el porcentaje",r["bloques"][0]["texto"])

    def test_fuentes_cruzadas(self):
        q = "Revisa costo, entrega, ruta crítica y suministro de P165"
        with patch.object(gateway, "solicitar", side_effect=gateway.NoDisponible):
            r = self.chat(q)
        self.assertTrue(r["respaldo_local"])
        self.assertEqual(r["fuentes"],["C01","P02","B03"])
        self.assertIn("Bodega",r["texto"])
        self.assertIn("$43.926.426",r["texto"])
        local = self.app.req("controller",pregunta=q)
        self.assertEqual({b["tema"] for b in local["bloques"]},{"cierre","ruta","gemelos"})

    def test_dotacion_sin_unidad(self):
        q = "Compara dotación de 8 a 10 con sobrecosto de materiales del 15 %"
        tabla = self.app.req("controller", pregunta=q)["bloques"][0]["comparativa"]
        self.assertEqual([f["personas"] for f in tabla["filas"]], [8])
        self.assertIn("Con 10 personas", " ".join(tabla["encabezado"]))
        self.assertFalse(comparacion.detectar("¿Qué alternativas de suministro tiene Bodega?"))

    def test_seguimiento_local(self):
        q = "y si aumento solo a 10"
        with patch.object(gateway, "solicitar") as llamada:
            r = self.app.req("controller", pregunta=q, previas=[PREGUNTA])
            llamada.assert_not_called()
        b = r["bloques"][0]
        for v in ("2030-09-02", "2 días después", "$900.000", "$31.147.465", "Falta cotizar"):
            self.assertIn(v, b["texto"])
        self.assertIsNone(b["comparativa"]["parciales"][0]["cotizacion"])
        self.assertEqual(comparacion.continuar(q, []), q)
        self.assertEqual(comparacion.continuar(q, [PREGUNTA, "Revisa la bodega"]), q)

    def test_seguimiento_flash(self):
        q = "¿Y si aumento solo a 10?"
        valido = dict(netos={"8": 0}, mejor_en_plazo=None, fuentes=list(comparacion.FUENTES),
                      ahorro_extension_sin_cotizar=900000)
        with patch.object(gateway, "solicitar", side_effect=[ORDEN, valido]):
            r = self.chat(q, previas=[PREGUNTA])
            self.assertFalse(r["respaldo_local"])
            self.assertIn("2030-09-02", r["texto"])
            self.assertIsNone(r["operacion"])
        self.app.aplicar("04_ruta.xlsx")
        with patch.object(gateway, "solicitar", side_effect=[ORDEN, valido, valido]):
            r = self.chat(q, previas=[PREGUNTA])
            self.assertTrue(r["respaldo_local"])
            self.assertIn("2030-09-16", r["texto"])
            self.assertIn("ahorro en extensión es $0", r["texto"])

    def test_cambio_version(self):
        def cambio(*args, **kwargs):
            self.app.accion("dotacion",personas=12)
            raise gateway.NoDisponible
        with patch.object(gateway,"solicitar",side_effect=cambio):
            self.chat(code=409)
