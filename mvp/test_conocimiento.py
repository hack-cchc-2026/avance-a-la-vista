"""La fuente de conocimiento es el evento de obra, nunca el turno privado."""
from contextlib import closing
import importlib.util
import json
import sqlite3
import unittest

import servicio
import test_consulta_grail
import test_promesas


class Conocimiento(unittest.TestCase):
    def setUp(self):
        self.registro = test_promesas.Registro()
        self.registro.setUp()
        self.addCleanup(self.registro.doCleanups)
        self.app = self.registro.app

    def test_ciclo_y_privacidad(self):
        p = self.registro.alta()
        self.registro.cierre(p, aceptacion="2026-04-30")
        self.app.accion("responder_gemelo", gemelo="terreno", clave="personal",
                        respuesta="si", partida="P165", referencia="Folio privado")
        self.app.accion("rechazar", rol="jefatura", motivo="Revisión privada")
        servicio.preparar()
        with closing(sqlite3.connect(servicio.DB)) as con:
            filas = con.execute("SELECT resumen FROM memoria ORDER BY version").fetchall()
        self.assertNotIn("privad", str(filas))
        ciclo = [json.loads(r)["conocimiento"] for r, in filas]
        self.assertEqual([c["fuente"] for c in ciclo], [f"eventos:{i}" for i in range(1,6)])
        self.assertEqual(ciclo[0]["controller"]["fase"], "Investigar capacidad")
        self.assertEqual(ciclo[1]["promesa"]["fase"], "emitida")
        self.assertFalse(ciclo[2]["promesa"]["cumplida_en_plazo"])
        self.assertEqual(ciclo[3]["gemelo"]["respuesta"], "si")
        self.assertEqual(ciclo[4]["decision"]["resultado"], "rechazar")

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_lectura_verificada_aislada(self):
        lectura = test_consulta_grail.Lectura()
        lectura.setUp()
        self.addCleanup(lectura.doCleanups)
        lectura.app.accion("rechazar", rol="jefatura", motivo="Motivo privado")
        self.assertFalse(lectura.buscar()["evidencias"])
        lectura.proyectar()
        rechazo = lectura.buscar(entidad="DECISION_V2")["evidencias"]
        self.assertEqual(len(rechazo), 1)
        self.assertIn("rechazar", rechazo[0]["contenido"])
        self.assertNotIn("privado", str(rechazo))
        lectura.app.reiniciar()
        lectura.proyectar()
        self.assertFalse(lectura.buscar(entidad="DECISION_V2")["evidencias"])
