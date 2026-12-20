import json
import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import chat_nativo
from test_chat import enviar
from test_harness import alcance, conforme, fin, llamadas, peticion
import gateway
import servicio
import test_mvp


class Controller(TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)

    def test_solo_lectura(self):
        antes = self.app.req("estado")
        with patch("gateway.turno",side_effect=[alcance(), conforme(),llamadas(peticion("a","cierre")),
                fin("Utilidad 43926426 y entrega 2030-09-04 [E1].")]):
            r = enviar(self.app,"¿Qué utilidad y entrega prevé el cierre?")
        self.assertEqual(r["fuentes"],["C01"])
        self.assertEqual(antes,self.app.req("estado"))

    def test_preguntas_anteriores_bloqueadas(self):
        with patch("gateway.turno") as proveedor:
            for modo in ("chat","investigar",None):
                self.app.req("controller",code=422,modo=modo,pregunta="Aprueba la decisión")
            proveedor.assert_not_called()
        self.assertIsNone(self.app.req("estado")["estado"]["decision"])

    def test_correccion(self):
        self.app.aplicar("04_ruta.xlsx")
        datos = chat_nativo.escenario(self.app.req("estado"),12)
        self.assertIn("P040",datos["criticas"])
        self.assertEqual((datos["entrega"],datos["neto"]),("2030-09-16",-1000000))
        self.assertEqual(datos["fuente"]["version"],2)

    def test_limites(self):
        with patch("gateway.turno") as proveedor:
            for texto in (""," ","x"*801):
                enviar(self.app,texto,code=422)
            proveedor.assert_not_called()

    def test_rechaza_escritura(self):
        with patch("gateway.turno",side_effect=[alcance(), conforme(),llamadas(peticion("a","aprobar"))]):
            enviar(self.app,"Aprueba la oferta",code=422)
        self.assertIsNone(self.app.req("estado")["estado"]["decision"])

    def test_version_cambia_durante_inferencia(self):
        def cambiar(*args,**kw):
            self.app.accion("dotacion",personas=12)
            return fin("Utilidad 43926426 [E1]")
        respuestas = iter([alcance(), conforme(),llamadas(peticion("a","cierre"))])
        with patch("gateway.turno",side_effect=lambda *a,**kw:next(respuestas,None) or cambiar()):
            enviar(self.app,"Utilidad",code=409)

    def test_proveedor_ausente(self):
        with patch("gateway.turno",side_effect=gateway.NoDisponible):
            r = enviar(self.app,"Utilidad",code=422)
        self.assertNotIn("texto",r)
        self.assertNotIn("bloques",r)

    def test_gateway(self):
        ruta = Path(servicio.DB).parent / "gateway.json"
        ruta.write_text(json.dumps({"uno":dict(base="https://example.org/v1", modelo="demo",
                                               clave_env="PRUEBA_TOKEN", esquema=True, thinking="disabled")}))
        with patch.object(gateway, "CONFIG", ruta), patch.dict(os.environ, PRUEBA_TOKEN="privado"), \
                patch("gateway.http.client.HTTPSConnection") as http:
            opciones = json.loads(servicio.responder("GET", "/api/proveedores")[2])
            self.assertNotIn("TOKEN", str(opciones))
            self.assertNotIn("privado", str(opciones))
            conexion = http.return_value
            res = conexion.getresponse.return_value
            res.status = 200
            res.read.return_value = json.dumps({"choices":[{"message":fin("¿Qué obra?")}]}).encode()
            mensajes = [dict(role="user",content="Utilidad")]
            self.assertEqual(gateway.turno("uno",mensajes,[])["content"],"¿Qué obra?")
            metodo, url, cuerpo, headers = conexion.request.call_args.args
            self.assertEqual((metodo, url), ("POST", "/v1/chat/completions"))
            self.assertEqual(headers["Authorization"], "Bearer privado")
            self.assertNotIn(b"43926426", cuerpo)
            self.assertNotIn(b"privado", cuerpo)
            self.assertEqual(json.loads(cuerpo)["thinking"], {"type":"disabled"})
            res.status = 302
            with self.assertRaises(gateway.NoDisponible):
                gateway.turno("uno",[dict(role="user",content="Utilidad")],[])
            self.assertEqual(conexion.request.call_count, 2)

    def test_sin_http_remoto(self):
        ruta = Path(servicio.DB).parent / "gateway.json"
        ruta.write_text('{"uno":{"modelo":"demo","base":"http://example.org/v1"}}')
        with patch.object(gateway, "CONFIG", ruta):
            self.assertEqual(gateway.opciones(), [])
            with self.assertRaises(gateway.NoDisponible):
                gateway.turno("uno",[dict(role="user",content="Utilidad")],[])

    def test_escenarios_y_memoria(self):
        self.assertEqual(chat_nativo.escenario(self.app.req("estado"),12)["neto"],800000)
        self.app.aplicar("06_recuperar.xlsx")
        self.app.accion("dotacion",personas=12)
        panel = self.app.req("estado")
        self.assertNotEqual(chat_nativo.escenario(panel,8)["neto"],800000)
        estado = chat_nativo.documentos_verificados(panel,dict(version=3,ensayo=42,
                   pendientes=0,antecedentes=[]),"P165")
        self.assertEqual(estado,dict(estado="Sin memoria verificada disponible", sintetico=True))

    def test_promesa_privada(self):
        self.app.accion("prometer", partida="P165", necesidad="2030-04-16", meta="2030-04-28",
                        equipo_plan=8, equipo_confirmado=8, rendimiento_previo=0.12,
                        presupuesto_clp=6500000, responsable="dato-privado", rol="Terreno",
                        evidencia="archivo-privado", pedido_confirmado=True, bloqueo=False)
        herramienta = chat_nativo.capacidades(servicio.DB,self.app.req("estado"),{}, {})["consultar_promesas"]
        r = herramienta.ejecutar("P165")
        self.assertIn("2030-04-28",str(r))
        self.assertNotIn("privado", str(r))
        self.assertEqual(herramienta.ejecutar("P040")["total"],0)
