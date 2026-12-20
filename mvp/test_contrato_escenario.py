"""AG20. La ejecución se contrasta con el motor en bases de obra e historial efímeras."""

import json
import unittest
from unittest.mock import patch
from uuid import uuid4

import chat_nativo
import contrato_escenario as contrato
import memoria_chat
import servicio
import test_mvp
from test_chat import enviar, flujo, simulacion
from test_harness import alcance, conforme, fin, llamadas, peticion

PREGUNTA = "¿Qué utilidad proyectas para 12 personas en P165 con un alza de 15 % en los materiales pendientes de toda la obra?"
ALZA = {"alza_materiales": 15, "texto_alza": "15 %", "alcance": "obra", "texto_alcance": "toda la obra"}
RESPUESTA = fin("Con 12 personas la utilidad proyectada es de CLP 13578961 [E1].")


class Escenarios(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.hilo = str(uuid4())

    def leer(self):
        anteriores = []
        memoria_chat.leer(
            servicio.DB,
            usuario=1,
            obra=0,
            ensayo=1,
            version=self.app.v,
            hilo=self.hilo,
            ultimos_supuestos=anteriores,
        )
        return chat_nativo.contexto_simulacion(anteriores)

    def test_corrige_ejecucion_y_respuesta_hereda_y_permite_retirar(self):
        viejo = llamadas(peticion("a", "simular_dotacion", personas=12, alza_materiales=0, alcance="P165"))
        with patch(
            "gateway.turno",
            side_effect=[
                alcance(12, supuestos=[ALZA]),
                conforme(),
                viejo,
                fin("Con 12 personas la utilidad proyectada es de CLP 44726426 [E1]."),
                RESPUESTA,
                alcance(10),
                conforme(),
                simulacion(10),
                fin("Con 10 personas la entrega es el 2026-09-02 [E1]."),
                alcance(12, supuestos=[{"alza_materiales": 0, "texto_alza": "sin alza"}]),
                conforme(),
                simulacion(12),
                fin("12 personas, utilidad CLP 44726426 [E1]."),
            ],
        ) as modelo:
            eventos = list(flujo(self.app, PREGUNTA, hilo=self.hilo))
            self.assertIn("supuestos", [e.get("fase") for e in eventos if e["tipo"] == "correccion"])
            self.assertEqual(eventos[-1]["texto"], RESPUESTA["content"])
            p = eventos[-1]["pasos"][0]
            self.assertEqual(
                p["solicitud"]["argumentos"], {"personas": 12, "alza_materiales": 15, "alcance": "obra"}
            )
            self.assertEqual(p["datos"]["S05"]["origen_alza"], "explícito")
            self.assertEqual(self.leer(), {"alza_materiales": 15, "alcance": "obra"})
            r = enviar(self.app, "¿Y la entrega si cambio solo a 10?", hilo=self.hilo)
            datos = r["pasos"][0]["datos"]["S05"]
            self.assertEqual(
                (datos["origen_alza"], datos["origen_alcance"], datos["sobrecosto"]),
                ("heredado", "heredado", 31147465),
            )
            self.assertIsNone(datos["utilidad"])
            visto = json.loads(modelo.call_args_list[6].args[1][-1]["content"])["plan"]
            self.assertEqual(visto["condiciones_efectivas"][0]["alza_materiales"], 15)
            r = enviar(self.app, "Ahora 12 sin alza", hilo=self.hilo)
            self.assertEqual(r["pasos"][0]["datos"]["S05"]["utilidad"], 44726426)
            self.assertEqual(self.leer()["alza_materiales"], 0)

    def test_porcentaje_omitido_o_incompatible_requiere_replanificar(self):
        for fallo in [
            alcance(12),
            alcance(12, supuestos=[dict(ALZA, alza_materiales=0)]),
            alcance(12, supuestos=[dict(ALZA, texto_alcance="solo P165")]),
        ]:
            with (
                self.subTest(fallo=fallo),
                patch(
                    "gateway.turno",
                    side_effect=[
                        fallo,
                        conforme(),
                        alcance(12, supuestos=[ALZA]),
                        conforme(),
                        simulacion(12),
                        RESPUESTA,
                    ],
                ) as modelo,
            ):
                r = enviar(self.app, PREGUNTA)
                self.assertEqual(len(r["pasos"]), 1)
                self.assertIn("discrepancias", modelo.call_args_list[2].args[1][1]["content"])
                self.assertEqual(r["pasos"][0]["datos"]["S05"]["utilidad"], 13578961)

    def test_rechaza_segunda_omision_antes_de_ejecutar(self):
        with (
            patch("gateway.turno", side_effect=[alcance(12), conforme()] * 2),
            patch("chat_nativo.escenario") as motor,
        ):
            r = enviar(self.app, PREGUNTA, hilo=self.hilo)
            self.assertEqual(r["parcial"], "plan_invalido")
            self.assertTrue(r["aclaracion"])
            self.assertIn("porcentaje y alcance", r["texto"])
            self.assertFalse(r["guardado"] or r["pasos"] or r["metas"] or r["referencias"])
        motor.assert_not_called()
        self.assertEqual(self.leer(), {})

    def test_alcances_por_alternativa_y_seguimiento_ambiguo(self):
        filas = [dict(ALZA, personas=8), dict(ALZA, personas=12, alcance="P165", texto_alcance="solo P165")]
        pregunta = "Compara un alza del 15 % con 8 personas en toda la obra y con 12 en solo P165."
        aclarar = llamadas(
            peticion(
                "a",
                "delimitar_escenarios",
                personas=[],
                metas=[],
                aclaracion="¿Qué porcentaje y alcance deseas para 10 personas?",
            )
        )
        with patch(
            "gateway.turno",
            side_effect=[
                alcance(8, 12, supuestos=filas),
                conforme(),
                simulacion(8),
                simulacion(12),
                fin("8 personas [E1]. 12 personas [E2]."),
                alcance(10),
                conforme(),
                aclarar,
            ],
        ):
            a, b = enviar(self.app, pregunta, hilo=self.hilo)["pasos"]
            self.assertEqual(a["datos"]["S05"]["sobrecosto"], 31147465)
            self.assertLess(b["datos"]["S05"]["sobrecosto"], 31147465)
            self.assertEqual(self.leer(), {"ambiguo": True})
            r = enviar(self.app, "¿Y con 10?", hilo=self.hilo)
            self.assertTrue(r["aclaracion"])
            self.assertEqual(r["pasos"], [])

    def test_rectificacion_no_filtra_los_importes_sin_ajustar(self):
        self.app.aplicar("02_costo.xlsx")
        with patch(
            "gateway.turno",
            side_effect=[alcance(12, supuestos=[ALZA]), conforme(), simulacion(12)]
            + [fin("Con 12 personas falta conciliar [E1].")] * 6,
        ):
            r = enviar(self.app, PREGUNTA, hilo=self.hilo)
        self.assertEqual(r["suficiencia"][0]["estado"], "sin_conciliar")
        self.assertNotIn("utilidad", r["pasos"][0]["datos"]["S05"])
        self.assertEqual(self.leer(), {})

    def test_motor_con_parametros_distintos_se_descarta(self):
        otro = chat_nativo.escenario(self.app.req("estado"), 12, 15, "P165")
        with (
            patch("chat_nativo.escenario", return_value=otro),
            patch("gateway.turno", side_effect=[alcance(12, supuestos=[ALZA]), conforme(), simulacion(12)]),
        ):
            eventos = list(flujo(self.app, PREGUNTA, hilo=self.hilo))
        self.assertEqual(eventos[-1]["codigo"], 422)
        self.assertNotIn("herramienta", [e["tipo"] for e in eventos])
        self.assertEqual(self.leer(), {})

    def test_porcentaje_decimal_y_otro_indicador(self):
        plan = {
            "personas": [8, 12],
            "supuestos": [{"alza_materiales": 2.5, "texto_alza": "2,5 por ciento"}],
            "otros_porcentajes": [70],
        }
        contrato.validar(plan)
        c = contrato.resolver(plan, "Avance 70 %. Evalúa con materiales 2,5 por ciento más caros", {})[None]
        self.assertEqual((c.alza_materiales, c.origen_alcance), (2.5, "predeterminado"))
        self.assertEqual(
            contrato.resolver({"personas": [8]}, "8 personas", {})[None].origen_alza, "predeterminado"
        )
        self.assertEqual(
            chat_nativo.contexto_simulacion(['{"personas": 8, "alza_materiales": 0}']), {"ambiguo": True}
        )

    def test_rechaza_parametros_extra_y_fuera_de_catalogo(self):
        for fila in [
            dict(ALZA, obra=2),
            dict(ALZA, personas=10),
            dict(ALZA, alza_materiales=True),
            dict(ALZA, alcance="P123"),
            dict(ALZA, alza_materiales=float("nan")),
        ]:
            with self.assertRaises(ValueError):
                contrato.validar({"personas": [12], "supuestos": [fila]})
