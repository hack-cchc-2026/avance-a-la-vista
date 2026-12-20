"""Plan público, contexto autorizado y consultas de AG16."""

import unittest
from unittest.mock import patch

import cobertura
import harness
import test_agentes_obra
from test_harness import conforme, fin, llamadas, peticion


def plan(*metas, aclaracion=""):
    return llamadas(peticion("p", "delimitar_escenarios", personas=[], metas=metas, aclaracion=aclaracion))


class Objetivos(unittest.TestCase):
    def setUp(self):
        def herramienta(codigo, datos):
            return harness.Herramienta(
                codigo,
                {"partida": {"type": "string"}},
                ("partida",),
                lambda partida: dict(datos, partida=partida),
                codigo,
            )

        self.catalogo = {
            "cierre": herramienta("C01", {}),
            "consultar_direccion": herramienta("P02", {"entrega": "2026-04-15"}),
            "consultar_terreno": herramienta("R04", {"personas": 8, "productividad": 18}),
            "consultar_bodega": herramienta("B03", {"faltante": 35}),
            "buscar_grail": herramienta("GRAIL", {"evidencias": [{"contenido": "Acta P165"}]}),
        }

    def ejecutar(self, pregunta, respuestas, historial=()):
        with patch("gateway.turno", side_effect=respuestas) as modelo:
            eventos = list(harness.investigar(pregunta, historial, self.catalogo, lambda: None))
        return eventos, modelo

    def test_objetivos_y_consultas_separados(self):
        metas = [
            {"objetivo": titulo, "herramientas": [fuente], "partida": "P165", "indicador": campo}
            for titulo, fuente, campo in [
                ("Plazo", "consultar_direccion", "entrega"),
                ("Dotación", "consultar_terreno", "personas"),
                ("Productividad", "consultar_terreno", "productividad"),
                ("Suministro", "consultar_bodega", "faltante"),
                ("Antecedentes", "buscar_grail", ""),
            ]
        ]
        planeado = plan(*metas)
        planeado["reasoning_content"] = "deliberación descartada"
        nombres = list(dict.fromkeys(m["herramientas"][0] for m in metas))
        consultas = llamadas(*(peticion(str(i), h, partida="P165") for i, h in enumerate(nombres)))
        resultado = fin(
            "Entrega 2026-04-15 [E1]. 8 personas [E2]. Productividad 18 [E2]. "
            "Faltante 35 [E3]. Ver acta [E4]."
        )
        eventos, modelo = self.ejecutar(
            "P165, plazo, dotación, productividad, suministro y actas", [planeado, conforme(len(metas)), consultas, resultado]
        )
        r = eventos[-1]
        self.assertEqual([m["id"] for m in r["metas"]], ["O1", "O2", "O3", "O4", "O5"])
        self.assertEqual([p["solicitud"]["herramienta"] for p in r["pasos"]], nombres)
        self.assertEqual(next(e["metas"] for e in eventos if e["tipo"] == "objetivos"), r["metas"])
        self.assertNotIn("deliberación descartada", str(eventos) + str(modelo.call_args_list))
        self.assertIn("Productividad", modelo.call_args_list[2].args[1][0]["content"])

    def test_seguimiento_y_ambiguedad(self):
        historial = [
            {"role": "user", "content": "De P165 y P040, revisa primero P165."},
            {"role": "assistant", "content": "Consulté P165."},
        ]
        q = "¿Y la otra partida?"
        meta = {"objetivo": "Plazo", "herramientas": ["consultar_direccion"], "partida": "P040"}
        eventos, modelo = self.ejecutar(
            q,
            [
                plan(meta),
                conforme(),
                llamadas(peticion("a", "consultar_direccion", partida="P040")),
                fin("Entrega 2026-04-15 [E1]."),
            ],
            historial,
        )
        self.assertEqual(modelo.call_args_list[0].args[1][1:3], historial)
        self.assertEqual(eventos[-1]["pasos"][0]["solicitud"]["argumentos"], {"partida": "P040"})
        historial[0]["content"] = "De P165, P040 y P123 revisa primero P165."
        pregunta = "¿Te refieres a P040 o a P123?"
        eventos, modelo = self.ejecutar(q, [plan(aclaracion=pregunta)], historial)
        self.assertEqual(modelo.call_count, 1)
        self.assertTrue(eventos[-1]["aclaracion"])
        self.assertEqual(eventos[-1]["texto"], pregunta)
        self.assertFalse(eventos[-1]["pasos"])

    def test_indicadores_y_cortes(self):
        import chat_nativo
        import test_mvp

        app = test_mvp.Pruebas()
        app.setUp()
        self.addCleanup(app.doCleanups)
        cat = chat_nativo.capacidades(None, app.req("estado"), {"version": -1}, {})
        guia = cobertura.guia(cat)
        self.assertIn("Indicadores: fin, holgura", guia)
        self.assertIn("historica=true", guia)
        self.assertIn("AG12", guia)
        actual = {"objetivo": "Consultar plazo", "herramientas": ["consultar_direccion"], "indicador": "fin"}
        previa = {"objetivo": "Línea base", "herramientas": ["buscar_grail"], "historica": True}
        _, metas, _ = cobertura.interpretar(plan(actual, previa), cat)
        self.assertNotIn("historica", metas[0])
        self.assertTrue(metas[1]["historica"])
        self.assertIn(metas[0]["indicador"], cat["consultar_direccion"].ejecutar(partida="P165"))
        with self.assertRaises(ValueError):
            cobertura.interpretar(plan(dict(previa, historica="false")), cat)
        # Un indicador no reconocido debe llegar al verificador para poder señalar la falta.
        _, metas, _ = cobertura.interpretar(plan(dict(actual, indicador="otro")), cat)
        self.assertEqual(metas[0]["indicador"], "otro")

    def test_plan_invalido(self):
        m = {"objetivo": "Revisar", "herramientas": ["cierre"]}
        for p in [
            plan(),
            plan(*([m] * 13)),
            plan(dict(m, herramientas=["escribir"])),
            plan(dict(m, razonamiento="interno")),
            plan(dict(m, partida=5)),
            plan(dict(m, objetivo="<think>privado</think>")),
            plan(m, aclaracion="¿Cuál?"),
            plan(aclaracion="¿Cuál [E1]?"),
            plan(aclaracion="Afirmación sin fuentes"),
        ]:
            with self.subTest(plan=p), self.assertRaises(ValueError):
                cobertura.interpretar(p, self.catalogo)

    def test_otra_obra_no_hereda_historial(self):
        app = test_agentes_obra.Agentes()
        app.setUp()
        self.addCleanup(app.doCleanups)
        previo = app.preguntar("Referencia exclusiva del norte")["chat"][-1]
        self.assertEqual(previo["metas"][0]["herramientas"], ["memoria_partida"])
        app.base["id"] = 2
        with (
            patch("gateway.opciones", return_value=[{"id": "deepseek"}]),
            patch("gateway.turno", return_value=plan(aclaracion="¿Qué partida revisamos?")) as proveedor,
        ):
            turno = app.escribir(
                "chat", pregunta="¿Y la otra partida?", proveedor="deepseek", consentimiento=True
            )["chat"][-1]
        self.assertNotIn(previo["pregunta"], str(proveedor.call_args_list))
        self.assertTrue(turno["aclaracion"])
        self.assertEqual(turno["pasos"], [])
