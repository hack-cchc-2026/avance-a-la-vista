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


class Registro(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.datos = dict(partida="P165", necesidad="2026-04-16", meta="2026-04-28",
                          equipo_plan=8, equipo_confirmado=8, rendimiento_previo=0.12,
                          presupuesto_clp=6500000, responsable="ADM-01", rol="Administración",
                          evidencia="EVI-privada", pedido_confirmado=True, bloqueo=False)

    def alta(self, **kwargs):
        return self.app.accion("prometer", **{**self.datos, **kwargs})["promesas"][0]

    def cierre(self, p, **kwargs):
        args = dict(id=p["id"], aceptacion=p["meta"], acta="Acta-privada", verificador="control")
        return self.app.accion("verificar_promesa", **{**args, **kwargs})

    def test_ciclo(self):
        p = self.alta()
        self.assertEqual(p["cantidad"], 91)
        self.assertEqual(self.app.req("promesas/ejemplos")["ejemplos"], [])
        self.app.aplicar("04_ruta.xlsx")
        self.assertEqual(self.app.req("estado")["promesas"][0], p)
        cerrado = self.cierre(p)["promesas"][0]
        self.assertEqual(cerrado["resultado"]["plazo"], 1)
        self.cierre(p, code=422)
        lote = self.app.req("promesas/ejemplos")
        self.assertTrue(lote["sintetico"] and lote["solo_simulacion"])
        exportado = lote["ejemplos"]
        self.assertTrue(exportado[0]["sintetico"] and exportado[0]["entradas"]["sintetico"])
        self.assertEqual(len(exportado), 1)
        self.assertNotIn("privada", json.dumps(exportado))
        self.assertNotIn("aceptacion", exportado[0]["entradas"])
        self.app.reiniciar()
        self.assertEqual(self.app.req("estado")["promesas"], [])
        self.cierre(p, code=422)

    def test_validacion(self):
        for invalido in (dict(equipo_confirmado=9), dict(necesidad=self.datos["meta"]),
                         dict(partida="P999"), dict(bloqueo="no"), dict(evidencia="")):
            self.app.accion("prometer", code=422, **{**self.datos, **invalido})
        p = self.alta()
        self.app.accion("prometer", code=422, **self.datos)
        self.cierre(p, code=409, version=1)
        self.cierre(p, code=422, acta="")
        self.assertEqual(self.cierre(p, aceptacion="2026-04-30")["promesas"][0]["resultado"]["plazo"], 0)

    def test_indice_congelado(self):
        from confiabilidad.inferencia import VARIABLES
        ruta = Path(servicio.DB).parent / "modelo.json"
        modelo = dict(version="plazo-sintetico-v2", solo_simulacion=True,
                      intercepto=0, pesos=dict.fromkeys(VARIABLES, 0))
        ruta.write_text(json.dumps(modelo))
        with patch.object(promesas, "MODELO", ruta):
            p = self.alta()
            self.assertEqual(p["indice"], 50)
            self.assertEqual(len(p["huella"]), 64)
            ruta.unlink()
            self.assertEqual(self.cierre(p)["promesas"][0]["indice"], 50)
            fuera = self.alta(meta="2026-09-01")
            self.assertIsNone(fuera["indice"])
            self.assertIn("ámbito", fuera["aviso"])

    def test_respaldo(self):
        with patch.object(promesas, "MODELO", Path(servicio.DB).parent/"ausente"):
            self.assertIsNone(self.alta()["indice"])

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_grail(self):
        p = self.alta()
        self.cierre(p, aceptacion="2026-04-30")
        with closing(sqlite3.connect(servicio.DB)) as con:
            ruta = Path(servicio.DB).parent / "memoria"
            self.assertEqual(asyncio.run(proyector.procesar(con, ruta)), 3)
        eventos = self.app.req("memoria")["antecedentes"]
        self.assertEqual([x["promesa"]["id"] for x in eventos[:2]], [p["id"]]*2)
        self.assertEqual(eventos[0]["promesa"]["atraso"], 2)
        self.assertNotIn("privada", json.dumps(eventos))
