"""Costos del cierre sin proyector de GRAIL ni proveedor externo."""
from contextlib import closing
import sqlite3
import unittest
from unittest.mock import patch

import agente_obra_nativo
import chat_nativo
import gestion
import harness
import memoria
import servicio
import test_gestion
import test_mvp
from test_ag16 import plan
from test_harness import conforme, fin, llamadas, peticion


class CostosPartida(unittest.TestCase):
    def consultar(self, catalogo, partida, indicadores, respuesta, pregunta):
        nombre = "consultar_administracion"
        metas = [dict(objetivo=i.replace("_", " "), herramientas=[nombre],
                      partida=partida, indicador=i) for i in indicadores]
        consulta = llamadas(peticion("a", nombre, partida=partida))
        with patch("gateway.turno", side_effect=[plan(*metas), conforme(len(metas)), consulta, fin(respuesta)]):
            r = list(harness.investigar(pregunta, [], catalogo, lambda: None))[-1]
        self.assertEqual(r["texto"], respuesta)
        self.assertEqual([m["estado"] for m in r["suficiencia"]], ["confirmada"] * len(metas))
        return r["pasos"][0]["hechos"]

    def test_demo_sin_grail(self):
        app = test_mvp.Pruebas()
        app.setUp()
        self.addCleanup(app.doCleanups)
        with closing(sqlite3.connect(servicio.DB)) as con:
            catalogo = chat_nativo.capacidades(servicio.DB, servicio.panel(con), memoria.consultar(con), {})
        hechos = self.consultar(catalogo, "P019", ["costo_real", "etc_clp", "costo_final"],
            "Costo real $3.232.970 [E1]. Costo pendiente $1.255.239 [E1]. Costo final $4.488.209 [E1].",
            "¿Costo real, pendiente y final de P019?")
        self.assertEqual([h["ruta"] for h in hechos], ["/ac_clp", "/etc_clp", "/eac_clp"])

    def obra(self, real=2200000, pendiente=3000000):
        app = test_gestion.Gestion()
        app.setUp()
        self.addCleanup(app.doCleanups)
        obra = test_gestion.proyecto()
        obra.update(contrato=8000000, partidas=[dict(obra["partidas"][0], codigo="P01", precio=500000,
                                                   real=real, pendiente=pendiente)])
        app.api("obra", dict(accion="guardar", obra=obra))
        return agente_obra_nativo.capacidades(gestion.sesion(app.cookie), 1, 1)[0]

    def test_exceso_sin_grail(self):
        hechos = self.consultar(self.obra(), "P01", ["desvio_clp"],
            "El costo previsto de P01 supera el presupuesto en $200.000 [E1].",
            "¿Cuánto supera el costo previsto de P01 a su presupuesto?")
        self.assertEqual(hechos[0]["ruta"], "/desvio_clp")

    def test_igual_importe_no_habilita_otro_concepto(self):
        catalogo = self.obra(2500000, 2500000)
        hechos = self.consultar(catalogo, "P01", ["presupuesto", "ac_clp", "costo_pendiente", "eac_clp"],
            "Presupuesto $5.000.000 [E1]. Costo real $2.500.000 [E1]. "
            "Costo pendiente $2.500.000 [E1]. Proyectado $5.000.000 [E1].",
            "¿Presupuesto, real, pendiente y proyectado de P01?")
        self.assertEqual([h["ruta"] for h in hechos], ["/presupuesto_clp", "/ac_clp", "/etc_clp", "/eac_clp"])
        datos = catalogo["consultar_administracion"].ejecutar(partida="P01")
        vinculados = {}
        harness.verificar("Real $2.500.000, pendiente $2.500.000 y final $5.000.000 [E1].",
                          {"1": dict(datos=datos, codigo="T06")}, vinculados)
        self.assertEqual([h["ruta"] for h in vinculados["1"]], ["/ac_clp", "/etc_clp", "/eac_clp"])
        for falsa in ("Costo real $5.000.000", "Costo proyectado $2.500.000", "Presupuesto $2.500.000"):
            with self.assertRaises(ValueError):
                harness.verificar(falsa + " [E1].", {"1": dict(datos=datos, codigo="T06")})
