import asyncio
from contextlib import closing
import importlib.util
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

from test_chat import enviar
from test_harness import alcance, conforme,fin,llamadas,peticion
import gemelos
import proyector
import servicio
import test_mvp


class Gemelos(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)

    def vista(self, params="", code=200):
        status, _, body, _ = servicio.responder("GET", "/api/gemelos" + params)
        self.assertEqual(status, code)
        return json.loads(body)

    def responder(self, rol, respuesta="si", **kw):
        b = dict(gemelo=rol, clave=gemelos.ROLES[rol][1], respuesta=respuesta,
                 partida="P165", referencia="Folio-privado")
        return self.app.accion("responder_gemelo", **{**b, **kw})

    def test_lectura(self):
        vista = self.vista()
        self.assertEqual(len(vista["fichas"]), 4)
        self.assertEqual(vista["memoria"], "Pendiente")
        for rol in ("bodega", "terreno"):
            filas = self.vista("?rol=" + rol)["fichas"]
            self.assertEqual([f["rol"] for f in filas], [rol])
            self.assertNotIn("$", str(filas))
            self.assertNotIn("utilidad", str(filas).lower())
        self.assertIn("4.686 m2", str(self.vista("?rol=bodega")))
        self.assertTrue(all(f["control"] is None for f in self.vista("?partida=P040")["fichas"]))
        self.vista("?rol=otra", 422)
        self.vista("?partida=P999", 422)

    def test_controles(self):
        self.responder("bodega", clave="personal", code=403)
        self.responder("terreno", partida="P040", code=403)
        self.responder("terreno", referencia=" ", code=422)
        self.responder("terreno", version=0, code=409)
        self.responder("bodega", "no")
        self.app.accion("validar", clave="material", valor=True, code=409)
        for rol in ("direccion", "administracion", "terreno"):
            self.responder(rol)
        self.assertEqual(self.vista("?rol=bodega")["fichas"][0]["estado"], "Bloqueado")
        self.app.accion("aprobar", rol="jefatura", motivo="Verificado", code=409)
        self.responder("bodega", "desconocido")
        self.assertEqual(len(self.app.req("estado")["estado"]["checks"]), 3)
        self.responder("bodega")
        self.app.accion("aprobar", rol="terreno", motivo="Verificado", code=403)
        self.app.accion("aprobar", rol="jefatura", motivo="Verificado")
        self.responder("bodega", code=409)
        self.app.accion("sin_acta")
        self.assertIn("Falta el acta", str(self.vista("?rol=administracion")))

    def test_invalidacion(self):
        self.responder("terreno")
        self.app.accion("dotacion", personas=12)
        self.assertEqual(self.vista("?rol=terreno")["fichas"][0]["estado"], "Pendiente")
        self.responder("direccion")
        self.app.aplicar("04_ruta.xlsx")
        self.assertIn("P040", self.vista("?rol=direccion")["fichas"][0]["tarea"])
        self.assertFalse(self.app.req("estado")["estado"]["reportes"])
        self.app.accion("vencer")
        self.responder("bodega", code=409)
        self.app.reiniciar()
        self.assertEqual(self.vista()["ensayo"], 2)

    def test_controller(self):
        herramientas = llamadas(*(peticion(k,"consultar_"+k,partida="P165") for k in gemelos.ROLES))
        with patch("gateway.turno",side_effect=[alcance(fuente="consultar_bodega"), conforme(),herramientas,fin("Revisar [E1] [E2] [E3] [E4].")]):
            r = enviar(self.app,"Consulta a los cuatro gemelos")
        self.assertEqual(len(r["pasos"]),4)
        bodega = next(p["datos"]["B03"] for p in r["pasos"] if "B03" in p["datos"])
        self.assertNotIn("$",str(bodega))
        self.assertIn("4.686",str(bodega))

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_memoria(self):
        for codigo in gemelos.ROLES:
            self.responder(codigo)
        with closing(sqlite3.connect(servicio.DB)) as con:
            raiz = Path(servicio.DB).parent / "memoria"
            self.assertEqual(asyncio.run(proyector.procesar(con, raiz)), 5)
        vista = self.vista()
        self.assertEqual(vista["memoria"], "Verificada")
        self.assertTrue(all("GRAIL" in f["fuente"] for f in vista["fichas"]))
        self.assertNotIn("Folio-privado", str(self.app.req("memoria")))
        self.app.accion("dotacion", personas=12)
        with closing(sqlite3.connect(servicio.DB)) as con:
            self.assertEqual(asyncio.run(proyector.procesar(con, raiz)), 1)
        bodega = self.vista("?rol=bodega")["fichas"][0]
        self.assertEqual(bodega["estado"], "Pendiente")
        self.assertEqual([h["version"] for h in bodega["historial"]], [5])
        self.assertNotIn("GRAIL", bodega["fuente"])
