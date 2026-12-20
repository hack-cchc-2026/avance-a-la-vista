"""Ranking del cierre por los dos flujos de chat y con proveedor simulado."""
import json
import unittest
from unittest.mock import patch

import agente_obra_nativo
import chat_nativo
import gestion
import harness
import test_chat
import test_gestion
import test_mvp
from test_ag16 import plan
from test_harness import conforme, fin, llamadas, peticion

PREGUNTA = "¿Cuáles son las 3 partidas con mayor sobrecosto proyectado frente a su presupuesto y de cuánto es cada uno?"


def proveedor(texto, limite=3):
    nombre = "ranking_partidas"
    meta = dict(objetivo="Mayores sobrecostos", indicador="desvio_clp", herramientas=[nombre])
    consulta = llamadas(peticion("a", nombre, indicador="desvio_clp", limite=limite))
    return patch("gateway.turno", side_effect=[plan(meta), conforme(), consulta, fin(texto)])


class RankingChat(unittest.TestCase):
    def setUp(self):
        self.demo = test_mvp.Pruebas()
        self.demo.setUp()
        self.addCleanup(self.demo.doCleanups)

    def test_demo(self):
        texto = ("P063: sobrecosto $2.454.748 [E1].\nP008: sobrecosto $2.082.630 [E1].\n"
                 "P033: sobrecosto $1.541.829 [E1].")
        corte = "Corte: 2026-04-15 [E1].\n"
        for entrada in (texto, corte + texto):
            with proveedor(entrada):
                r = test_chat.enviar(self.demo, PREGUNTA)
            self.assertEqual(r["texto"], corte + texto)
            self.assertEqual(r["suficiencia"][0]["estado"], "confirmada")
            self.assertEqual([(h["partida"], h["segmento"]) for h in r["pasos"][0]["hechos"] if h.get("partida")],
                             [("P063", 2), ("P008", 3), ("P033", 4)])

    def test_pendiente_y_holgura_con_su_unidad(self):
        catalogo = chat_nativo.capacidades(None, self.demo.req("estado"), {}, {})
        for indicador, frase, unidad in (("etc_clp", "P187: costo pendiente $24.587.472 [E1].", "clp"),
                                         ("holgura", "P141: holgura 197 días [E1].", "dias")):
            datos = catalogo["ranking_partidas"].ejecutar(indicador)
            hechos = {}
            harness.verificar(frase, {"1": dict(datos=datos, codigo="RANK")}, hechos)
            self.assertEqual(hechos["1"][0]["indicador"], indicador)
            self.assertEqual(hechos["1"][0]["unidad"], unidad)

    def test_no_admite_corte_ajeno_ni_cita_compartida(self):
        catalogo = chat_nativo.capacidades(None, self.demo.req("estado"), {}, {})
        datos = catalogo["ranking_partidas"].ejecutar("desvio_clp")
        for texto in ("Corte: 2026-04-16 [E1].", "P063: sobrecosto $2.454.748. P008: sobrecosto $2.082.630 [E1]."):
            with self.assertRaises(ValueError):
                harness.verificar(texto, {"1": dict(datos=datos, codigo="RANK")})

    def test_empate_y_menos_partidas_que_el_limite(self):
        app = test_gestion.Gestion()
        app.setUp()
        self.addCleanup(app.doCleanups)
        obra = test_gestion.proyecto()
        for p, extra in zip(obra["partidas"], (30, 60, 60)):
            p["real"] += extra
        app.api("obra", dict(accion="guardar", obra=obra))
        sid = gestion.sesion(app.cookie)
        texto = "\n".join(f"Partida {k}: sobrecosto {v} CLP [E1]." for k, v in (("B", 60), ("C", 60), ("A", 30)))
        with proveedor(texto, limite=10):
            r = json.loads(list(agente_obra_nativo.transmitir(
                dict(id=1, revision=1, consentimiento=True, pregunta=PREGUNTA), sid))[-1])
        self.assertEqual(r["texto"], "Corte: revisión 1 [E1].\n" + texto)
        self.assertEqual([h["partida"] for h in r["pasos"][0]["hechos"] if h.get("partida")], ["B", "C", "A"])
        evidencia = {"1": dict(datos=r["pasos"][0]["datos"]["RANK"], codigo="RANK")}
        # El total de partidas (3) no acredita el número de revisión.
        for falsa in ("Revisión 3", "Corte 3", "Revisión 10"):
            salida = harness._corte_ranking(falsa + " [E1].", evidencia)
            self.assertTrue(salida.startswith("Corte: revisión 1 [E1]."))
            with self.assertRaises(ValueError):
                harness.verificar(salida, evidencia)
