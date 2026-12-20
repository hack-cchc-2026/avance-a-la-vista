"""Recuperar la fecha y los operandos correctos sin usar ejemplos de la evaluación."""

import json
import unittest
from unittest.mock import patch

import agente_obra_nativo
import gestion
import suficiencia
import test_gestion
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan


class Costos(unittest.TestCase):
    def setUp(self):
        self.app = test_gestion.Gestion()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.obra = test_gestion.proyecto()
        self.app.api("obra", dict(accion="guardar", obra=self.obra, corte="2026-01-10"))
        self.obra["partidas"][0].update(real=45, pendiente=30)
        self.obra["generales"] = 20
        self.actualizar(1)
        self.sid = gestion.sesion(self.app.cookie)
        self.tool = agente_obra_nativo.capacidades(self.sid, 1, 2)[0]["consultar_corte_economico"]

    def actualizar(self, revision):
        self.app.api("obra", dict(accion="guardar", id=1, revision=revision,
                                  obra=self.obra, corte=f"2026-01-{10+revision}"))

    def test_elige_corte_y_excluye_generales_del_directo(self):
        inicial = self.tool.ejecutar(fecha="2026-01-10")
        self.assertEqual(self.tool.ejecutar(numero=1), inicial)
        self.assertEqual(inicial["fuente"]["revision"], 1)
        self.assertEqual(inicial["vigencia"], "historica")
        self.assertEqual(inicial["costo_registrado_clp"], 90)
        self.assertEqual(inicial["costo_pendiente_clp"], 210)
        self.assertEqual(inicial["costo_directo_clp"], 300)
        self.assertEqual(inicial["utilidad_clp"], 85)
        segunda = self.tool.ejecutar(numero=2)
        self.assertNotEqual(segunda["fuente"]["evento"], inicial["fuente"]["evento"])
        self.assertEqual(segunda["corte"], "2026-01-11")
        self.assertEqual(segunda["costo_total_clp"], 295)
        self.assertEqual(segunda["utilidad_clp"], 105)
        self.assertNotIn("responsable", str(segunda))

    def test_sin_fallback_al_actual_ni_a_otra_obra(self):
        self.app.api("obra", dict(accion="guardar", obra=self.obra, corte="2026-01-12"))
        self.assertEqual(set(self.tool.ejecutar(fecha="2026-01-12")), {"falta"})
        self.assertEqual(set(self.tool.ejecutar(numero=3)), {"falta"})
        for args in ({}, {"fecha":"2026-02-30"}, {"fecha":"2026-01-10", "numero":2}):
            with self.assertRaises(ValueError):
                self.tool.ejecutar(**args)
        self.assertFalse(self.tool.validar({"obra":2, "numero":1}))
        self.actualizar(2)
        with self.assertRaises(gestion.Acceso):
            self.tool.ejecutar(numero=1)

    def test_un_total_no_respalda_una_partida_ni_otro_corte(self):
        nombre = "consultar_corte_economico"
        meta = dict(id="O1", objetivo="Costo directo", herramientas=[nombre],
                    historica=True, indicador="costo_directo_clp")
        datos = self.tool.ejecutar(numero=1)
        self.assertEqual(datos["alcance"], "obra completa")
        paso = dict(solicitud=dict(herramienta=nombre, argumentos={"numero": 1}, referencia="E1"),
                    datos={"C02": datos})
        def estado(**campos):
            return suficiencia.revisar(dict(meta, **campos), [paso], None, {})["estado"]
        self.assertEqual(estado(identificador="1"), "recuperada")
        self.assertEqual(estado(identificador="2026-01-10"), "recuperada")
        self.assertEqual(estado(identificador="2026-01-11"), "sin_resultados")
        self.assertEqual(estado(identificador="2"), "sin_resultados")
        self.assertEqual(estado(partida="A"), "sin_resultados")
        self.assertEqual(estado(historica=False), "historica")

    def test_chat_verifica_ambas_operaciones(self):
        for indicador, args, texto in [
            ("costo_directo_clp", {"fecha":"2026-01-10"}, "Costo directo al 2026-01-10 de 300 CLP [E1]."),
            ("utilidad_clp", {"numero":2}, "Utilidad al 2026-01-11 de 105 CLP [E1]."),
        ]:
            nombre = "consultar_corte_economico"
            meta = dict(objetivo="Consultar la ficha", herramientas=[nombre], historica=True, indicador=indicador)
            base = dict(id=1, revision=2, partida="A")
            cursor = self.app.api("agentes", dict(base, accion="ver"))["cursor"]
            with (patch("gateway.opciones", return_value=[dict(id="agente")]),
                  patch("gateway.turno", side_effect=[plan(meta), conforme(),
                        llamadas(peticion("c", nombre, **args)), fin(texto)])):
                respuesta = self.app.api("agentes",dict(base, accion="chat", proveedor="agente",
                    consentimiento=True, pregunta="¿Qué indica la ficha?", cursor=cursor))["chat"][-1]
            self.assertEqual(respuesta["suficiencia"][0]["estado"], "confirmada")
            self.assertEqual(respuesta["referencias"], ["E1"])
            self.assertIn(indicador, json.loads(respuesta["pasos"][0]["dato"])["C02"])
