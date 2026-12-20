"""La cotización de P165 no acredita la disponibilidad de la cuadrilla."""
import unittest

import bloqueos
import chat_nativo
import harness
import suficiencia
import test_mvp


class Disponibilidad(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.app.accion("dotacion", personas=12)
        self.panel = self.app.req("estado")
        self.oferta = chat_nativo.escenario(self.panel, 12)

    def test_cotizacion_aislada(self):
        evidencia = {"1": dict(codigo="S05", datos=self.oferta)}
        for texto in ("La cuadrilla de 12 está disponible", "Las 12 personas están confirmadas",
                      "Hay cotización, pero hay disponibilidad real", "Dotación confirmada de 12 personas",
                      "Las 12 personas están disponibles sin restricciones"):
            with self.subTest(texto=texto), self.assertRaisesRegex(ValueError, "Terreno"):
                harness.verificar(texto + " [E1].", evidencia)
        for texto in ("Hay cotización, pero no prueba de disponibilidad",
                      "No hay disponibilidad confirmada", "No se confirma la disponibilidad",
                      "Disponibilidad real: no se ha confirmado"):
            harness.verificar(texto + " [E1].", evidencia)
        sin = chat_nativo.escenario(self.panel, 10)
        self.assertNotIn("cotizacion_disponible", sin)
        self.assertFalse(sin["tiene_cotizacion"])
        self.assertEqual(bloqueos.clasificar("simular_dotacion", sin), "sin_cotizacion")

    def test_recuperacion_distingue_oferta_y_ausencia(self):
        for n in (10, 12):
            paso = dict(solicitud=dict(herramienta="simular_dotacion", referencia="E1",
                                       argumentos=dict(personas=n)),
                        datos=dict(S05=chat_nativo.escenario(self.panel, n)))
            [(ref, texto)] = suficiencia.simulaciones([paso], [n])
            self.assertEqual(ref, "E1")
            self.assertEqual("sin cotización" in texto, n == 10)

    def test_confirmacion_exige_respaldo_de_la_misma_dotacion(self):
        panel = self.app.accion("responder_gemelo", gemelo="terreno", clave="personal",
                                respuesta="si", partida="P165", referencia="Test")
        reporte = panel["estado"]["reportes"]["terreno"]
        c = panel["calculo"]
        v = panel["version"]
        ronda = panel["estado"]["ronda"]
        evento = dict(version=v, gemelo=reporte, observacion="G1",
                      categoria=f"{c['obra']}/ensayo-{ronda}/{c['corte']}/v{v}",
                      **{k:c[k] for k in ("obra","corte","utilidad","entrega","criticas")})
        memoria = dict(version=v, ensayo=ronda, pendientes=0, antecedentes=[evento])
        def terreno():
            return chat_nativo.ficha_gemelo("R04", panel, memoria, "P165")
        self.assertFalse(terreno()["disponibilidad_respaldada"])
        reporte["declaracion"] = dict(tipo="Declarada sin documento")
        self.assertFalse(terreno()["disponibilidad_respaldada"])
        reporte["declaracion"] = dict(tipo="Acta o folio declarado")
        self.assertTrue(terreno()["disponibilidad_respaldada"])
        evidencia = {"1": dict(codigo="R04", datos=terreno())}
        harness.verificar("Las 12 personas están confirmadas [E1].", evidencia)
        with self.assertRaisesRegex(ValueError, "Terreno"):
            harness.verificar("La cuadrilla de 8 está disponible [E1].", evidencia)
        memoria.update(pendientes=1, antecedentes=[])
        self.assertFalse(terreno()["disponibilidad_respaldada"])
