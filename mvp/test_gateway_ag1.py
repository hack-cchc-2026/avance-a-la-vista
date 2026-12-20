"""Contrato nativo del gateway con transporte simulado, sin red ni credenciales reales."""
import json
import unittest
from unittest.mock import patch

import gateway


def llamada(id="call_1", nombre="consultar", argumentos='{"codigo":"P040"}'):
    return dict(type="function", id=id, function=dict(name=nombre, arguments=argumentos))


def asistente(*llamadas):
    return dict(role="assistant", content=None, tool_calls=list(llamadas))


def dato(id="call_1"):
    return dict(role="tool", tool_call_id=id, content='{"pendiente": 585}')


class Turno(unittest.TestCase):
    def setUp(self):
        self.perfil = dict(base="http://127.0.0.1:8317/v1", modelo="modelo-prueba",
                           json=True, esquema=True, clave_env="CLAVE_PRUEBA", timeout=15)
        self.http = self.enterContext(patch("gateway.http.client.HTTPConnection"))
        self.enterContext(patch("gateway.archivo", return_value={}))
        self.enterContext(patch("perfil_ia.leer", return_value=(1, self.perfil)))
        self.enterContext(patch("perfil_ia.clave", return_value="credencial-privada"))
        self.conexion = self.http.return_value
        self.res = self.conexion.getresponse.return_value
        self.res.status = 200
        self.historial = [dict(role="system", content="Consulta la obra."),
                          dict(role="user", content="¿Qué quedó pendiente?")]
        self.tools = [dict(type="function", function=dict(
            name="consultar", description="Lee una partida", parameters={"type":"object"}))]
        self.registro = []

    def responder(self, mensaje, fin="stop", **extra):
        self.res.read.return_value = json.dumps(dict(choices=[
            dict(message=mensaje, finish_reason=fin)], **extra)).encode()

    def turno(self, **kwargs):
        return gateway.turno("deepseek", self.historial, self.tools, registro=self.registro, **kwargs)

    def test_multiples_llamadas_y_sintesis(self):
        propuesta = asistente(llamada(), llamada("call_2", argumentos='{"codigo":"P160"}'))
        self.responder(dict(propuesta, reasoning_content="privado"), "tool_calls",
                       usage={"total_tokens":132}, model="modelo-devuelto", id="turno-22")
        self.assertEqual(self.turno(timeout=1.25), propuesta)
        self.http.assert_called_once_with(host="127.0.0.1", port=8317, timeout=1.25)
        metodo, ruta, cuerpo, headers = self.conexion.request.call_args.args
        self.assertEqual((metodo,ruta), ("POST","/v1/chat/completions"))
        self.assertEqual(headers["Authorization"], "Bearer credencial-privada")
        request = json.loads(cuerpo)
        self.assertEqual(request["tools"], self.tools)
        self.assertNotIn("response_format", request)
        self.assertEqual(request["tool_choice"], "auto")
        self.assertEqual(self.registro, [dict(modelo="modelo-devuelto", tokens=132,id="turno-22")])
        self.historial.extend([propuesta, dato("call_2"), dato()])
        self.responder(asistente(llamada("call_3")), "tool_calls")
        self.historial.extend([self.turno(), dato("call_3")])
        self.tools = []
        salida = dict(role="assistant", content="Quedan 585 pernos según el acta.")
        self.responder(salida)
        self.assertEqual(self.turno(), salida)
        enviado = json.loads(self.conexion.request.call_args.args[2])
        self.assertEqual(enviado["messages"], self.historial)
        self.assertNotIn("tools", enviado)
        self.assertNotIn("tool_choice", enviado)
        self.assertEqual(self.conexion.close.call_count, 3)

    def test_razonamiento_bajo_con_retorno_si_el_proveedor_no_lo_admite(self):
        self.enterContext(patch("gateway._sin_esfuerzo", set()))
        self.perfil["modelo"] = "gpt-6-luna"
        salida = dict(role="assistant", content="Quedan 585 pernos.")
        self.responder(salida)

        def enviados():
            return [json.loads(c.args[2]).get("reasoning_effort") for c in self.conexion.request.call_args_list]

        self.assertEqual(self.turno(), salida)
        self.assertEqual(enviados(), ["low"])
        self.conexion.request.reset_mock()
        ok = self.res
        self.conexion.getresponse.side_effect = [type("R", (), {"status": 400})(), ok, ok]
        self.assertEqual(self.turno(), salida)
        self.assertEqual(self.turno(), salida)
        self.assertEqual(enviados(), ["low", None, None])

    def test_rechaza_llamadas_invalidas_y_salida_truncada(self):
        for mensaje in (asistente(llamada("a"),llamada("a")), asistente(llamada("")),
                        asistente(llamada(nombre="no_autorizada")),
                        asistente(llamada(argumentos="[]")), asistente(llamada(argumentos={})),
                        asistente(llamada(argumentos='{"a":1,"a":2}')),
                        asistente(llamada(argumentos='{"a":NaN}')),
                        asistente(llamada(argumentos=json.dumps({"k":"x"*17000}))),
                        dict(role="user",content="falso"), dict(role="assistant",content="  ")):
            with self.subTest(mensaje=str(mensaje)[:100]):
                self.responder(mensaje, "tool_calls" if "tool_calls" in mensaje else "stop")
                with self.assertRaises(gateway.NoDisponible):
                    self.turno()
        self.responder(dict(role="assistant",content="parcial"),"length")
        with self.assertRaises(gateway.NoDisponible):
            self.turno()
        self.historial.extend([asistente(llamada()),dato()])
        self.responder(asistente(llamada()), "tool_calls")
        with self.assertRaises(gateway.NoDisponible):
            self.turno()

    def test_finalizacion_ambigua_o_incompleta(self):
        texto = dict(role="assistant", content="Texto provisional")
        for mensaje, fin in ((texto, None), (texto, "tool_calls"),
                             (asistente(llamada()), "stop"), (asistente(llamada()), None)):
            with self.subTest(fin=fin, mensaje=mensaje):
                self.responder(mensaje, fin)
                with self.assertRaises(gateway.NoDisponible):
                    self.turno()
                self.assertEqual(self.registro[-1]["error"], "respuesta")
        opcion = dict(message=texto, finish_reason="stop")
        self.res.read.return_value = json.dumps(dict(choices=[opcion, opcion])).encode()
        with self.assertRaises(gateway.NoDisponible):
            self.turno()

    def test_no_acepta_identificadores_duplicados_en_json(self):
        self.responder(asistente(llamada()), "tool_calls")
        self.res.read.return_value = self.res.read.return_value.replace(
            b'"id": "call_1"', b'"id": "otra", "id": "call_1"')
        with self.assertRaises(gateway.NoDisponible):
            self.turno()

    def test_limites_de_turno_y_uso(self):
        self.responder(asistente(*(llamada(str(i)) for i in range(33))), "tool_calls")
        with self.assertRaises(gateway.NoDisponible):
            self.turno()
        self.responder(dict(role="assistant", content="Listo"), usage={"total_tokens": 2**31})
        self.turno()
        self.assertIsNone(self.registro[-1]["tokens"])
        with self.assertRaises(gateway.NoDisponible):
            gateway.turno("deepseek", self.historial[:1] * 257, self.tools)
        herramientas = [dict(type="function", function=dict(name=f"f{i}")) for i in range(129)]
        with self.assertRaises(gateway.NoDisponible):
            gateway.turno("deepseek", self.historial, herramientas)
        self.assertEqual(self.http.call_count, 2)

    def test_historial_y_catalogo_invalidos_no_salen_del_servidor(self):
        for registros in ([dato()], [asistente(llamada())], [asistente(llamada()), dato("otra")],
                          [asistente(llamada()), dato(), dato()],
                          [dict(role="user",content="x"*524289)]):
            with self.assertRaises(gateway.NoDisponible):
                gateway.turno("deepseek",self.historial + registros,self.tools)
        for timeout in (0, float("nan"), True):
            with self.assertRaises(gateway.NoDisponible):
                self.turno(timeout=timeout)
        self.tools *= 2
        with self.assertRaises(gateway.NoDisponible):
            self.turno()
        self.http.assert_not_called()

    def test_privacidad_y_errores(self):
        self.responder(dict(role="assistant",content="Respuesta"), id="credencial-privada",
                       model="credencial-privada",usage={"total_tokens":"texto"})
        self.turno()
        self.assertEqual(self.registro,[dict(id=None,modelo="modelo-prueba",tokens=None)])
        self.res.status = 302
        with self.assertRaises(gateway.NoDisponible):
            self.turno()
        self.res.status = 200
        self.res.read.return_value = b" " * 65537
        with self.assertRaises(gateway.NoDisponible):
            self.turno()
        self.conexion.request.side_effect = TimeoutError("credencial-privada")
        with self.assertRaises(gateway.NoDisponible) as fallo:
            self.turno()
        self.assertNotIn("credencial-privada", str(fallo.exception))
        self.assertEqual(self.conexion.close.call_count,4)
        self.assertEqual([r.get("error") for r in self.registro], [None] + ["transporte"]*3)
        self.assertNotIn("credencial-privada",str(self.registro))

    def test_perfil_deshabilitado(self):
        with patch.object(gateway,"HABILITADO",False), self.assertRaises(gateway.NoDisponible):
            self.turno()
        with patch("perfil_ia.clave",return_value=""), self.assertRaises(gateway.NoDisponible):
            self.turno()
        self.http.assert_not_called()
