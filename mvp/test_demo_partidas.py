"""Regresiones de la demo en cierres descartables."""
import json
import unittest
from unittest.mock import patch

import agente_obra_nativo
import chat_nativo
import clasificacion_partidas
import gateway
import gestion
import harness
import motor
import suficiencia
import test_chat
import test_gestion
import test_mvp


class Demo(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)

    def catalogo(self):
        return chat_nativo.capacidades(None, self.app.req("estado"), {}, {})

    def test_costo_con_y_sin_atraso(self):
        for activa in (6, 8, 12):
            self.app.accion("dotacion", personas=activa)
            catalogo = self.catalogo()
            self.assertEqual(catalogo["cierre"].ejecutar()["costo_dia_atraso_clp"], motor.DIA_COST)
            for n, costo in ((6, 0), (8, 920000), (12, 1920000)):
                datos = catalogo["simular_dotacion"].ejecutar(personas=n)
                self.assertEqual(datos["costo_dia_atraso_clp"], 450000)
                self.assertEqual(datos["refuerzo"], costo)

    def test_escenario_por_respaldar(self):
        self.app.accion("dotacion", personas=6)
        self.app.accion("investigar", gemelo="terreno", clave="capacidad", partida="P165",
                        referencia="Test", respuesta="si")
        cierre = self.catalogo()["cierre"].ejecutar()
        self.assertIn("por respaldar", cierre["estado_dotacion"])
        self.assertEqual(cierre["utilidad_base_clp"], 43046426)
        self.assertEqual(cierre["personas_base"], 6)

    def test_informe_parcial_con_y_sin_cotizacion(self):
        simular = self.catalogo()["simular_dotacion"]
        for n in (6, 8, 10, 12):
            with self.subTest(personas=n):
                datos = simular.ejecutar(personas=n)
                solicitud = dict(herramienta="simular_dotacion", argumentos={"personas": n}, referencia="E1")
                paso = dict(solicitud=solicitud, datos={"S05": datos})
                [(ref, texto)] = suficiencia.simulaciones([paso], [n])
                self.assertEqual(ref, "E1")
                self.assertEqual("sin cotización" in texto, n == 10)
                self.assertEqual("utilidad $" in texto, n != 10)

    def test_cotizacion_no_prueba_disponibilidad(self):
        datos = self.catalogo()["simular_dotacion"].ejecutar(personas=12)
        self.assertTrue(datos["tiene_cotizacion"])
        self.assertNotIn("disponible", datos)
        evidencia = {"1": dict(codigo="S05", datos=datos)}
        with self.assertRaisesRegex(ValueError, "Terreno"):
            harness.verificar("Disponibilidad real: existe una cotización para 12 personas [E1].", evidencia)
        harness.verificar("La cotización no confirma disponibilidad [E1].", evidencia)

    def test_clasificacion_de_la_obra(self):
        herramienta = self.catalogo()["ranking_partidas"]
        r = herramienta.ejecutar("desvio_clp")
        self.assertEqual([(x["partida"], x["desvio_clp"]) for x in r["partidas"]],
                         [("P063", 2454748), ("P008", 2082630), ("P033", 1541829)])
        evidencia = {"1": dict(codigo="RANK", datos=r)}
        harness.verificar("P063: sobrecosto CLP 2454748 [E1].", evidencia)
        with self.assertRaises(ValueError):
            harness.verificar("P008: sobrecosto CLP 2454748 [E1].", evidencia)
        self.assertFalse(herramienta.validar(dict(indicador="desvio_clp", limite=1000)))

    def test_inexistente(self):
        with patch.object(gateway, "turno", side_effect=AssertionError):
            r = test_chat.enviar(self.app, "¿Quién aprobó el aumento de P250?")
        self.assertEqual(r["parcial"], "partida_ausente")
        self.assertIn("P250 no existe en esta obra", r["texto"])
        self.assertFalse(r["llamadas"])
        self.assertFalse(clasificacion_partidas.validar_codigos("p165 y OC-P250", ["P165"]))


class Propia(unittest.TestCase):
    def test_obra_propia(self):
        app = test_gestion.Gestion()
        app.setUp()
        self.addCleanup(app.doCleanups)
        app.api("obra", dict(accion="guardar", obra=test_gestion.proyecto()))
        sid = gestion.sesion(app.cookie)
        catalogo, _ = agente_obra_nativo.capacidades(sid, 1, 1)
        for indicador in ("holgura", "desvio_clp", "etc_clp"):
            filas = catalogo["ranking_partidas"].ejecutar(indicador, limite=20)["partidas"]
            self.assertEqual(len(filas), 3)
            self.assertEqual(filas, sorted(filas, key=lambda x: (-x[indicador], x["partida"])))
        with patch.object(gateway, "turno", side_effect=AssertionError):
            b = dict(id=1, revision=1, consentimiento=True, pregunta="¿Cuánto costó P250?")
            r = json.loads(list(agente_obra_nativo.transmitir(b, sid))[-1])
        self.assertEqual(r["parcial"], "partida_ausente")
