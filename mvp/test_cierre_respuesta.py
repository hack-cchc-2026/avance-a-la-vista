"""E250-23. Una afirmación cierta puede responder otra pregunta."""
import unittest
from unittest.mock import patch

import cierre_respuesta
import harness
from test_harness import conforme, fin, llamadas, peticion
from test_inventario import ACUSE, BASE, SALIDA, calcular
from test_suficiencia import plan


class Cierre(unittest.TestCase):
    def revisar(self, pregunta, respuesta, *, acuse=False, anterior=""):
        datos = calcular(BASE + [SALIDA] + ([ACUSE] if acuse else []))
        fuentes = {"1": dict(codigo="INV", datos=datos)}
        hechos = {}
        refs = harness.verificar(respuesta, fuentes, hechos)
        historial = [dict(role="user", content=anterior)] if anterior else []
        return cierre_respuesta.pendiente(pregunta, historial, respuesta, fuentes, refs, hechos)

    def test_recepcion_por_fase(self):
        pregunta = "¿Ya se acreditó la recepción?"
        origen = "Se recibieron 180 t en la obra de origen [E1]."
        tema = "¿Qué salió en la guía GD-88?"
        self.assertIn("origen", self.revisar(pregunta, origen))
        for acuse in (False, True):
            self.assertTrue(self.revisar(pregunta, origen, acuse=acuse, anterior=tema))
        self.assertFalse(self.revisar(pregunta, "No se acreditó la recepción en Cordillera [E1].", anterior=tema))
        self.assertFalse(self.revisar(pregunta, "En Cordillera se recibieron 8 t [E1].", acuse=True, anterior=tema))
        self.assertTrue(self.revisar("¿Recepción de GD-99?", "En Cordillera se recibieron 8 t [E1].", acuse=True))

    def test_saldo_con_acuse_no_es_tonelaje_trasladado(self):
        pregunta = "¿Cuánto acero queda pendiente de conciliación con el acuse GD-88?"
        saldo = "Quedan 3 t pendientes de conciliación tras el acuse GD-88 [E1]."
        self.assertFalse(self.revisar(pregunta, saldo, acuse=True))
        self.assertTrue(self.revisar(pregunta, "Traslado conciliado de 8 t [E1].", acuse=True))
        self.assertTrue(self.revisar(pregunta, "Saldo pendiente de 11 t [E1]."))
        self.assertTrue(self.revisar(pregunta.replace("GD-88", "GD-99"), saldo, acuse=True))
        self.assertTrue(self.revisar("¿Se acreditó la recepción de GD-88?", "Saldo pendiente de 3 t [E1].", acuse=True))

    def test_salida_no_es_stock(self):
        pregunta = "¿Qué salió del patio?"
        self.assertTrue(self.revisar(pregunta, "Quedan disponibles en patio 20 t [E1]. ¿Tienes el vale?"))
        self.assertFalse(self.revisar(pregunta, "Salieron del patio 160 t [E1]."))
        self.assertFalse(self.revisar("¿Qué riesgo hay?", "Falta el acuse del destino [E1]."))

    def test_porcentaje_exige_su_propio_indicador_y_cita(self):
        pregunta = "¿Qué proporción de observaciones corresponde a L7 por superficie?"
        self.assertIn("porcentaje", harness._pedir_respaldo("", [], pregunta))
        fuentes = {"1": dict(codigo="CAL", datos={})}
        def revisar(indicador, unidad, cita="1"):
            hechos = {cita: [dict(indicador=indicador, unidad=unidad, valor="75")]}
            return cierre_respuesta.pendiente(pregunta, [], "Resultado [E1]", fuentes, ["1"], hechos)
        self.assertTrue(revisar("observado", "m²"))
        self.assertTrue(revisar("aceptado_pct", "%"))
        self.assertTrue(revisar("observado_lote_pct", "%", "2"))
        self.assertFalse(revisar("observado_lote_pct", "%"))
        self.assertTrue(cierre_respuesta.pendiente(pregunta, [], "¿Hay consolidado?", {}, [], {}))

    def test_pedir_la_cifra_no_equivale_a_informarla(self):
        self.assertTrue(self.revisar("¿Cuánto material quedó?", "Salieron del patio 160 t [E1]. ¿Qué cantidad quedó?"))
        self.assertTrue(self.revisar("¿Cuánto material quedó?", "Falta el acuse del destino [E1]."))
        self.assertFalse(self.revisar("¿Cuánto queda en patio?", "Quedan disponibles en patio 20 t [E1]."))

    def test_un_acuse_de_otra_cita_no_cubre_la_respuesta(self):
        fuentes = {str(i): dict(codigo="INV", datos=calcular(BASE + [SALIDA] + extras))
                   for i, extras in enumerate(([], [ACUSE]), 1)}
        texto = "La recepción en destino fue confirmada [E1]."
        self.assertTrue(cierre_respuesta.pendiente("¿Se acreditó la recepción en destino?", [], texto,
                                                  fuentes, ["1"], {}))
        self.assertFalse(cierre_respuesta.pendiente("¿Se acreditó la recepción en destino?", [],
                                                   texto.replace("E1", "E2"), fuentes, ["2"], {}))

    def test_el_plan_puede_omitir_la_medida_central(self):
        nombre = "conciliar_inventario"
        datos = calcular(BASE + [SALIDA])
        herramienta = harness.Herramienta("Balance", {"partida": {"type": "string"}}, ("partida",),
                                          lambda partida: datos, "INV")
        catalogo = {k: herramienta for k in ("cierre", "buscar_grail", nombre)}
        meta = dict(objetivo="Medir el stock en patio", herramientas=[nombre], partida="ACERO", indicador="patio")
        turnos = [plan(meta), conforme(), llamadas(peticion("a", nombre, partida="ACERO")),
                  fin("Quedan disponibles en patio 20 t [E1].")]
        with patch("gateway.turno", side_effect=turnos):
            res = list(harness.investigar("¿Qué salió del patio?", [], catalogo, lambda: None))[-1]
        self.assertEqual(res["parcial"], "fuentes")
        self.assertIn("salió del patio", res["texto"])
        self.assertNotIn("20 t", res["texto"])
