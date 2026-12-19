import asyncio
from contextlib import closing
import importlib.util
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

import proyector
import servicio
import test_mvp


class Memoria(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.raiz = Path(servicio.DB).parent / "memoria"

    def leer(self):
        codigo, _, datos, _ = servicio.responder("GET", "/api/memoria")
        self.assertEqual(codigo, 200)
        return json.loads(datos)

    def test_borradores_y_rechazos(self):
        self.app.lote("01_avance.csv")
        self.app.lote("99_errores.csv")
        self.app.req("aplicar", code=409, token="inexistente")
        self.assertEqual(self.leer(), dict(ensayo=1, version=1, pendientes=1, antecedentes=[]))

    def test_migracion(self):
        self.app.accion("dotacion", personas=12)
        with closing(sqlite3.connect(servicio.DB)) as con:
            con.execute("DROP TABLE memoria")
        servicio.preparar()
        servicio.preparar()
        self.assertEqual(self.leer()["pendientes"], 2)

    def test_rollback(self):
        with patch("memoria.encolar", side_effect=RuntimeError("fallo")):
            with self.assertRaises(RuntimeError):
                self.app.accion("dotacion", personas=12)
        self.assertEqual(self.app.req("estado")["version"], 1)

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_integracion_sdk(self):
        with closing(sqlite3.connect(servicio.DB)) as con:
            def procesar():
                return asyncio.run(proyector.procesar(con, self.raiz))

            self.assertEqual(procesar(), 1)
            self.assertEqual(procesar(), 0)
            self.assertEqual(self.leer()["antecedentes"][0]["utilidad"], 43926426)
            self.app.aplicar("01_avance.csv", "02_costo.xlsx", "03_plazo.csv")
            self.assertEqual(self.leer()["antecedentes"], [])
            original = proyector.registrar

            async def interrumpir(*args):
                await original(*args)
                raise RuntimeError("Interrupción tras escribir en GRAIL")

            with patch("proyector.registrar", interrumpir), self.assertRaises(RuntimeError):
                procesar()
            self.assertEqual(self.leer()["pendientes"], 1)
            self.assertEqual(procesar(), 2)
            self.assertEqual(procesar(), 0)
            actual, anterior = self.leer()["antecedentes"]
            self.assertNotEqual(actual["observacion"], anterior["observacion"])
            self.assertEqual(actual["partidas"], ["P123", "P138", "P160"])
            self.assertEqual((actual["utilidad"], actual["entrega"]), (41376426, "2030-09-07"))
            self.app.reiniciar()
            self.app.aplicar("04_ruta.xlsx")
            self.assertEqual(procesar(), 2)
            memoria = self.leer()
            self.assertEqual(memoria["ensayo"], 2)
            self.assertEqual([e["version"] for e in memoria["antecedentes"]], [4, 3])
            self.assertEqual(memoria["antecedentes"][0]["criticas"], ["P040"])
            self.assertEqual(procesar(), 0)
