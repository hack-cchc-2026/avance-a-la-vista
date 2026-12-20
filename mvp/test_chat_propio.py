"""Chat de una obra propia sobre SQLite efímero. El proveedor es simulado."""
import json
import unittest
from unittest.mock import patch

import gestion
import test_agentes_obra
from test_harness import alcance, conforme, fin, llamadas, peticion


class ChatPropio(unittest.TestCase):
    def setUp(self):
        self.app = test_agentes_obra.Agentes()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.perfil = dict(modelo="simulado", externo=False)
        self.enterContext(patch("gateway.opciones", return_value=[dict(id="ensayo", **self.perfil)]))
        self.b = dict(self.app.base, accion="chat", cursor=self.app.ver()["cursor"], cuenta_activa=1,
                      consentimiento=True, proveedor="ensayo", perfil=self.perfil, compartir_texto=False,
                      pregunta="¿Cuánto cuesta la obra?")

    def enviar(self, estado=200, **cambios):
        cuerpo = json.dumps(dict(self.b, **cambios)).encode()
        respuesta, tipo, flujo, _, _ = gestion.atender(
            "POST", "/api/gestion/chat/eventos", cuerpo, self.app.app.cookie)
        self.assertEqual(respuesta, estado)
        if respuesta == 200:
            self.assertIn("application/x-ndjson", tipo)
            self.addCleanup(flujo.close)
            return flujo

    @staticmethod
    def respuestas():
        return [alcance(), conforme(), llamadas(peticion("a", "cierre")), fin("Costo de 315 CLP [E1]")]

    def test_transmite_antes_del_resultado_y_guarda_como_el_controller(self):
        with patch("gateway.turno", side_effect=self.respuestas()) as proveedor:
            flujo = self.enviar()
            inicio = json.loads(next(flujo))
            self.assertEqual(inicio["tipo"], "consulta")
            proveedor.assert_not_called()
            self.assertFalse(self.app.ver()["chat"])
            eventos = [inicio, *(json.loads(linea) for linea in flujo)]
        for e in eventos:
            for k in ("cuenta_activa", "partida", "revision", "cursor"):
                self.assertEqual(e[k], self.b[k])
            self.assertEqual(e["obra"], 1)
        self.assertIn("herramienta", [e["tipo"] for e in eventos])
        for paso in eventos[:-1]:
            self.assertLessEqual(set(paso), {"cuenta_activa","obra","revision","partida","cursor","tipo","ms","codigo"})
        self.assertEqual(eventos[-1]["tipo"], "resultado")
        chat = eventos[-1]["chat"]
        self.assertEqual(chat, self.app.ver()["chat"])
        self.assertEqual(len(chat), 1)
        self.assertEqual(chat[0]["referencias"], ["E1"])
        self.assertIn("315", chat[0]["conclusion"])
        self.assertFalse(self.app.ver(partida="B")["chat"])
        self.assertFalse(self.app.ver(id=2)["chat"])
        self.assertFalse(self.app.app.db.exists())

    def test_valida_antes_de_iniciar(self):
        with patch("gateway.turno") as proveedor:
            self.enviar(403, cuenta_activa=2)
            self.enviar(422, consentimiento=False)
            self.enviar(409, proveedor="ausente")
            self.enviar(422, perfil=None)
            self.enviar(409, perfil=dict(modelo="otro", externo=False))
            self.enviar(409, perfil=dict(modelo="simulado", externo=True))
            self.enviar(422, accion="acta")
            self.enviar(422, historial=[])
            self.enviar(409, cursor=0)
            self.enviar(409, revision=2)
            lector = dict(usuario="prueba", nombre="Lector", rol="lector", clave="solo para pruebas",
                          activa=True, obras=[1])
            self.app.api("usuario", lector)
            self.app.api("entrar", lector)
            self.enviar(403, cuenta_activa=2)
            proveedor.assert_not_called()

    def test_cambio_a_proveedor_externo_entre_la_autorizacion_y_el_envio(self):
        flujo = self.enviar()
        self.assertEqual(json.loads(next(flujo))["tipo"], "consulta")
        externo = dict(ensayo=dict(base="https://externo.invalid/v1", modelo="simulado"))
        with patch("gateway.configuracion", return_value=externo), patch("gateway._enviar") as envio:
            ultimo = json.loads(list(flujo)[-1])
            self.assertEqual((ultimo["tipo"], ultimo["codigo"]), ("error", 409))
            envio.assert_not_called()
        self.assertFalse(self.app.ver()["chat"])

    def test_memoria_y_sesion_cambiadas_durante_la_consulta(self):
        with patch("gateway.turno", side_effect=self.respuestas() * 2):
            for codigo in (409,401):
                flujo = self.enviar(cursor=self.app.ver()["cursor"])
                next(flujo)
                if codigo == 409:
                    self.app.acta(8)
                else:
                    self.app.api("salir", {})
                ultimo = json.loads(list(flujo)[-1])
                self.assertEqual((ultimo["tipo"],ultimo["codigo"]), ("error",codigo))
                self.assertNotIn("chat",ultimo)
        self.app.api("entrar", self.app.app.alta)
        self.assertFalse(self.app.ver()["chat"])

    def test_cookie_de_otra_cuenta_con_acceso_a_la_misma_obra(self):
        self.app.preguntar("Consulta privada de la primera cuenta")
        vista = self.app.ver(cuenta_activa=1)
        self.assertEqual(len(vista["chat"]), 1)
        otra = dict(usuario="visita", nombre="Otra cuenta", rol="lector", clave="solo para pruebas",
                    activa=True, obras=[1])
        self.app.api("usuario", otra)
        self.app.api("entrar", otra)
        self.app.api("agentes", dict(self.app.base, cuenta_activa=1), 403)
        self.assertFalse(self.app.ver(cuenta_activa=2)["chat"])
        self.app.api("entrar", self.app.app.alta)
        self.app.api("agentes", dict(self.app.base, cuenta_activa=2), 403)
        self.app.escribir("preferencia", 403, cuenta_activa=2, formato="breve")
        self.assertIsNone(self.app.ver(cuenta_activa=1)["preferencia"])

    def test_interrupcion_no_expone_detalles_ni_inserta_una_respuesta(self):
        with patch("gateway.turno", side_effect=RuntimeError("detalle confidencial")) as proveedor:
            flujo = self.enviar()
            next(flujo)
            flujo.close()
            proveedor.assert_not_called()
            ultimo = json.loads(list(self.enviar())[-1])
            self.assertEqual((ultimo["tipo"],ultimo["codigo"]), ("error",500))
            self.assertNotIn("confidencial", str(ultimo))
        self.assertFalse(self.app.ver()["chat"])
