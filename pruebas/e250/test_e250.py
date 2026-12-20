"""Lotes interrumpidos, lectura de fuentes y chat en SQLite/GRAIL temporal, sin red."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import nullcontext, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mvp"))

import escenario
import gateway
import harness
import lote
import medir
from test_gestion import proyecto
from test_harness import alcance, conforme, fin, llamadas, peticion

PERFIL = {"modelo": "prueba", "base": "http://127.0.0.1/v1"}
SECRETO = "ficticio-de-prueba"


class Diario(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.get = self.enterContext(patch.object(gateway, "modelos", return_value=["prueba"]))
        self.post = self.enterContext(patch.object(gateway, "_enviar", return_value={}))
        self.espera = self.enterContext(patch.object(lote.time, "sleep"))
        self.casos = [escenario.Caso("DEMO-03-P04", n, "¿Pregunta privada?") for n in range(3)]
        self.datos = {("DEMO-03", n): None for n in range(3)}
        self.manifiesto = {"cantidad": 3, "modelo": "prueba"}
        self.preparar = self.enterContext(patch.object(escenario, "preparar"))
        self.preparar.side_effect = lambda _: nullcontext(self.consultar)

    def consultar(self, pregunta):
        gateway._enviar()
        return {"aclaracion": False}

    def ejecutar(self, reanudar=False, limite=10):
        with lote.abrir(self.raiz, self.manifiesto, reanudar) as db:
            serie = lote.Serie(db, PERFIL, SECRETO, limite, lambda _: None)
            serie.ejecutar(self.casos, self.datos)
        return lote.informe(self.raiz)

    def test_caida_y_limite_pausan_sin_reenviar_y_reanuda_por_fase(self):
        self.post.side_effect = [
            {},
            gateway.InterrupcionProveedor(SECRETO),
            gateway.LimiteProveedor(SECRETO),
        ]
        with self.assertRaises(lote.Pausa):
            self.ejecutar()
        self.assertEqual(self.post.call_count, 3)
        actual = lote.informe(self.raiz)
        self.assertEqual(actual["pendientes"], 2)
        self.assertEqual(actual["ultimo_estado_proveedor"], "limite_proveedor")
        self.assertEqual([f["causa"] for f in actual["intentos"]], [None, "caida", "limite_proveedor"])
        self.assertNotIn(SECRETO, json.dumps(actual))
        self.assertNotIn("privada", json.dumps(actual))
        self.post.side_effect = None
        final = self.ejecutar(True)
        self.assertEqual(final["intentos"][:3], actual["intentos"])
        self.assertEqual([(f["fase"], f["intento"]) for f in final["intentos"][3:]], [(1, 2), (2, 2)])
        self.assertEqual(final["pendientes"], 0)
        self.assertEqual(final["ultimo_estado_proveedor"], "respondio")
        self.assertEqual(self.ejecutar(True), final)
        self.assertEqual(self.post.call_count, 5)

    def test_respuesta_ilegible_no_se_confunde_con_plan(self):
        self.post.side_effect = ValueError(SECRETO)
        with self.assertRaises(lote.Pausa):
            self.ejecutar()
        self.assertEqual(self.post.call_count, 1)
        informe = lote.informe(self.raiz)
        self.assertNotIn(SECRETO, json.dumps(informe))
        self.assertEqual(informe["ultimo_estado_proveedor"], "respuesta_invalida")

    def test_dos_rechazos_no_envian_el_tercero(self):
        self.post.side_effect = gateway.LimiteProveedor()
        with self.assertRaises(lote.Pausa):
            self.ejecutar()
        self.assertEqual(self.post.call_count, 2)
        self.espera.assert_called_once_with(5)
        self.assertEqual(lote.informe(self.raiz)["pendientes"], 3)

    def test_reintento_solo_get_y_espera_separada(self):
        self.get.side_effect = [gateway.InterrupcionProveedor(), ["prueba"]]
        with patch.object(lote.time, "monotonic", side_effect=[0, 5, 5, 6, 6, 7, 7, 10, 10, 11, 11, 13]):
            r = self.ejecutar()
        self.assertEqual(self.get.call_count, 2)
        self.assertEqual(r["intentos"][0]["comprobaciones"], ["caida", "disponible"])
        self.assertEqual((r["espera_ms"], r["mediana_ms"], r["p95_ms"]), (7000, 2000, 3000))

    def test_rechazo_permanente_o_catalogo_caido_no_envia_post(self):
        self.get.side_effect = [
            gateway.RechazoProveedor(),
            gateway.LimiteProveedor(),
            gateway.InterrupcionProveedor(),
        ]
        with self.assertRaises(lote.Pausa):
            self.ejecutar()
        self.espera.assert_not_called()
        with self.assertRaises(lote.Pausa):
            self.ejecutar(True)
        self.espera.assert_called_once_with(5)
        self.post.assert_not_called()

    def test_bloqueo_presupuesto_perfil_y_recuperacion_tras_corte(self):
        with lote.abrir(self.raiz, self.manifiesto, False) as db:
            with self.assertRaises(lote.Pausa):
                self.ejecutar(True)
            db.execute("INSERT INTO intentos(id,fase,intento) VALUES('DEMO-03-P04',0,1)")
            self.assertEqual(lote.informe(self.raiz)["intentos"][0]["estado"], "en_curso")
        with self.assertRaises(lote.Pausa):
            self.ejecutar()
        with self.assertRaises(lote.Pausa), lote.abrir(self.raiz, {"cantidad": 2}, True):
            self.fail()
        with self.assertRaises(lote.Pausa):
            self.ejecutar(True, limite=1)
        self.assertEqual(self.post.call_count, 1)
        self.assertEqual(lote.informe(self.raiz)["intentos"][0]["causa"], "interrumpido")
        self.assertEqual(self.ejecutar(True)["llamadas"], 3)

    def test_presupuesto_se_agota_dentro_de_un_turno(self):
        def doble(_):
            gateway._enviar()
            gateway._enviar()

        self.preparar.side_effect = lambda _: nullcontext(doble)
        with self.assertRaises(lote.Pausa):
            self.ejecutar(limite=1)
        self.assertEqual(self.post.call_count, 1)
        self.assertEqual(lote.informe(self.raiz)["intentos"][0]["causa"], "presupuesto")

    def test_accion_fuera_de_alcance_no_detiene_los_demas_casos(self):
        llamadas = []

        def consultar(pregunta):
            llamadas.append(pregunta)
            if len(llamadas) == 1:
                raise PermissionError(SECRETO)
            return self.consultar(pregunta)

        self.preparar.side_effect = lambda _: nullcontext(consultar)
        resumen = self.ejecutar()
        self.assertEqual(resumen["intentos"][0]["causa"], "fuera_de_alcance")
        self.assertEqual([f["estado"] for f in resumen["intentos"]], ["error", "final", "final"])
        self.assertEqual(self.ejecutar(True), resumen)
        self.assertNotIn(SECRETO, json.dumps(resumen))
        self.assertEqual(len(llamadas), 3)

    def test_rechazos_internos_no_se_reintentan(self):
        def fallo(pregunta):
            list(harness.investigar())
            raise ValueError(SECRETO)

        for evento, esperado in (
            ("consulta", "plan_invalido"),
            ("plan", "herramienta_rechazada"),
            ("verificacion", "cita_invalida"),
        ):
            with patch.object(harness, "investigar", return_value=[{"tipo": evento}]):
                self.assertEqual(lote.medir(fallo, ""), ("error", esperado))
            self.assertEqual(
                lote.medir(lambda _, codigo=esperado: {"parcial": codigo}, ""), ("parcial", esperado)
            )
        self.post.assert_not_called()


class Integracion(unittest.TestCase):
    def test_catalogo_http(self):
        with patch("gateway.http.client.HTTPConnection") as http:
            for status, tipo in ((429, "limite_proveedor"), (503, "caida"), (401, "rechazo_proveedor")):
                res = http.return_value.getresponse.return_value
                res.status = status
                with self.assertRaises(gateway.NoDisponible) as exc:
                    gateway.modelos(PERFIL, SECRETO)
                self.assertEqual(lote.causa(exc.exception), tipo)
                res.read.assert_not_called()

    def test_fase_sin_eventos_futuros_ni_respuestas(self):
        raiz = Path(self.enterContext(tempfile.TemporaryDirectory()))
        obra = raiz / "obras" / "DEMO-03"
        preguntas = raiz / "evaluacion" / "DEMO-03"
        preguntas.mkdir(parents=True)
        codigo = "DEMO-03-P31"
        (preguntas / "preguntas.csv").write_text("id;fase;pregunta\nDEMO-03-P31;1;¿Pago?\n")
        (preguntas / "respuestas.json").write_text(SECRETO)
        (obra / "base" / "documentos").mkdir(parents=True)
        (obra / "eventos").mkdir()
        (obra / "base" / "avance.csv").write_text("fecha\n" + "\n".join(f"2030-01-1{i}" for i in range(4)))
        for i in range(1, 5):
            (obra / "base" / f"corte-{i}.json").write_text(json.dumps(proyecto()))
        for i in range(1, 28):
            path = (
                obra / "base" / "documentos" / f"D{i:02}.txt" if i <= 26 else obra / "eventos" / "E01.txt"
            )
            path.write_text(f"DEMO-03\n{path.stem} | 2030-01-10 | Acta\nRegistro sintético\n")
        _, datos, huella = escenario.leer(raiz, [codigo])
        self.assertEqual(len(datos["DEMO-03", 1][1]), 27)
        (obra / "eventos" / "E02.txt").write_text(SECRETO)
        self.assertEqual(escenario.leer(raiz, [codigo])[-1], huella)
        with self.assertRaises(ValueError):
            escenario.leer(raiz, [codigo, codigo])
        (obra / "eventos" / "E01.txt").write_text("DEMO-03\nE01 | 2030-01-10 | Cambio\nRegistro sintético")
        self.assertNotEqual(escenario.leer(raiz, [codigo])[-1], huella)

    def test_cli_chat_y_preservacion_del_perfil(self):
        raiz = Path(self.enterContext(tempfile.TemporaryDirectory()))
        destino = raiz / "salida"
        caso = escenario.Caso("DEMO-03-P04", 0, "¿Qué hay en el cierre?")
        datos = {("DEMO-03", 0): ([("2030-01-10", proyecto())], [])}
        mensajes = [alcance(), conforme(), llamadas(peticion("a", "cierre")), fin("Cierre revisado [E1].")]
        self.enterContext(patch.dict(os.environ, OBRA_DB=str(raiz / "habitual.sqlite3")))
        self.enterContext(patch.object(medir.despliegue, "COMMIT", "a" * 40))
        self.enterContext(patch.object(escenario, "leer", return_value=([caso], datos, "huella")))
        self.enterContext(patch.object(gateway, "_perfil", return_value=(PERFIL, SECRETO)))
        self.enterContext(patch.object(gateway, "modelos", return_value=["prueba"]))
        enviar = self.enterContext(
            patch.object(gateway, "_enviar", side_effect=[{"choices": [{"message": m}]} for m in mensajes])
        )
        args = ["--lote", str(destino)]
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(
                medir.main(
                    args
                    + ["--proveedor-real", "--entrega", str(raiz), "--id", caso.id, "--max-llamadas", "4"]
                ),
                0,
            )
            self.assertEqual(medir.main(args + ["--estado"]), 0)
        self.assertEqual(enviar.call_count, 4)
        self.assertEqual(lote.informe(destino)["intentos"][0]["estado"], "final")
        self.assertEqual(list(raiz.iterdir()), [destino])
