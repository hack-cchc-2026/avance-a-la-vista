"""AG22. La auditoría y la reparación preceden a toda consulta de obra."""

import json
import unittest
from unittest.mock import Mock, patch

import fidelidad
import gateway
import harness
import test_agentes_obra
from test_ag16 import plan
from test_harness import conforme, fin, llamadas, peticion

PREGUNTA = "¿Alcanza la placa para completar P165 al corte y cuándo se entrega la obra?"
PLACA = {
    "objetivo": "Placa disponible",
    "partida": "P165",
    "herramientas": ["consultar_bodega"],
    "indicador": "faltante",
}
PLAZO = {"objetivo": "Entrega de la obra", "herramientas": ["cierre"], "indicador": "entrega"}


def dictamen(estado, cubiertos=(), **campos):
    return llamadas(peticion("a", "auditar_plan", estado=estado, cubiertos=cubiertos, **campos))


def entrada(llamada):
    return json.loads(llamada.args[1][-1]["content"])


class Fidelidad(unittest.TestCase):
    def setUp(self):
        self.bodega = Mock(side_effect=lambda partida: {"partida": partida, "faltante": 35})
        self.cierre = Mock(return_value={"entrega": "2026-04-15"})
        self.catalogo = {
            "cierre": harness.Herramienta("Entrega de la obra", {}, (), self.cierre, "C01"),
            "consultar_bodega": harness.Herramienta(
                "Placa disponible", {"partida": {"type": "string"}}, ("partida",), self.bodega, "B03"
            ),
            "buscar_grail": harness.Herramienta("Actas", {}, (), Mock(), "GRAIL"),
        }

    def ejecutar(self, pregunta, respuestas, historial=(), **opciones):
        with patch("gateway.turno", side_effect=respuestas) as modelo:
            eventos = list(harness.investigar(pregunta, historial, self.catalogo, lambda: None, **opciones))
        return eventos, modelo.call_args_list

    def test_repara_omision_y_verifica_ambas_metas_en_ag17(self):
        for pregunta, fragmento in [
            (PREGUNTA, "cuándo se entrega la obra"),
            ("Dame el día de entrega de la obra y si a P165 le basta la placa al corte.", "día de entrega"),
        ]:
            with self.subTest(pregunta=pregunta):
                incompleto = plan(PLACA)
                rechazo = dictamen("corregir", ["O1"], errores=["omision"], fragmentos=[fragmento])
                incompleto["reasoning_content"] = rechazo["reasoning_content"] = "deliberación privada"
                eventos, llamadas_modelo = self.ejecutar(
                    pregunta,
                    [
                        incompleto,
                        rechazo,
                        plan(PLACA, PLAZO),
                        conforme(2),
                        llamadas(peticion("b", "consultar_bodega", partida="P165"), peticion("c", "cierre")),
                        fin("Faltante 35 [E1]. Entrega 2026-04-15 [E2]."),
                    ],
                )
                self.assertEqual(len(llamadas_modelo), 6)
                self.assertEqual(
                    [c.args[2][0]["function"]["name"] for c in llamadas_modelo[:4]],
                    ["delimitar_escenarios", "auditar_plan"] * 2,
                )
                self.assertEqual(entrada(llamadas_modelo[1])["pregunta"], pregunta)
                self.assertIn(fragmento, llamadas_modelo[2].args[1][1]["content"])
                self.assertEqual(llamadas_modelo[2].args[1][-1]["content"], pregunta)
                self.assertNotIn("discrepancias", entrada(llamadas_modelo[3]))
                self.assertNotIn("deliberación privada", str(eventos) + str(llamadas_modelo))
                resultado = eventos[-1]
                self.assertEqual(
                    [e["metas"] for e in eventos if e["tipo"] == "objetivos"], [resultado["metas"]]
                )
                self.assertEqual(resultado["metas"], entrada(llamadas_modelo[3])["plan"]["metas"])
                self.assertEqual(
                    [b["estado"] for b in resultado["suficiencia"]], ["confirmada", "confirmada"]
                )

    def test_simple_y_presupuesto_compartido(self):
        eventos, consultas = self.ejecutar(
            "¿Cuándo se entrega la obra?",
            [plan(PLAZO), conforme(), llamadas(peticion("c", "cierre")), fin("Entrega 2026-04-15 [E1].")],
            segundos=7,
        )
        self.assertEqual(len(consultas), 4)
        self.assertLessEqual(consultas[1].kwargs["timeout"], consultas[0].kwargs["timeout"])
        self.assertLessEqual(consultas[1].kwargs["timeout"], 7)
        self.assertIs(consultas[1].kwargs["registro"], consultas[0].kwargs["registro"])
        self.assertEqual(
            [e["fase"] for e in eventos if e["tipo"] == "consulta" and "fase" in e], ["auditoria_plan"]
        )

    def test_seguimiento_varias_partidas_y_rechazo_por_segunda_vez(self):
        historial = [{"role": "user", "content": "Revisa los faltantes de placa de P165 y P040."}]
        consulta = "¿Y al corte siguiente?"
        error = dictamen(
            "corregir", ["O1"], errores=["distorsion", "invencion"], fragmentos=["P040", "corte siguiente"]
        )
        borrador = plan(PLACA, dict(PLACA, partida="P123"), PLAZO)
        with patch("gateway.turno", side_effect=[borrador, error, borrador, error]) as modelo:
            resultado = list(harness.investigar(consulta, historial, self.catalogo, lambda: None))[-1]
        self.assertEqual(resultado["parcial"], "plan_invalido")
        self.assertTrue(resultado["aclaracion"])
        self.assertIn("corte siguiente", resultado["texto"])
        self.assertNotIn("P040", resultado["texto"])
        self.assertFalse(resultado["metas"] or resultado["pasos"] or resultado["referencias"])
        self.assertEqual(modelo.call_count, 4)
        for i in (1, 3):
            datos = entrada(modelo.call_args_list[i])
            self.assertEqual(datos["historial"], historial)
            self.assertEqual(set(datos["fuentes"]), self.catalogo.keys())
        correccion = json.loads(modelo.call_args_list[2].args[1][1]["content"])
        self.assertEqual(correccion["discrepancias"][0]["revisar"], ["O2", "O3"])
        self.assertEqual(correccion["discrepancias"][0]["fragmentos"], ["corte siguiente"])
        self.cierre.assert_not_called()
        self.bodega.assert_not_called()

    def test_auditor_pide_aclaracion_del_referente_ambiguo(self):
        pregunta = "¿Te refieres a P040 o a P123?"
        eventos, consultas = self.ejecutar(
            "¿Y la otra partida?",
            [plan(PLACA), dictamen("aclarar", aclaracion=pregunta)],
            [{"role": "user", "content": "De P165, P040 y P123, revisa primero P165."}],
        )
        self.assertEqual(len(consultas), 2)
        self.assertTrue(eventos[-1]["aclaracion"])
        self.assertEqual(eventos[-1]["texto"], pregunta)
        self.assertFalse(eventos[-1]["pasos"])
        self.bodega.assert_not_called()

    def test_verificador_no_disponible_o_invalido(self):
        with self.assertRaisesRegex(ValueError, fidelidad.INVALIDO):
            self.ejecutar(PREGUNTA, [plan(PLACA, PLAZO), gateway.NoDisponible()])
        for fallo in [
            fin("Completo"),
            llamadas(peticion("b", "consultar_bodega", partida="P165")),
            conforme(1),
            dictamen("completo", ["O1", "O1"]),
            dictamen("completo", ["O1", "O2"], errores=["omision"]),
            dictamen("completo", ["O1", "O2"], razonamiento="privado"),
            dictamen("corregir", errores=["omision"], fragmentos=["texto inventado"]),
            dictamen("aclarar", aclaracion="¿Fecha [E1]?"),
        ]:
            with self.subTest(fallo=fallo):
                with self.assertRaisesRegex(ValueError, fidelidad.INVALIDO):
                    fidelidad.interpretar(fallo, ["O1", "O2"], PREGUNTA)
                eventos, consultas = self.ejecutar(PREGUNTA, [plan(PLACA, PLAZO), fallo])
                self.assertEqual(len(consultas), 2)
                self.assertEqual(eventos[-1]["parcial"], "plan_invalido")
                self.assertNotIn("inventado", str(eventos))
                self.assertNotIn("privado", str(eventos))
                self.assertFalse(eventos[-1]["metas"] or eventos[-1]["pasos"])
        self.cierre.assert_not_called()
        self.bodega.assert_not_called()

    def test_plan_reparado_no_puede_ampliar_permisos(self):
        rechazo = dictamen("corregir", ["O1"], errores=["omision"])
        propuesta = plan(PLACA, dict(PLAZO, herramientas=["otra_obra"]))
        with self.assertRaisesRegex(ValueError, "fuera del catálogo"):
            self.ejecutar(PREGUNTA, [plan(PLACA), rechazo, propuesta])
        self.bodega.assert_not_called()

    def test_revocacion_durante_auditoria(self):
        vigente = Mock()

        def responder(proveedor, mensajes, herramientas, **kwargs):
            if herramientas[0]["function"]["name"] == "auditar_plan":
                vigente.side_effect = PermissionError("Acceso revocado")
                return conforme(2)
            return plan(PLACA, PLAZO)

        with (
            patch("gateway.turno", side_effect=responder) as modelo,
            self.assertRaises(PermissionError),
        ):
            list(harness.investigar(PREGUNTA, [], self.catalogo, vigente))
        self.assertEqual(modelo.call_count, 2)
        self.bodega.assert_not_called()
        self.cierre.assert_not_called()

    def test_cambiar_de_obra_aisla_la_auditoria(self):
        app = test_agentes_obra.Agentes()
        app.setUp()
        self.addCleanup(app.doCleanups)
        previo = app.preguntar("Dato exclusivo de obra Norte")["chat"][-1]
        app.base["id"] = 2
        respuestas = [
            plan({"objetivo": "Revisar el acta", "herramientas": ["memoria_partida"]}),
            dictamen("aclarar", aclaracion="¿Qué acta revisamos?"),
        ]
        with (
            patch("gateway.opciones", return_value=[{"id": "deepseek"}]),
            patch("gateway.turno", side_effect=respuestas) as modelo,
        ):
            app.escribir("chat", pregunta="¿Y el acta?", proveedor="deepseek", consentimiento=True)
        self.assertEqual(modelo.call_count, 2)
        self.assertNotIn(previo["pregunta"], str(modelo.call_args_list))
        self.assertEqual(entrada(modelo.call_args_list[1])["historial"], [])
