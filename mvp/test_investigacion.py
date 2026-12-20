import asyncio
from contextlib import closing
import importlib.util
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

import promesas
import proyector
import servicio
import test_mvp


class Investigacion(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)

    def caso(self):
        return self.app.req("estado")["investigacion"]

    def responder(self, respuesta="si", **otros):
        caso = self.caso()
        t = caso["tareas"][0]
        accion = "investigar" if t["clave"] in ("ruta", "capacidad", "acta") else "responder_gemelo"
        b = dict(respuesta=respuesta, referencia="Folio-reservado", gemelo=t["rol"],
                 partida=caso["partida"], clave=t["clave"])
        return self.app.accion(accion, **{**b, **otros})

    def test_declaracion_capacidad(self):
        self.app.accion("dotacion", personas=6)
        panel = self.responder(referencia="Test", usuario=99)
        registro = panel["historial"][0]
        self.assertIn("Escenario por respaldar", registro["tipo"])
        declaracion = registro["detalle"]["gemelo"]["declaracion"]
        self.assertEqual(declaracion["autor"], 1)
        self.assertEqual(declaracion["tipo"], "Declarada sin documento")
        self.assertTrue(declaracion["hora"].endswith("+00:00"))
        self.assertEqual(panel["estado"]["reportes"]["terreno"]["declaracion"], declaracion)
        self.assertEqual(panel["investigacion"]["comparacion"]["base"], "A0")
        self.assertEqual(panel["investigacion"]["fase"], "Recopilar evidencia")

    def test_actualizar_personal_conserva_autoria_y_cierre(self):
        self.app.accion("dotacion", personas=6)
        inicial = self.responder(referencia="Test")["historial"][0]
        for respuesta, referencia, tipo in (
            ("no", "Sin cuadrilla", "Declarada sin documento"),
            ("si", "Acta 18", "Acta o folio declarado"),
            ("si", "dotacion.pdf", "Archivo declarado"),
        ):
            panel = self.app.accion("responder_gemelo", gemelo="terreno", clave="personal",
                                    partida="P165", respuesta=respuesta, referencia=referencia,
                                    usuario=99)
            actual = panel["estado"]["reportes"]["terreno"]["declaracion"]
            self.assertEqual(actual["autor"], 1)
            self.assertTrue(actual["hora"].endswith("+00:00"))
            self.assertEqual(actual["tipo"], tipo)
            self.assertEqual(panel["historial"][0]["detalle"]["gemelo"]["declaracion"], actual)
            self.assertIn(inicial, panel["historial"])
            self.assertEqual(panel["investigacion"]["comparacion"]["base"], "A0")
            self.assertIsNone(panel["estado"]["decision"])

    def test_ciclo(self):
        self.assertIn("$800.000", self.caso()["recomendacion"])
        self.assertIn("4 personas adicionales", self.caso()["tareas"][0]["pregunta"])
        self.responder(code=409, version=0)
        self.responder(gemelo="direccion", code=422)
        self.responder("desconocido")
        self.assertEqual(self.caso()["escenario"], "A1")
        panel = self.responder()
        self.assertEqual(panel["calculo"]["utilidad"], 44726426)
        self.assertEqual(panel["investigacion"]["entrega"], "2026-08-31")
        self.assertEqual(panel["investigacion"]["comparacion"],
                         dict(base="A1", utilidad=800000, refuerzo=1000000, extension=1800000))
        self.assertEqual([t["rol"] for t in self.caso()["tareas"]], ["bodega","administracion","direccion"])
        self.responder("no")
        self.assertEqual(self.caso()["fase"], "Bloqueada")
        for _ in range(3):
            panel = self.responder()
        self.assertIsNone(panel["estado"]["decision"])
        self.assertEqual(self.caso()["fase"], "Para jefatura")
        self.app.accion("aprobar", rol="jefatura", motivo="Respaldo revisado")
        self.assertEqual(self.caso()["fase"], "Seguimiento")
        self.app.accion("sin_acta")
        self.assertEqual(self.caso()["fase"], "Falta acta")
        self.responder(avance=326, code=422)
        panel = self.responder(avance=268)
        self.assertIn("-2 m²", panel["investigacion"]["recomendacion"])
        self.assertIn("-0.62", str(self.caso()["alertas"]))
        self.assertFalse(self.caso()["tareas"])
        self.app.accion("sin_acta", code=409)
        self.app.accion("investigar", clave="acta", gemelo="administracion", partida="P165",
                        avance=270, referencia="acta", code=422)

    def test_sin_personal(self):
        self.responder("no")
        self.assertEqual(self.caso()["escenario"], "A1")
        self.assertEqual(len(self.caso()["tareas"]), 4)
        self.app.accion("vencer")
        self.assertFalse(self.caso()["tareas"])
        self.app.accion("rechazar", rol="jefatura", motivo="Oferta vencida")
        self.assertEqual(self.caso()["fase"], "Rechazada")
        self.app.reiniciar()
        self.assertEqual(self.caso()["ensayo"], 2)
        self.assertEqual(self.caso()["fase"], "Investigar capacidad")

    def test_ruta_y_pruebas(self):
        inicial = self.caso()
        self.app.lote("04_ruta.xlsx")
        self.app.lote("99_errores.csv")
        servicio.preparar()
        self.assertEqual(inicial, self.caso())
        self.app.aplicar("04_ruta.xlsx")
        self.assertEqual(self.caso()["partida"], "P040")
        self.assertNotIn("800.000", str(self.caso()))
        self.responder("no")
        self.assertIn("Escala", self.caso()["recomendacion"])
        self.assertFalse(self.app.req("estado")["estado"]["checks"])
        self.app.reiniciar()
        self.app.aplicar("06_recuperar.xlsx")
        self.app.accion("dotacion", personas=12)
        self.assertEqual(self.caso()["propuesta"], 8)
        self.assertEqual(self.caso()["fase"], "Cambiar escenario")

    def test_indice_sin_sobrescribir(self):
        from confiabilidad.inferencia import VARIABLES
        ruta = Path(servicio.DB).parent / "modelo.json"
        modelo = dict(version="plazo-sintetico-v2", solo_simulacion=True, intercepto=0,
                      pesos=dict.fromkeys(VARIABLES, 1))
        ruta.write_text(json.dumps(modelo))
        with patch.object(promesas,"MODELO",ruta):
            p = self.app.accion("prometer", partida="P165", necesidad="2026-04-16", meta="2026-04-24",
                        equipo_plan=12, equipo_confirmado=10, rendimiento_previo=0.12,
                        presupuesto_clp=6500000, responsable="ADM-01", rol="Terreno",
                        evidencia="EVI", pedido_confirmado=True, bloqueo=False)["promesas"][0]
            nuevo = self.responder()
            self.assertEqual(p,nuevo["promesas"][0])
            i = nuevo["investigacion"]["indice"]
            self.assertGreater(i["actual"],i["inicial"])
            self.app.accion("dotacion", personas=8)
            informe = self.app.req("controller", modo="investigar")
            self.assertIn("prevé 12 personas y el escenario usa 8", str(informe["contrastes"]))
            self.app.aplicar("04_ruta.xlsx")
            self.assertIsNone(self.caso()["indice"]["actual"])

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_grail(self):
        self.responder()
        with closing(sqlite3.connect(servicio.DB)) as con:
            self.assertEqual(asyncio.run(proyector.procesar(con, Path(servicio.DB).parent / "memoria")), 2)
        m = self.app.req("memoria")
        self.assertNotIn("Folio-reservado",str(m))
        self.assertEqual(m["antecedentes"][0]["investigacion"]["pendientes"], ["material","fabrica","facultad"])

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_investigar_cambio_de_respaldo(self):
        self.responder()
        self.responder("no")
        self.responder("si")
        with closing(sqlite3.connect(servicio.DB)) as con:
            asyncio.run(proyector.procesar(con, Path(servicio.DB).parent / "memoria"))
        informe = self.app.req("controller", modo="investigar")
        self.assertEqual(informe["memoria"], "Verificada")
        self.assertIn("Bloqueado en v3 a Confirmado en v4", str(informe["contrastes"]))
        self.assertNotIn("Folio-reservado", str(informe))
