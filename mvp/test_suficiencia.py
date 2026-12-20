import json
import unittest
from unittest.mock import Mock, patch

import harness
import herramienta_grail
from test_harness import conforme, fin, llamadas, peticion


def plan(*metas):
    return llamadas(peticion("inicio", "delimitar_escenarios", personas=[], metas=list(metas)))


def buscar(q):
    return llamadas(peticion("x", "buscar_grail", consulta=q))


def memoria(*filas, estado="verificada"):
    return {"estado": estado, "evidencias": list(filas)}


def meta(**extra):
    return {"objetivo": "Dotación en terreno", "herramientas": ["buscar_grail"], "partida": "P165", **extra}


class Suficiencia(unittest.TestCase):
    def setUp(self):
        self.leer = Mock()
        self.vacio = memoria(estado="sin_resultados")
        self.ocho = {"partida": "P165", "personas": 8, "corte": "2030-04-15"}
        self.m = meta(indicador="personas")
        self.fecha = {"objetivo": "Plazo de entrega", "herramientas": ["cierre"], "indicador": "entrega"}
        self.catalogo = {
            "buscar_grail": herramienta_grail.herramienta(self.leer, lambda: None),
            "cierre": harness.Herramienta(
                "Cierre", {}, (), lambda: {"entrega": "2030-09-04", "atraso": 4}, "C01"
            ),
        }

    def ejecutar(self, *respuestas, control=lambda: None, **kw):
        metas = json.loads(respuestas[0]["tool_calls"][0]["function"]["arguments"])["metas"]
        secuencia = [respuestas[0], conforme(len(metas)), *respuestas[1:]]
        with patch("gateway.turno", side_effect=secuencia) as modelo:
            eventos = list(harness.investigar("Consulta", [], self.catalogo, control, **kw))
        self.modelo = modelo
        self.eventos = eventos
        return eventos[-1]

    def test_reformular_y_no_repetir(self):
        self.leer.side_effect = [self.vacio, memoria(self.ocho)]
        res = self.ejecutar(
            plan(self.m),
            buscar("personal"),
            buscar(" Personal "),
            buscar("dotación"),
            fin("P165 tiene 8 personas [E2]."),
        )
        self.assertEqual(self.leer.call_count, 2)
        self.assertIn("Reformula", self.modelo.call_args_list[3].args[1][-1]["content"])
        self.assertEqual(res["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual(res["referencias"], ["E2"])
        self.assertEqual(res["pasos"][1]["hechos"][0]["ruta"], "/evidencias/0/personas")

    def test_orden_inexistente_y_fecha_comprobada(self):
        self.leer.side_effect = [memoria(dict(self.ocho, orden="OC-7770")), self.vacio]
        orden = meta(identificador="OC-777")
        res = self.ejecutar(
            plan(orden, self.fecha),
            buscar("OC-777"),
            fin("La orden no existe [E1]."),
            llamadas(peticion("a", "cierre"), peticion("b", "buscar_grail", entidad="OC-777")),
            fin("La orden nunca existió [E3]. Entrega 2030-09-04 [E2]."),
            max_acciones=3,
        )
        self.assertEqual(res["parcial"], "acciones")
        self.assertIn("2030-09-04", res["texto"])
        self.assertNotIn("nunca", res["texto"])
        self.assertEqual([m["estado"] for m in res["suficiencia"]], ["sin_resultados", "confirmada"])
        self.assertEqual(self.modelo.call_args.args[2], [])

    def test_cita_vacia_no_cubre_segundo_objetivo(self):
        self.leer.return_value = memoria(self.ocho)
        res = self.ejecutar(
            plan(self.m, self.fecha),
            buscar("dotación"),
            fin("8 personas [E1]"),
            llamadas(peticion("c", "cierre")),
            fin("8 personas [E1]. Entrega 2030-09-04 [E2]."),
        )
        self.assertEqual(len(res["suficiencia"]), 2)
        self.assertNotIn("parcial", res)
        self.assertTrue(any(e["tipo"] == "correccion" for e in self.eventos))

    def test_otra_partida_indicador_o_fila_no_cubre(self):
        self.leer.return_value = memoria(self.ocho, {"partida": "P123", "personas": 12})
        res = self.ejecutar(
            plan(self.m), buscar("dotación"), fin("12 personas [E1]"), fin("8 personas [E1]"), rondas=2
        )
        self.assertEqual(res["texto"], "8 personas [E1]")
        self.assertTrue(any(e["tipo"] == "correccion" for e in self.eventos))
        res = self.ejecutar(
            plan(self.fecha),
            llamadas(peticion("a", "cierre")),
            fin("Atraso 4 días [E1]"),
            fin("Entrega 2030-09-04 [E1]"),
            rondas=2,
        )
        self.assertIn("2030-09-04", res["texto"])

    def test_contradiccion_historica_y_parcial(self):
        for datos, clave in [
            (memoria(self.ocho, dict(self.ocho, personas=12)), "contradiccion"),
            (memoria(dict(self.ocho, vigencia="historica")), "historica"),
            (dict(memoria(self.ocho, estado="parcial"), pendientes=1), "sincronizacion"),
            (memoria(self.ocho, estado="parcial"), "no_disponible"),
            (memoria(estado="pendiente"), "sincronizacion"),
        ]:
            with self.subTest(clave=clave):
                self.leer.return_value = datos
                res = self.ejecutar(plan(self.m), buscar("dotación"), fin("Todo en orden [E1]."), rondas=2)
                self.assertEqual(res["suficiencia"][0]["estado"], clave)
                self.assertNotIn("Todo en orden", res["texto"])

    def test_limite_de_tiempo_y_revocacion(self):
        tiempo = [0]

        def avanzar(*args, **kwargs):
            tiempo[0] += 2
            return fin("Todo en orden [E1].")

        def responder(*args, **kwargs):
            if self.leer.called:
                return avanzar()
            return next(turnos)

        self.leer.return_value = self.vacio
        turnos = iter([plan(self.m), conforme(), buscar("personal")])
        with (
            patch("gateway.turno", side_effect=responder),
            patch("harness.time.monotonic", side_effect=lambda: tiempo[0]),
        ):
            res = list(harness.investigar("Consulta", [], self.catalogo, lambda: None, segundos=1))[-1]
            self.assertEqual(res["parcial"], "tiempo")
            self.assertNotIn("Todo en orden", res["texto"])
        self.leer.reset_mock()

        def revocado():
            if self.leer.called:
                raise PermissionError()

        with self.assertRaises(PermissionError):
            self.ejecutar(plan(self.m), buscar("consulta"), control=revocado)

    def test_una_frase_no_contesta_dos_metas_cualitativas(self):
        self.leer.return_value = memoria(self.ocho)
        res = self.ejecutar(
            plan(meta(), meta(objetivo="Productividad")),
            buscar("avance"),
            fin("Dotación consultada [E1]."),
            fin("Dotación de 8 personas [E1].\nFalta verificar la productividad [E1]."),
            rondas=2,
        )
        self.assertTrue(any(e["tipo"] == "correccion" for e in self.eventos))
        self.assertIn("productividad", res["texto"])

    def test_solicitud_explicita_de_linea_base(self):
        self.leer.return_value = memoria(dict(self.ocho, tipo="Línea base"))
        res = self.ejecutar(
            plan(dict(self.m, historica=True)), buscar("original"), fin("Dotación original 8 personas [E1].")
        )
        self.assertEqual(res["suficiencia"][0]["estado"], "confirmada")

    def test_ordenes_con_estados_incompatibles(self):
        self.leer.return_value = memoria(
            *[dict(self.ocho, orden="OC-7", estado=e) for e in ("aprobada", "pendiente")]
        )
        res = self.ejecutar(
            plan(meta(identificador="OC-7")), buscar("OC-7"), fin("La compra puede seguir [E1]."), rondas=2
        )
        self.assertEqual(res["suficiencia"][0]["estado"], "contradiccion")
        self.assertNotIn("puede seguir", res["texto"])

    def test_sin_resultados_sin_cita_valida(self):
        self.leer.return_value = self.vacio
        res = self.ejecutar(
            plan(meta(identificador="OC-7")),
            buscar("OC-7"),
            *[fin("La orden OC-7 existe [E1].")] * 3,
            rondas=2,
        )
        self.assertEqual(res["parcial"], "rondas")
        self.assertNotIn("existe", res["texto"])

    def test_cotizacion_de_ocho_no_cubre_utilidad_de_diez(self):
        self.catalogo["simular_dotacion"] = harness.Herramienta(
            "Equipo",
            {"personas": {"type": "integer", "minimum": 8, "maximum": 10, "enum": [8, 10]}},
            ("personas",),
            lambda personas: {
                "personas": personas,
                "utilidad": 120 if personas == 8 else None,
                "cotizacion_disponible": personas == 8,
                "atraso": 2,
            },
            "S05",
        )
        metas = [
            {"objetivo": k, "herramientas": ["simular_dotacion"], "indicador": k}
            for k in ("atraso", "utilidad")
        ]
        for solicitadas in [[10], [8, 10]]:
            with self.subTest(solicitadas=solicitadas):
                res = self.ejecutar(
                    llamadas(peticion("p", "delimitar_escenarios", personas=solicitadas, metas=metas)),
                    llamadas(
                        peticion("a", "simular_dotacion", personas=8),
                        peticion("b", "simular_dotacion", personas=10),
                    ),
                    fin(
                        "8 personas, atraso 2 días. Utilidad CLP 120 [E1].\n10 personas, atraso 2 días [E2]."
                    ),
                    rondas=2,
                )
                self.assertEqual(res["suficiencia"][1]["estado"], "sin_cotizacion")
                self.assertEqual(res["suficiencia"][1]["referencias"], ["E2"])
                self.assertIn("10 personas, atraso 2 días", res["texto"])

    def test_clasificacion_recuperada_con_cita_rechazada(self):
        import suficiencia

        paso = dict(solicitud=dict(herramienta="ranking_partidas", referencia="E1",
                                   argumentos={"indicador": "desvio_clp"}),
                    datos={"RANK": dict(corte="2030-04-15", unidad="CLP",
                                        partidas=[dict(partida="P023", desvio_clp=3000),
                                                  dict(partida="P030", desvio_clp=0)])})
        balance = [dict(id="O1", estado="recuperada", referencias=["E1"], detalle="Fuente localizada")]
        texto = suficiencia.informe(balance, {}, pasos=[paso])
        self.assertIn("P023, 3000 CLP [E1]", texto)
        self.assertIn("P030, 0 CLP [E1]", texto)
        self.assertNotIn("Fuente localizada", texto)

    def test_informe_mixto_conserva_frases_sin_duplicar_el_mismo_cierre(self):
        import suficiencia

        balance = [
            {"id": "O1", "estado": "confirmada", "referencias": ["E1"], "detalle": "Con respaldo"},
            {"id": "O2", "estado": "confirmada", "referencias": ["E1"], "detalle": "Con respaldo"},
            {"id": "O3", "estado": "sin_resultados", "referencias": ["E2"], "detalle": "Sin coincidencias"},
        ]
        hechos = {"1": [{"indicador": "entrega", "valor": "2030-09-02"}]}
        for texto in ["Entrega 2030-09-02 [E1]. Sin fundamento [E2].", "Revisar alternativas [E1][E2]."]:
            salida = suficiencia.informe(balance, hechos, texto)
            self.assertEqual(salida.count("2030-09-02"), 1)
            self.assertNotIn("Sin fundamento", salida)
            self.assertIn("Sin coincidencias", salida)
