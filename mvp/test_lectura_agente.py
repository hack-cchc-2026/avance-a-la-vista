"""La opinión del agente se muestra rotulada y nunca se disfraza de dato."""
import unittest
from unittest.mock import patch

import harness
import lectura_agente
from test_chat import enviar
from test_evaluar_promesa import Promesa as _Base
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan

HECHOS = "Entrega 2026-09-04 [E1]."


class Lectura(unittest.TestCase):
    setUp = _Base.setUp

    def responder(self, texto):
        meta = dict(objetivo="Riesgo de plazo", herramientas=["cierre"], indicador="entrega")
        turnos = [plan(meta), conforme(), llamadas(peticion("c", "cierre")), fin(texto)]
        with patch("gateway.turno", side_effect=turnos) as modelo:
            r = enviar(self.app, "Qué me debería preocupar?")
        self.assertEqual(modelo.call_count, 4)
        self.assertFalse(r.get("parcial"))
        self.assertIn(HECHOS, r["texto"])
        return r["texto"]

    def test_conserva_el_criterio_rotulado(self):
        texto = self.responder("Lectura del agente: Partiría por el pavimento, porque manda la fecha.\n\n" + HECHOS)
        self.assertTrue(texto.startswith("Lectura del agente: Partiría por el pavimento, porque manda la fecha."))

    def test_retira_datos_estados_y_contradicciones_de_la_lectura(self):
        texto = self.responder(
            "Lectura del agente: Partiría por el pavimento. Costará $9.000.000. La compra está aprobada. "
            "Reforzar no cambia la entrega.\n\n" + HECHOS)
        self.assertIn("Lectura del agente: Partiría por el pavimento.", texto)
        for falso in ("9.000.000", "aprobada", "no cambia"):
            self.assertNotIn(falso, texto)

    def test_sin_rotulo_no_altera_la_respuesta(self):
        self.assertEqual(self.responder(HECHOS), HECHOS)
        self.assertEqual(lectura_agente.separar(HECHOS), (HECHOS, ""))
        self.assertNotIn("No expongas razonamiento", harness.GUIA)


if __name__ == "__main__":
    unittest.main()
