"""E250-20. Fichas y documentos reales de la entrega sintética, con proveedor simulado."""
import asyncio
from contextlib import closing
import importlib.util
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mvp"))

import gestion
import grail_obras
from sinteticas import expedientes, generar
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan

TOOL = "consultar_avance_corte"


@unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
class Avance(unittest.TestCase):
    def preguntar(self, api, ctx, p, fecha, pregunta, respuesta):
        args = dict(partida=p["codigo"], fecha=fecha)
        base = dict(ctx, partida=args["partida"])
        cursor = api("agentes", dict(base, accion="ver"))["cursor"]
        meta = dict(objetivo=pregunta, herramientas=[TOOL], historica=True,
                    indicador="validado", unidad=p["unidad"], **args)
        turnos = [plan(meta), conforme(), llamadas(peticion("p", TOOL, **args)), fin(respuesta)]
        with patch("gateway.turno", side_effect=turnos):
            return api("agentes", dict(base, accion="chat", proveedor="agente", cursor=cursor,
                       consentimiento=True, pregunta=pregunta))["chat"][-1]

    def test_veinte_preguntas(self):
        raiz = Path(self.enterContext(tempfile.TemporaryDirectory()))
        db = raiz / "prueba.sqlite3"
        self.enterContext(patch.dict(os.environ, OBRA_DB=str(db)))
        self.enterContext(patch("gateway.opciones", return_value=[dict(id="agente")]))
        self.enterContext(patch("gateway._enviar", side_effect=AssertionError("Proveedor externo")))
        api, _ = expedientes.registrar(gestion, "prueba", secrets.token_urlsafe(24))
        entrega = raiz / "v1"
        generar.entrega(entrega, "v1")
        total = 0
        for obra in sorted((entrega / "obras").iterdir()):
            paquete = expedientes.expediente(obra, 0)
            ctx = expedientes.cargar_obra(api, paquete)
            with closing(gestion.conectar()) as con:
                asyncio.run(grail_obras.proyectar(con, raiz / ".grail" / Path(gestion.ruta_gestion()).name, ctx["id"]))
            casos = json.loads((entrega / "evaluacion" / obra.name / "respuestas.json").read_text())
            for i, (fecha, ficha) in enumerate(paquete[0]):
                caso = casos[33 + i * 4]
                with self.subTest(id=caso["id"]):
                    p = ficha["partidas"][0]
                    partida = p["codigo"]
                    esperado = f"{p['avance']} {p['unidad']}"
                    self.assertEqual(esperado, caso["esperado"])
                    respuesta = f"{partida} al {fecha}, avance validado de {esperado} [E1]."
                    chat = self.preguntar(api, ctx, p, fecha, caso["pregunta"], respuesta)
                    self.assertFalse(chat["parcial"], chat)
                    self.assertEqual(chat["suficiencia"][0]["estado"], "confirmada")
                    dato = json.loads(chat["pasos"][0]["dato"])["AC"]
                    self.assertEqual(dato["fuente"]["revision"], i + 1)
                    self.assertEqual((dato["partida"], dato["corte"]), (partida, fecha))
                    self.assertEqual((dato["valor"], dato["unidad"]), (p["avance"], p["unidad"]))
                    self.assertEqual([(c["folio"], c["ref"], c["cita"]) for c in chat["citas_actas"]],
                                     [(caso["fuentes"][0], "F4", "E1")])
                    total += 1
            for control, fecha in (("sin respaldo", "2030-06-01"), ("futuro", "2030-06-23")):
                with self.subTest(obra=obra.name, control=control):
                    pregunta = f"¿Qué cantidad de {partida} estaba validada al {fecha} y en qué unidad?"
                    chat = self.preguntar(api, ctx, p, fecha, pregunta, "¿Puedes aportar la ficha de ese corte?")
                    self.assertTrue(chat["parcial"])
                    self.assertEqual(chat["suficiencia"][0]["estado"], "sin_resultados")
                    self.assertEqual(set(json.loads(chat["pasos"][0]["dato"])["AC"]), {"falta"})
                    self.assertFalse(chat["citas_actas"])
        self.assertEqual(total, 20)
