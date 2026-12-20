"""La tarifa de extensión es independiente del atraso y no acredita multas."""
import unittest
from unittest.mock import patch

import chat_nativo
import harness
import test_mvp
from test_ag16 import plan
from test_harness import conforme, fin, llamadas, peticion


class Tarifa(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)

    def catalogo(self, personas):
        self.app.accion("dotacion", personas=personas)
        return chat_nativo.capacidades(None, self.app.req("estado"), {}, {})

    def test_chat_con_y_sin_atraso(self):
        for personas, atraso in ((6, 8), (12, 0)):
            catalogo = self.catalogo(personas)
            meta = dict(objetivo="Costo por cada día de atraso", herramientas=["cierre"],
                        indicador="costo_dia_atraso_clp")
            texto = "Cada día adicional de atraso cuesta $450.000 por extensión de obra, sin multas [E1]."
            self.assertEqual(catalogo["cierre"].ejecutar()["atraso"], atraso)
            with patch("gateway.turno", side_effect=[
                    plan(meta), conforme(), llamadas(peticion("c", "cierre")), fin(texto)]):
                r = list(harness.investigar("¿Cuánto dinero perdemos por cada día de atraso?",
                                             [], catalogo, lambda: None))[-1]
            self.assertEqual(r["texto"], texto)
            self.assertEqual(r["suficiencia"][0]["estado"], "confirmada")
            self.assertEqual(r["pasos"][0]["hechos"][0]["ruta"], "/costo_dia_atraso_clp")

    def test_no_confundir_extension_total_multas_y_tarifa(self):
        catalogo = self.catalogo(12)
        for nombre, codigo, args in (("cierre", "C01", {}), ("simular_dotacion", "S05", {"personas": 12})):
            fuente = {"1": dict(codigo=codigo, datos=catalogo[nombre].ejecutar(**args))}
            for frase in ("El refuerzo diario es de $450.000", "La multa diaria es $450.000", "La tarifa diaria es de $0",
                          "Son $0 por día de atraso", "La extensión total es de $450.000",
                          "La tarifa de $450.000 por día incluye multas"):
                with self.subTest(nombre=nombre, frase=frase), self.assertRaises(ValueError):
                    harness.verificar(frase + " [E1].", fuente)
            for frase in ("El costo de extensión es $450.000 por día de atraso, sin incluir multas",
                          "La tarifa diaria de extensión es 450000 CLP y no incluye multas",
                          "La extensión acumulada es $0 y el costo diario es $450.000"):
                with self.subTest(nombre=nombre, frase=frase):
                    hechos = {}
                    harness.verificar(frase + " [E1].", fuente, hechos)
                    self.assertEqual(hechos["1"][-1]["ruta"], "/costo_dia_atraso_clp")
