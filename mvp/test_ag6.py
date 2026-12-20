import json
import unittest
from unittest.mock import patch

import agente_obra_nativo as nativo
import chat_nativo
import gateway
import gestion
import test_gestion
import test_harness
import test_mvp


class Obra(unittest.TestCase):
    def setUp(self):
        self.app = test_gestion.Gestion()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.app.api("obra", dict(accion="guardar", obra=test_gestion.proyecto()))
        self.sid = gestion.sesion(self.app.cookie)
        self.catalogo, self.vigente = nativo.capacidades(self.sid, 1, 1)

    def test_ruta(self):
        simular = self.catalogo["simular_programa"].ejecutar
        antes = self.catalogo["cierre"].ejecutar()
        r = simular("B", 4)
        self.assertEqual(r["simulacion"]["criticas"], ["B", "C"])
        self.assertEqual(r["variacion_utilidad_clp"], 0)
        self.assertEqual(r, simular("B", 4))
        self.assertEqual(simular("B", 4, 80)["variacion_utilidad_clp"], -10)
        self.assertEqual(antes, self.catalogo["cierre"].ejecutar())
        with self.assertRaises(ValueError):
            simular("P165", 5)
        self.assertNotIn("simular_dotacion", self.catalogo)
        self.assertFalse(self.app.db.exists())

    def test_gemelos(self):
        for rol in nativo.ROLES:
            datos = self.catalogo["consultar_"+rol].ejecutar(partida="A")
            self.assertEqual(datos["unidad"], "un")
            self.assertEqual(datos["fuente"]["obra"], 1)
        for d in nativo.DIMENSIONES:
            self.assertIsNone(self.catalogo["consultar_indice"].ejecutar("A", d)["indice"])
        self.app.api("salir", {})
        with self.assertRaises(gestion.Acceso):
            self.vigente()

    def test_permiso_por_proyecto(self):
        editor = dict(usuario="editor",nombre="Editor",rol="editor",clave="solo para el ensayo",
                      activa=True,obras=[])
        self.app.api("usuario", editor)
        self.app.api("entrar", editor)
        with self.assertRaises(gestion.Acceso):
            nativo.capacidades(gestion.sesion(self.app.cookie), 1, 1)

    def test_api(self):
        def enviar(**kw):
            datos = dict(id=1, revision=1, pregunta="¿Cuánto cuesta?", consentimiento=True)
            datos.update(kw)
            return gestion.atender("POST","/api/gestion/chat/eventos",json.dumps(datos).encode(),self.app.cookie)
        self.assertEqual(enviar(consentimiento=False)[0],422)
        self.assertEqual(enviar(revision=2)[0],409)
        with patch.object(gateway,"turno",side_effect=[
                test_harness.alcance(), test_harness.conforme(),
                test_harness.llamadas(test_harness.peticion("a","cierre")),
                test_harness.fin("Costo de 315 CLP [E1]")]):
            eventos = [json.loads(linea) for linea in enviar()[2]]
        self.assertEqual(eventos[-1]["tipo"],"resultado")
        self.assertFalse(self.app.db.exists())


class Demo(unittest.TestCase):
    def test_cotizaciones(self):
        app = test_mvp.Pruebas()
        app.setUp()
        self.addCleanup(app.doCleanups)
        panel = app.req("estado")
        catalogo = chat_nativo.capacidades(None, panel, {}, {})
        simular = catalogo["simular_dotacion"].ejecutar
        r = simular(personas=10, alza_materiales=15)
        self.assertTrue(r["sintetico"])
        self.assertTrue(catalogo["cierre"].ejecutar()["sintetico"])
        self.assertTrue(catalogo["consultar_promesas"].ejecutar("P165")["sintetico"])
        self.assertIsNone(r["utilidad"])
        self.assertIsNone(r["neto"])
        self.assertFalse(r["tiene_cotizacion"])
        self.assertNotIn("cotizacion_disponible", r)
        self.assertEqual(r["ahorro_extension"],900000)
        self.assertEqual(simular(personas=12, alza_materiales=15)["utilidad"],13578961)
        self.assertEqual(r["ruta"][-1],"RECEP")
        panel["promesas"] = [dict(partida="P165",resultado=None,modelo="demo",indice=76,
                                  responsable="reservado",version_emision=1)]
        datos = catalogo["consultar_indice"].ejecutar("P165")
        self.assertTrue(datos["sintetico"])
        self.assertEqual(datos["indice"],76)
        self.assertNotIn("reservado", str(datos))
