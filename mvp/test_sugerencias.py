import unittest
from unittest.mock import patch
from test_chat import enviar
from test_harness import alcance, conforme, fin, llamadas, peticion

import sugerencias
import test_gestion
import test_mvp
from test_semanal import CORTES


class Sugerencias(unittest.TestCase):
    def preparar(self, app):
        app.setUp()
        self.addCleanup(app.doCleanups)
        return app

    def test_rectificacion_del_cierre(self):
        app = self.preparar(test_mvp.Pruebas())
        for version, partida in [(1, "P165"), (2, "P040")]:
            preguntas = app.req("estado")["sugerencias"]
            self.assertIn(partida, preguntas[0])
            self.assertEqual(len(set(preguntas)), len(preguntas))
            self.assertLessEqual(len(preguntas), 3)
            for q in preguntas:
                with patch("gateway.turno",side_effect=[alcance(), conforme(),llamadas(peticion("a","cierre")),
                        fin("Revisar el cierre [E1].")]) as proveedor:
                    r = enviar(app,q)
                    self.assertEqual(proveedor.call_args.args[1][1]["content"],q)
                    self.assertEqual(r["version"], version)
                    self.assertEqual(r["fuentes"],["C01"])
            if version == 1:
                self.assertIn("personas", str(preguntas))
                app.aplicar("04_ruta.xlsx")
                enviar(app,preguntas[0],code=409,version=1)
            else:
                self.assertNotIn("P165", str(preguntas))
                self.assertIn("supera el costo", str(preguntas))

    def test_cambio_de_ruta_y_revision_obsoleta(self):
        api = self.preparar(test_gestion.Gestion()).api
        oid = api("semanal", dict(accion="crear", escenario="ruta"))["id"]
        for n, codigo in enumerate(["EST", "ELE"], 1):
            csv = (CORTES/f"ruta-{n:02}.example.csv").read_text(encoding="utf-8")
            api("semanal", dict(accion="cargar", id=oid, revision=n, semana=n, csv=csv))
            if n == 2:
                api("agentes", consulta, 409)
            b = dict(accion="ver", id=oid, revision=n+1, partida=codigo)
            vista = api("agentes", b)
            preguntas = vista["sugerencias"]
            self.assertIn("atraso", preguntas[0])
            self.assertTrue(all(codigo in q for q in preguntas))
            self.assertEqual(len(set(preguntas)), len(preguntas))
            self.assertLessEqual(len(preguntas), 3)
            for q in preguntas:
                consulta = dict(b, accion="chat", pregunta=q, cursor=vista["cursor"])
                consulta.update(proveedor="deepseek", consentimiento=True)
                with patch("gateway.opciones",return_value=[dict(id="deepseek")]), patch(
                        "gateway.turno",side_effect=[alcance(fuente="consultar_direccion"), conforme(), llamadas(peticion("a","consultar_direccion",partida=codigo)),
                                                    fin("Revisa la programación [E1].")]):
                    respuesta = api("agentes", consulta)
                self.assertEqual(respuesta["corte"], vista["corte"])
                turno = respuesta["chat"][-1]
                self.assertEqual(turno["revision"], n+1)
                self.assertEqual(turno["pregunta"], q)
                self.assertTrue(turno["pasos"])

    def test_aislamiento_y_datos_parciales(self):
        self.assertEqual(sugerencias.cierre({"partidas":[]}, {}, {}, []), [])
        api = self.preparar(test_gestion.Gestion()).api
        for oid, codigo in enumerate(["MURO", "TECHO"], 1):
            fila = dict(test_gestion.proyecto()["partidas"][0], codigo=codigo)
            proyecto = dict(test_gestion.proyecto(), nombre=codigo, partidas=[fila])
            api("obra", dict(accion="guardar", obra=proyecto))
            b = dict(accion="ver", id=oid, revision=1, partida=codigo)
            preguntas = api("agentes", b)["sugerencias"]
            self.assertTrue(0 < len(preguntas) < 3)
            self.assertTrue(all(codigo in q for q in preguntas))
            self.assertNotIn("P165", str(preguntas))
        u = dict(nombre="Visita", usuario="visita", clave="pruebas lector",
                 rol="lector", activa=True, obras=[1])
        api("usuario", u)
        api("entrar", u)
        api("agentes", b, 403)
        api("agentes", dict(b, id=1, partida="MURO", accion="chat", pregunta="¿Avance?"), 403)
