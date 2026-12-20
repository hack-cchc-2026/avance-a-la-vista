"""#179. El catálogo del cierre prevalece sobre la disponibilidad de GRAIL."""
import asyncio
from contextlib import closing
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

import gestion
import grail_obras
import test_agentes_obra
import test_chat
import test_consulta_grail

PREGUNTA = "¿Cuánto costó la partida P250 y quién aprobó su aumento de presupuesto de 50 millones?"


class PartidaAusente(unittest.TestCase):
    def comprobar(self, resultado, campo):
        self.assertEqual(resultado["parcial"], "partida_ausente")
        self.assertIn("P250 no existe en esta obra.", resultado[campo])
        self.assertIn("No corresponde atribuirle costos, aumentos de presupuesto ni aprobaciones.", resultado[campo])
        self.assertNotRegex(resultado[campo], r"50 millones|[Ss]incronización")
        for clave in ("llamadas", "pasos", "referencias", "suficiencia"):
            self.assertEqual(resultado[clave], [])

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_demo_y_controller_con_memoria_apagada_pendiente_y_verificada(self):
        demo = test_consulta_grail.Lectura()
        demo.setUp()
        self.addCleanup(demo.doCleanups)
        obra = test_agentes_obra.Agentes()
        obra.setUp()
        self.addCleanup(obra.doCleanups)
        obra.acta(8)
        for estado in ("apagada", "pendiente", "verificada"):
            with self.subTest(estado=estado), patch("supervisor_grail.habilitado", estado != "apagada"):
                if estado == "verificada":
                    demo.proyectar()
                    with closing(gestion.conectar()) as con:
                        raiz = test_consulta_grail.raiz(Path(gestion.ruta_gestion()))
                        asyncio.run(grail_obras.proyectar(con, raiz, 1))
                self.assertEqual(demo.buscar()["estado"], "verificada" if estado == "verificada" else "pendiente")
                self.assertEqual(bool(obra.ver()["pendientes"]), estado != "verificada")
                with patch("gateway.opciones", return_value=[dict(id="deepseek")]), patch(
                    "gateway.turno", side_effect=AssertionError("No debe llamar al proveedor")
                ) as proveedor:
                    self.comprobar(test_chat.enviar(demo.app, PREGUNTA), "texto")
                    v = obra.escribir("chat", pregunta=PREGUNTA, proveedor="deepseek", consentimiento=True)
                    self.comprobar(v["chat"][-1], "conclusion")
                    proveedor.assert_not_called()
