from contextlib import closing
import unittest

import gestion
import grail_obras
import test_muestras_obra


class Abastecimiento(unittest.TestCase):
    def setUp(self):
        self.t = test_muestras_obra.Muestras()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.a = dict(material="Material privado", necesidad="2026-01-19", pedido_confirmado=True)
        self.b = dict(meta="2026-02-03", responsable="Terreno", evidencia="Plan semanal")

    def iniciar(self):
        self.t.cargar(1)
        v = self.t.escribir("promesa", **self.b, abastecimiento=self.a)
        self.h = dict(promesa=v["abierta"]["id"], folio="Parte privado", fecha_hito="2026-01-15")
        self.t.escribir("suministro", 422, **self.h, hito="despacho")
        self.t.cargar(2)

    def test_hitos(self):
        self.iniciar()
        for hito in ("despacho", "recepcion_parcial"):
            v = self.t.escribir("suministro", **self.h, hito=hito)
            self.assertIsNone(v["indice"]["abastecimiento"][0]["cumple"])
            self.assertIn("pendiente de acreditar", v["gemelos"]["bodega"])
            self.t.escribir("suministro", 422, **self.h, hito=hito)
        cierre = dict(self.h, hito="disponible", total=True, fecha_hito="2026-01-20")
        for cambio in (dict(total=1), dict(folio=""), dict(promesa=999),
                       dict(fecha_hito="2026-01-14"), dict(fecha_hito="2026-01-21")):
            self.t.escribir("suministro", 422, **dict(cierre, **cambio))
        v = self.t.escribir("suministro", **cierre)
        self.t.escribir("suministro", 422, **cierre)
        self.assertFalse(self.t.ver()["indice"]["abastecimiento"][0]["cumple"])
        self.assertIn("atraso de 1 día", v["gemelos"]["bodega"])
        self.assertNotIn("privado", str(v["gemelos"]))
        with closing(gestion.conectar()) as con:
            obs = [grail_obras.observacion(r) for r in con.execute(
                "SELECT * FROM memoria_obra WHERE tipo IN ('promesa','suministro') ORDER BY id")]
            self.assertNotIn("privado", str(obs))
            self.assertNotIn("VERIFICA", str(obs[:-1]))
            self.assertIn("VERIFICA", str(obs[-1]))

    def test_directo_y_permisos(self):
        self.iniciar()
        h = dict(self.h, hito="disponible", fecha_hito=self.a["necesidad"], total=True)
        v = self.t.escribir("suministro", **h)
        self.assertTrue(v["indice"]["abastecimiento"][0]["cumple"])
        u = dict(nombre="Visita", usuario="lector", clave="clave de prueba", activa=True, rol="lector", obras=[1])
        self.t.api("usuario", u)
        self.t.api("entrar", u)
        self.t.escribir("suministro", 403, **h)

    def test_emision(self):
        self.t.escribir("promesa", 422, **self.b, abastecimiento=self.a)
        self.t.cargar(1)
        for cambio in (dict(material=""), dict(necesidad="2026-01-13"),
                       dict(necesidad="2026-02-04"), dict(pedido_confirmado=1)):
            self.t.escribir("promesa", 422, **self.b, abastecimiento=dict(self.a, **cambio))
