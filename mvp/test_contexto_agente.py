"""AG23. Peticiones reales del gateway con transporte controlado y trazas privadas."""

import json
import os
import tempfile
import unittest
from copy import deepcopy
from unittest.mock import Mock, patch

import contexto_agente as contexto
import gateway
import harness
import observabilidad
from test_harness import fin, llamadas, peticion


def par(n):
    return [
        {"role": "user", "content": f"Tema anterior {n}"},
        {"role": "assistant", "content": f"Turno {n} " + ("ruido " * 240)},
    ]


class Contexto(unittest.TestCase):
    def setUp(self):
        self.perfil = {"modelo": "prueba", "base": "http://127.0.0.1:8317/v1"}
        self.env = {"prueba": {"ventana": 10000, "salida": {"investigacion": 1500, "respuesta": 1100}}}
        self.enterContext(patch.dict(os.environ, ODINIA_PRESUPUESTOS=json.dumps(self.env)))
        self.enterContext(patch("gateway._perfil", return_value=(self.perfil, "")))
        self.historial = [m for i in range(12) for m in par(i)]
        self.fuente = Mock(return_value={"personas": 8, "texto": "datos de prueba " * 850})
        self.catalogo = {"leer": harness.Herramienta("Datos", {}, (), self.fuente, "A")}
        self.envios = []

    def transportar(self, *respuestas):
        turnos = iter(respuestas)

        def post(url, headers, cuerpo, timeout):
            datos = json.loads(cuerpo)
            gateway._historial(datos["messages"])
            self.assertLessEqual(contexto.estimar(datos) + datos["max_tokens"], 10000)
            self.envios.append(datos)
            return {
                "choices": [{"message": next(turnos)}],
                "usage": {
                    "prompt_tokens": 54,
                    "completion_tokens": 8,
                    "total_tokens": 62,
                    "privado": "secreto",
                },
            }

        return self.enterContext(patch("gateway._enviar", side_effect=post))

    def test_presupuesto_por_fase_y_modelo(self):
        for nombre, valor in [
            ("delimitar_escenarios", 2048),
            ("auditar_plan", 1024),
            ("leer", 1500),
            (None, 1100),
        ]:
            tools = [self.catalogo["leer"].esquema(nombre)] if nombre else []
            c = {"messages": [{"role": "user", "content": "Hola"}], "tools": tools}
            info = contexto.preparar(self.perfil, c)
            self.assertEqual((c["max_tokens"], info["reserva"]), (valor, valor))
        c = {"messages": [{"role": "user", "content": "Hola"}]}
        info = contexto.preparar({"modelo": "otro", "limitar_tokens": False}, c)
        self.assertEqual(info["ventana"], contexto.VENTANA)
        self.assertNotIn("max_tokens", c)

    def test_historia_en_plan_y_auditoria(self):
        actual = {"role": "user", "content": "¿Y con diez?"}
        sistema = {"role": "system", "content": "Preservar siempre la revisión y comprobar el cierre"}
        h = deepcopy(self.historial)
        original = [sistema, *h, actual]
        t = self.catalogo["leer"].esquema
        for nombre in ("delimitar_escenarios", "auditar_plan"):
            auditar = nombre == "auditar_plan"
            extra = {
                "plan": {"condiciones_efectivas": [{"alza_materiales": 15}]},
                "pregunta": actual["content"],
            }
            paquete = json.dumps({**extra, "historial": h})
            mensajes = [sistema, {"role": "user", "content": paquete}] if auditar else original
            cuerpo = {"messages": mensajes, "tools": [t(nombre)]}
            info = contexto.preparar(self.perfil, cuerpo)
            self.assertGreater(info["pares_omitidos"], 0)
            self.assertIn(sistema, cuerpo["messages"])
            if auditar:
                expuesto = json.loads(cuerpo["messages"][-1]["content"])
                previos = expuesto.pop("historial")
                self.assertEqual(expuesto, extra)
            else:
                self.assertEqual(cuerpo["messages"][-1], actual)
                previos = [m for m in cuerpo["messages"][:-1] if m["role"] != "system"]
            self.assertEqual(previos, h[2 * info["pares_omitidos"] :])
            self.assertEqual(previos[-2:], par(11))
        self.assertEqual(h, self.historial)

    def test_relectura_no_crea_segunda_evidencia_ni_consulta_de_obra(self):
        self.transportar(
            llamadas(peticion("a", "leer")),
            llamadas(peticion("b", contexto.RELEER, referencia="E1", pagina=1)),
            fin("8 personas [E1]."),
        )
        with tempfile.TemporaryDirectory() as carpeta, patch.dict(os.environ, ODINIA_TRAZAS=carpeta):
            eventos = list(
                harness.investigar("¿Cuál es la dotación?", self.historial, self.catalogo, lambda: None)
            )
            (registro,) = observabilidad._almacen(carpeta)
        vista = self.envios[1]
        self.assertEqual(vista["tools"][-1]["function"]["name"], contexto.RELEER)
        resumen = json.loads(vista["messages"][-1]["content"])
        self.assertTrue(resumen["abreviada"])
        self.assertEqual(resumen["datos"]["personas"], 8)
        self.assertEqual(self.envios[-1]["messages"][-1]["tool_call_id"], "b")
        self.assertIn("datos de prueba", self.envios[-1]["messages"][-1]["content"])
        self.assertEqual(eventos[-1]["referencias"], ["E1"])
        self.assertEqual(len(eventos[-1]["pasos"]), 1)
        self.fuente.assert_called_once_with()
        self.assertEqual(registro["relecturas"], 1)
        self.assertEqual([p["prompt_tokens"] for p in registro["presupuestos"]], [54] * 3)
        self.assertTrue(any(p["abreviadas"] for p in registro["presupuestos"]))
        self.assertNotRegex(str(registro), "dotación|ruido|secreto|datos de prueba")
        self.assertEqual(registro["estado"], "validada")

    def test_pares_y_contradicciones_no_se_pierden(self):
        archivo = contexto.ArchivoTurno([{"indicador": "utilidad"}])
        datos = {
            "utilidad": 75,
            "vigencia": "historica",
            "hasta_evento": 23,
            "fecha_hecho": "2026-03-23",
            "texto": "archivo " * 1900,
            "evidencias": [{"partida": "P165", "contradiccion": True, "corte": "2026-04-15"}],
        }
        herramientas = [self.catalogo["leer"].esquema("leer")]
        previos = [
            {"role": "user", "content": "Consulta las dos fuentes"},
            llamadas(peticion("x", "leer"), peticion("y", "leer")),
            {
                "role": "tool",
                "tool_call_id": "x",
                "content": json.dumps({"referencia": "E1", "datos": datos}),
            },
            {
                "role": "tool",
                "tool_call_id": "y",
                "content": json.dumps({"referencia": "E2", "datos": {"vigente": True}}),
            },
            {"role": "system", "content": "Objetivo abierto. Hay una contradicción sin resolver."},
        ]
        original = deepcopy(previos)
        c = {"messages": previos, "tools": herramientas}
        info = contexto.preparar(self.perfil, c, archivo)
        self.assertEqual(info["abreviadas"], 1)
        gateway._historial(c["messages"])
        self.assertEqual(previos, original)
        self.assertEqual(c["messages"][-2:], original[-2:])
        resumen = json.loads(c["messages"][2]["content"])
        self.assertEqual(resumen["datos"]["vigencia"], "historica")
        self.assertEqual(resumen["datos"]["hasta_evento"], 23)
        self.assertEqual(resumen["datos"]["fecha_hecho"], "2026-03-23")
        self.assertEqual(resumen["datos"]["utilidad"], 75)
        self.assertTrue(resumen["datos"]["evidencias"][0]["contradiccion"])
        for args in [
            {"referencia": "E2"},
            {"referencia": "E1", "pagina": True},
            {"referencia": "E1", "pagina": 500},
            {"referencia": "E1", "obra": 2},
        ]:
            with self.assertRaises(ValueError):
                archivo.recuperar(args)
        paginas = [
            json.loads(archivo.recuperar({"referencia": "E1", "pagina": n + 1}))["fragmento"]
            for n in range(resumen["paginas"])
        ]
        self.assertEqual(json.loads("".join(paginas)), datos)
        for a in (archivo, contexto.ArchivoTurno([])):
            with self.assertRaises(ValueError):
                a.recuperar({"referencia": "E1"})

    def test_actas_breves_conservan_folio_y_texto_sin_repetir_datos_comunes(self):
        from test_respaldo_obra import acta

        filas = [acta("D01"), acta("D02", contradiccion=True), acta("D03", truncado=True),
                 acta("D04", contenido="texto " * 130), acta("D05", vigencia="historica")]
        filas[4]["ubicacion"]["restringida"] = True
        datos = dict(estado="verificada", evidencias=filas, otros="detalle " * 1400)
        mensaje = dict(role="tool", tool_call_id="x", content=json.dumps(dict(referencia="E1", datos=datos)))
        archivo = contexto.ArchivoTurno([])
        c = {"messages": [dict(role="user", content="Documentos"), llamadas(peticion("x", "leer")), mensaje],
             "tools": [self.catalogo["leer"].esquema("leer")]}
        info = contexto.preparar(self.perfil, c, archivo)
        self.assertEqual(info["abreviadas"], 1)
        self.assertLessEqual(info["entrada"] + info["reserva"], info["ventana"])
        resumen = json.loads(c["messages"][-1]["content"])["datos"]
        self.assertEqual(resumen["comun_a_todas_las_evidencias"]["partida"], "INST")
        self.assertNotIn("vigencia", resumen["comun_a_todas_las_evidencias"])
        documentos = resumen["evidencias"]
        self.assertEqual([d["folio"] for d in documentos], [d["folio"] for d in filas])
        self.assertEqual(documentos[0]["contenido"], filas[0]["contenido"])
        self.assertTrue(documentos[1]["contradiccion"])
        self.assertTrue(documentos[2]["truncado"])
        for doc in documentos[2:]:
            self.assertNotIn("contenido", doc)
        self.assertEqual(json.loads(mensaje["content"])["datos"], datos)

    def test_muchas_actas_se_reducen_a_localizadores_antes_de_agotar_el_contexto(self):
        from test_respaldo_obra import acta

        filas = [acta(f"D{i:02}", contenido="registro " * 50) for i in range(1, 18)]
        mensaje = dict(role="tool", tool_call_id="x",
                       content=json.dumps(dict(referencia="E1", datos=dict(evidencias=filas))))
        archivo = contexto.ArchivoTurno([])
        c = {"messages": [dict(role="user", content="Leer"), llamadas(peticion("x", "leer")), mensaje],
             "tools": [self.catalogo["leer"].esquema("leer")]}
        info = contexto.preparar(self.perfil, c, archivo)
        self.assertEqual(info["abreviadas"], 1)
        self.assertLessEqual(info["entrada"] + info["reserva"], info["ventana"])
        documentos = json.loads(c["messages"][-1]["content"])["datos"]["evidencias"]
        self.assertEqual(len(documentos), len(filas))
        self.assertTrue(all("contenido" not in f and f["fragmento"] == "F4" for f in documentos))
        self.assertIn("registro ", archivo.recuperar({"referencia": "E1"}))

    def test_revocacion_interrumpe_antes_de_reenviar(self):
        self.transportar(
            llamadas(peticion("a", "leer")), llamadas(peticion("b", contexto.RELEER, referencia="E1"))
        )
        permitido = True

        def validar():
            if not permitido:
                raise PermissionError

        eventos = harness.investigar("Dotación", [], self.catalogo, validar)
        for evento in eventos:
            if evento["tipo"] == "relectura":
                permitido = False
                break
        with self.assertRaises(PermissionError):
            list(eventos)
        self.assertEqual(len(self.envios), 2)

    def test_no_revive_un_antecedente_sin_fuente_actual(self):
        anterior = [
            {"role": "user", "content": "Entrega anterior"},
            {"role": "assistant", "content": "Entrega 2031-01-09 [E1]."},
        ]
        self.transportar(
            llamadas(peticion("a", "leer")), fin("Entrega 2031-01-09 [E1]."), fin("8 personas [E1].")
        )
        r = list(harness.investigar("¿Y ahora?", self.historial + anterior, self.catalogo, lambda: None))
        self.assertIn("correccion", [e["tipo"] for e in r])
        self.assertNotIn("2031-01-09", r[-1]["texto"])

    def test_presupuesto_irreducible_o_invalido_no_sale_a_la_red(self):
        transporte = self.transportar()
        with self.assertRaises(contexto.SinEspacio):
            gateway.turno("prueba", [{"role": "system", "content": "x" * 11000}], [])
        for opcion in ["clave privada", '{"prueba":{"ventana":true}}', '{"prueba":{"salida":{"otra":500}}}']:
            with (
                patch.dict(os.environ, ODINIA_PRESUPUESTOS=opcion),
                self.assertRaises(contexto.SinEspacio) as fallo,
            ):
                gateway.turno("prueba", [{"role": "user", "content": "Pregunta"}], [])
            self.assertNotIn(opcion, str(fallo.exception))
        transporte.assert_not_called()
