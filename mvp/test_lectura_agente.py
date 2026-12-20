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

    def test_conserva_datos_comprobados_y_condiciones_pendientes(self):
        meta = dict(objetivo="Evaluar la entrega", herramientas=["evaluar_promesa"], indicador="entrega")
        texto = ("Lectura del agente: No es creíble, porque se proyecta para el 4 de septiembre. "
                 "Hay 0 de 4 respaldos confirmados. Son 12 días de atraso. Pediría las confirmaciones pendientes.\n\n"
                 "Entrega 2026-09-04 [E1].\nCondiciones pendientes: reposición de placa, Bodega [E1].\n"
                 "La compra está pendiente [E1].")
        turnos = [plan(meta), conforme(), llamadas(peticion("p", "evaluar_promesa")), fin(texto)]
        with patch("gateway.turno", side_effect=turnos):
            t = enviar(self.app, "Prometen entregar la obra el 31 de agosto, es creíble?")["texto"]
        for fiel in ("No es creíble, porque se proyecta para el 2026-09-04.", "Hay 0 de 4 respaldos confirmados.",
                     "Pediría las confirmaciones pendientes.", "Condiciones pendientes: reposición de placa"):
            self.assertIn(fiel, t)
        for falso in ("12 días", "compra"):
            self.assertNotIn(falso, t)

    def test_sin_rotulo_no_altera_la_respuesta(self):
        self.assertEqual(self.responder(HECHOS), HECHOS)
        self.assertEqual(lectura_agente.separar(HECHOS), (HECHOS, ""))
        self.assertNotIn("No expongas razonamiento", harness.GUIA)


if __name__ == "__main__":
    unittest.main()
