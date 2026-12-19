import json
import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import gateway
import servicio
import test_mvp


class Controller(TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.plan = dict(version=1, ensayo=1, partida=None, temas=["cierre"])

    def consulta(self, pregunta, proveedor="reglas", code=200):
        return self.app.req("controller", pregunta=pregunta, proveedor=proveedor, code=code)

    def test_solo_lectura(self):
        r = self.consulta("¿Cuál es la utilidad y la fecha de entrega?")
        self.assertIn("43.926.426", r["bloques"][0]["texto"])
        self.assertIn("2030-09-04", r["bloques"][0]["texto"])
        self.assertEqual(self.app.req("estado")["version"], 1)
        self.assertEqual(self.app.req("estado")["estado"]["decision"], None)
        self.consulta("Aprueba la decisión")
        self.assertEqual(self.app.req("estado")["version"], 1)

    def test_pregunta_del_dueno_sin_proveedor(self):
        with patch.object(gateway,"solicitar") as proveedor:
            r = self.consulta("¿Conviene pasar de 8 a 12 personas en P165? Calcula el beneficio neto y revisa riesgos.")
            proveedor.assert_not_called()
        self.assertEqual(r["origen"],"reglas")
        self.assertEqual([b["tema"] for b in r["bloques"]],["alternativas","decision"])
        self.assertIn("800.000",r["bloques"][0]["texto"])
        self.assertIn("Reposición de placa",r["bloques"][1]["texto"])

    def test_correccion(self):
        self.app.aplicar("04_ruta.xlsx")
        r = self.consulta("¿Conviene reforzar P165?")
        texto = r["bloques"][0]["texto"]
        self.assertIn("P040", texto)
        self.assertIn("no adelanta", texto)
        self.assertIn("2030-09-16", texto)
        self.assertNotIn("800.000", texto)
        self.assertIn("v2", r["bloques"][0]["fuente"])

    def test_limites(self):
        self.consulta("Precio de P999", code=422)
        self.consulta("P165 o P040", code=422)
        self.consulta("hola", code=422)
        self.consulta("x"*501, code=422)
        self.assertIn("pendiente", self.consulta("Memoria")["bloques"][0]["texto"])

    def test_rechaza_respuestas_no_fundamentadas(self):
        for cambios in (dict(version=2), dict(ensayo=2), dict(partida="P040"),
                        dict(utilidad=900000000), dict(fecha="2030-08-31"),
                        dict(temas=["aprobar"]), dict(temas=["memoria"]),
                        dict(fuente="inventada"), dict(version=True), dict(temas=[])):
            with self.subTest(cambios=cambios), patch.object(
                    gateway, "solicitar", return_value={**self.plan, **cambios}):
                r = self.consulta("Utilidad", "modelo")
                self.assertEqual(r["origen"], "reglas")
                self.assertIn("descartó", r["aviso"])
                self.assertIn("43.926.426", r["bloques"][0]["texto"])

    def test_version_cambia_durante_inferencia(self):
        def cambiar(*args):
            self.app.accion("dotacion", personas=12)
            return self.plan
        with patch.object(gateway, "solicitar", side_effect=cambiar):
            self.consulta("Utilidad", "modelo", code=409)

    def test_proveedor_ausente(self):
        with patch.object(gateway, "solicitar", side_effect=gateway.NoDisponible):
            r = self.consulta("Utilidad", "ausente")
            self.assertEqual(r["origen"], "reglas")
            self.assertIn("no disponible", r["aviso"])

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
            res.read.return_value = json.dumps({"choices":[{"message":{"content":json.dumps(self.plan)}}]}).encode()
            r = self.consulta("Utilidad", "uno")
            self.assertEqual(r["origen"], "uno")
            metodo, url, cuerpo, headers = conexion.request.call_args.args
            self.assertEqual((metodo, url), ("POST", "/v1/chat/completions"))
            self.assertEqual(headers["Authorization"], "Bearer privado")
            self.assertNotIn(b"43926426", cuerpo)
            self.assertNotIn(b"privado", cuerpo)
            self.assertEqual(json.loads(cuerpo)["thinking"], {"type":"disabled"})
            res.status = 302
            self.assertEqual(self.consulta("Utilidad", "uno")["origen"], "reglas")
            self.assertEqual(conexion.request.call_count, 2)

    def test_sin_http_remoto(self):
        ruta = Path(servicio.DB).parent / "gateway.json"
        ruta.write_text('{"uno":{"modelo":"demo","base":"http://example.org/v1"}}')
        with patch.object(gateway, "CONFIG", ruta):
            self.assertEqual(gateway.opciones(), [])
            self.assertEqual(self.consulta("Utilidad", "uno")["origen"], "reglas")

    def test_escenarios_y_memoria(self):
        inicial = self.consulta("¿Conviene reforzar P165?")
        self.assertIn("$800.000", inicial["bloques"][0]["texto"])
        self.app.aplicar("06_recuperar.xlsx")
        self.app.accion("dotacion", personas=12)
        texto = self.consulta("Dotación")["bloques"][0]["texto"]
        self.assertIn("A1 (8 personas)", texto)
        self.assertNotIn("$800.000", texto)
        with patch("memoria.consultar", return_value=dict(version=3, ensayo=42,
                   pendientes=0, antecedentes=[])):
            r = self.consulta("Memoria")
            self.assertIn("inconsistente", r["bloques"][0]["texto"])

    def test_promesa_privada(self):
        self.app.accion("prometer", partida="P165", necesidad="2030-04-16", meta="2030-04-28",
                        equipo_plan=8, equipo_confirmado=8, rendimiento_previo=0.12,
                        presupuesto_clp=6500000, responsable="dato-privado", rol="Terreno",
                        evidencia="archivo-privado", pedido_confirmado=True, bloqueo=False)
        r = self.consulta("Promesas de P165")
        self.assertIn("2030-04-28", r["bloques"][0]["texto"])
        self.assertNotIn("privado", str(r))
        self.assertNotIn("2030-04-28", str(self.consulta("Promesas de P040")))
