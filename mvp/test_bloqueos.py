"""AG25. Fallos controlados en el ciclo completo, sin red ni datos del servidor."""

import json
import unittest
from unittest.mock import Mock, patch

import bloqueos
import gateway
import harness
import herramienta_grail
import supervisor_grail
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import memoria, meta, plan

PREGUNTA = "¿Qué dotación tuvo P165?"
META = meta(indicador="personas")
OCHO = memoria({"partida": "P165", "personas": 8, "corte": "2030-04-15"})
RESPUESTA = fin("En P165 hubo 8 personas [E1].")
PRIVADO = "dato-de-diagnostico-privado"


def buscar(id_, **filtros):
    return llamadas(peticion(id_, "buscar_grail", **filtros))


class Recuperar(unittest.TestCase):
    def setUp(self):
        self.leer = Mock(return_value=OCHO)
        self.cierre = Mock(return_value={"personas": 8})
        self.catalogo = {
            "buscar_grail": herramienta_grail.herramienta(self.leer, lambda: None),
            "cierre": harness.Herramienta("Consultar cierre", {}, (), self.cierre, "C01"),
        }
        self.ahora = 0
        self.enterContext(patch("harness.time.monotonic", side_effect=lambda: self.ahora))
        self.espera = self.enterContext(patch("bloqueos.time.sleep", side_effect=self.avanzar))

    def avanzar(self, segundos):
        self.ahora += segundos

    def ejecutar(self, *respuestas, control=lambda: None, **opciones):
        self.eventos = []
        with patch("gateway.turno", side_effect=respuestas) as self.modelo:
            self.eventos.extend(harness.investigar(PREGUNTA, [], self.catalogo, control, **opciones))
        return self.eventos[-1]

    def avisos(self):
        return [e["datos"] for e in self.eventos if e["tipo"] == "bloqueo"]

    @patch("supervisor_grail.habilitado", None)
    def test_memoria_desactivada_no_espera_ni_oculta_el_motivo(self):
        supervisor_grail.configurar(False)
        self.leer.return_value = memoria(estado="pendiente")
        r = self.ejecutar(plan(META), conforme(), buscar("x"), fin("No hubo personal [E1]."))
        self.espera.assert_not_called()
        self.assertEqual(self.leer.call_count, 1)
        self.assertEqual(self.avisos()[0]["codigo"], "memoria_desactivada")
        self.assertEqual(r["suficiencia"][0]["estado"], "memoria_desactivada")
        self.assertIn("Memoria documental desactivada", r["texto"])
        self.assertNotRegex(r["texto"], "Sincronización pendiente|No hubo personal")
        self.assertTrue(r["pasos"][0]["datos"]["GRAIL"]["memoria_desactivada"])

    @patch("supervisor_grail.habilitado", False)
    def test_desactivada_conserva_lecturas_y_distingue_escritura_real(self):
        parcial = dict(OCHO, pendientes=1, estado="parcial")
        for rol in ("buscar_grail", "reconstruir_actas", "conciliar_inventario", "consultar_avance_corte", "consultar_parte_personal"):
            self.assertEqual(bloqueos.clasificar(rol, memoria(estado="pendiente")), "memoria_desactivada")
        self.assertEqual(bloqueos.clasificar("buscar_grail", parcial), "memoria_desactivada")
        self.assertEqual(bloqueos.clasificar("buscar_grail", dict(parcial, escribiendo=True)), "sincronizacion")
        self.assertIsNone(bloqueos.clasificar("buscar_grail", OCHO))
        self.assertIsNone(bloqueos.clasificar("cierre", {"pendientes": 1}))
        self.assertEqual(bloqueos.clasificar("buscar_grail", dict(parcial, filtrado=True)), "filtrado")

    @patch("supervisor_grail.habilitado", False)
    def test_memoria_desactivada_permite_confirmar_con_el_cierre(self):
        self.leer.return_value = memoria(estado="pendiente")
        r = self.ejecutar(
            plan(dict(META, herramientas=["buscar_grail", "cierre"])),
            conforme(), buscar("x"), llamadas(peticion("c", "cierre")), fin("8 personas [E2]."),
        )
        self.espera.assert_not_called()
        self.assertEqual(self.avisos()[0]["alternativas"], ["cierre"])
        self.assertEqual(r["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual(r["referencias"], ["E2"])

    @patch("supervisor_grail.habilitado", True)
    def test_sincronizacion_reintenta_una_vez_y_conserva_pares(self):
        self.leer.side_effect = [memoria(estado="pendiente"), OCHO]
        r = self.ejecutar(plan(META), conforme(), buscar("x", entidad="P165"), RESPUESTA, max_acciones=2)
        self.assertEqual(self.leer.call_count, 2)
        self.assertEqual(len(r["pasos"]), 1)
        self.assertEqual(r["referencias"], ["E1"])
        self.assertEqual(self.avisos()[0]["accion"], "esperar_y_reintentar")
        self.assertEqual(
            r["recuperacion"],
            {
                "intentos": 2,
                "reintentos": 1,
                "recuperaciones": 1,
                "duplicadas_evitadas": 0,
                "espera_ms": 100,
                "duracion_ms": 100,
                "bloqueos": 1,
            },
        )
        mensajes, ids = gateway._historial(self.modelo.call_args.args[1])
        self.assertEqual(ids, {"x"})
        self.assertEqual(len([m for m in mensajes if m["role"] == "tool"]), 1)
        self.assertEqual(self.modelo.call_args.args[2], [])

    def test_pagina_siguiente_sin_reintentar_ni_confundir_el_cursor_con_un_hecho(self):
        otras = [{"partida": "P040", "personas": 2}] * 5
        self.leer.side_effect = [dict(memoria(*otras), parcial=True, truncamiento="filas", siguiente=5), OCHO]
        r = self.ejecutar(plan(META), conforme(), buscar("x", limite=5), buscar("y", limite=5, desde=5),
                          fin("En P165 hubo 8 personas [E2]."))
        self.espera.assert_not_called()
        self.assertEqual(r["referencias"], ["E2"])
        self.assertEqual(self.avisos(), [])
        self.assertEqual(r["recuperacion"]["reintentos"], 0)
        self.assertEqual(self.leer.call_args.kwargs, dict(limite=5, desde=5))

    def test_acta_sin_hechos_no_recomienda_esperar(self):
        self.leer.return_value = dict(memoria(estado="sin_resultados"), sin_hechos=True)
        r = self.ejecutar(plan(META), conforme(), buscar("x"), fin("No hubo personal [E1]."), rondas=2)
        self.espera.assert_not_called()
        self.assertEqual(r["suficiencia"][0]["estado"], "sin_hechos")
        self.assertEqual(self.avisos()[0]["codigo"], "sin_hechos")
        self.assertNotRegex(r["texto"].lower(), "sincroniza|espera|no hubo")

    def test_agota_espera_y_termina_parcial_sin_concluir_ausencia(self):
        self.leer.return_value = memoria(estado="pendiente")
        r = self.ejecutar(plan(META), conforme(), buscar("x"), fin("No hubo personal [E1]."))
        self.assertEqual(self.modelo.call_count, 4)
        self.assertEqual(self.leer.call_count, 2)
        self.espera.assert_called_once()
        self.assertEqual([a["reintentable"] for a in self.avisos()], [True, False])
        self.assertEqual(r["parcial"], "fuentes")
        self.assertEqual(r["recuperacion"]["recuperaciones"], 0)
        self.assertEqual(r["suficiencia"][0]["estado"], "sincronizacion")
        self.assertNotIn("No hubo", r["texto"])

    def test_cupo_del_lote_reservado_sin_referencia_ficticia(self):
        self.leer.side_effect = TimeoutError(PRIVADO)
        r = self.ejecutar(
            plan(dict(META, herramientas=["buscar_grail", "cierre"])),
            conforme(),
            llamadas(peticion("x", "buscar_grail"), peticion("c", "cierre")),
            fin("Dotación de 8 personas [E2]."),
            max_acciones=2,
        )
        self.espera.assert_not_called()
        self.assertEqual(r["recuperacion"]["intentos"], 2)
        self.assertEqual(r["referencias"], ["E2"])
        self.assertEqual(r["pasos"][0]["datos"]["GRAIL"]["estado"], "no_disponible")
        self.assertEqual(self.avisos()[0]["alternativas"], ["cierre"])
        self.assertNotIn(PRIVADO, str(self.modelo.call_args_list) + str(self.eventos))

    def test_no_repetir_busqueda_vacia_reformular_y_recuperar(self):
        self.leer.side_effect = [memoria(estado="sin_resultados"), OCHO]
        r = self.ejecutar(
            plan(META),
            conforme(),
            buscar("x", entidad="P165", consulta="Personal"),
            buscar("y", entidad=" p165 ", consulta="  personal "),
            buscar("z", consulta="cuadrilla"),
            fin("8 personas en P165 [E2]."),
        )
        self.espera.assert_not_called()
        self.assertEqual([a["codigo"] for a in self.avisos()], ["sin_resultados", "duplicada"])
        self.assertEqual(self.leer.call_count, 2)
        self.assertEqual(r["recuperacion"]["duplicadas_evitadas"], 1)
        self.assertEqual(r["recuperacion"]["recuperaciones"], 1)
        self.assertEqual(r["referencias"], ["E2"])
        mensajes, ids = gateway._historial(self.modelo.call_args.args[1])
        self.assertEqual(ids, {"x", "y", "z"})
        detalles = [json.loads(m["content"]) for m in mensajes if m["role"] == "tool"]
        self.assertEqual(detalles[1], {"bloqueo": self.avisos()[1]})

    def test_indisponible_usa_solo_alternativa_autorizada_y_pertinente(self):
        self.leer.return_value = memoria(estado="no_disponible")
        self.catalogo["otra"] = self.catalogo["cierre"]
        r = self.ejecutar(
            plan(dict(META, herramientas=["buscar_grail", "cierre"])),
            conforme(),
            buscar("x"),
            llamadas(peticion("c", "cierre")),
            fin("8 personas [E2]."),
        )
        self.assertEqual(self.avisos()[0]["accion"], "otra_fuente")
        self.assertEqual(self.avisos()[0]["alternativas"], ["cierre"])
        self.assertEqual(r["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual(r["recuperacion"]["recuperaciones"], 1)
        self.espera.assert_not_called()

    def test_filtro_invalido_se_corrige_antes_de_leer(self):
        r = self.ejecutar(
            plan(META),
            conforme(),
            buscar("x", limite=99, consulta=PRIVADO),
            buscar("y", limite=2),
            RESPUESTA,
        )
        self.assertEqual(self.avisos()[0]["accion"], "corregir_filtros")
        self.assertEqual(self.leer.call_count, 1)
        self.assertEqual(r["recuperacion"]["intentos"], 1)
        self.assertNotIn(PRIVADO, str(self.modelo.call_args_list) + str(self.eventos))
        gateway._historial(self.modelo.call_args.args[1])

    def test_error_de_valor_sin_mensaje_crudo_puede_pedir_aclaracion(self):
        self.leer.side_effect = ValueError(PRIVADO)
        r = self.ejecutar(
            plan(META), conforme(), buscar("x"), fin("¿Qué código de partida quieres verificar?")
        )
        self.assertTrue(r["aclaracion"])
        self.assertEqual(self.avisos()[0]["codigo"], "filtros_invalidos")
        self.assertNotIn(PRIVADO, str(self.eventos) + str(self.modelo.call_args_list))
        self.assertEqual(r["pasos"], [])

    def test_ambito_invalido_no_admite_recuperacion(self):
        self.catalogo["buscar_grail"] = herramienta_grail.herramienta(
            self.leer, lambda: None, alias=["obra_1"]
        )
        for filtro in [
            {"fuente": "obra_2"},
            {"fuente": "obra_1", "sid": "x"},
            {"fuente": "obra_1", "obra": 4},
        ]:
            with self.subTest(filtro=filtro), self.assertRaises(ValueError):
                self.ejecutar(plan(META), conforme(), buscar("x", **filtro))
            self.leer.assert_not_called()
            self.assertFalse(self.avisos())

    def test_revocacion_en_espera_impide_segunda_lectura(self):
        def controlar():
            if self.ahora:
                raise PermissionError(PRIVADO)

        self.leer.side_effect = TimeoutError(PRIVADO)
        with self.assertRaises(PermissionError):
            self.ejecutar(plan(META), conforme(), buscar("x"), control=controlar)
        self.assertEqual(self.leer.call_count, 1)
        self.assertEqual(self.modelo.call_count, 3)
        self.assertNotIn(PRIVADO, str(self.eventos))

    def test_tiempo_insuficiente_para_esperar(self):
        self.leer.side_effect = ConnectionError(PRIVADO)
        r = self.ejecutar(
            plan(META),
            conforme(),
            buscar("x"),
            fin("No pude consultar [E1]."),
            segundos=bloqueos.ESPERA / 2,
        )
        self.assertEqual(r["parcial"], "fuentes")
        self.assertEqual(r["recuperacion"]["intentos"], 1)
        self.espera.assert_not_called()

    def test_herramienta_sin_marca_no_se_repite(self):
        self.cierre.side_effect = TimeoutError(PRIVADO)
        r = self.ejecutar(
            plan(dict(META, herramientas=["cierre", "buscar_grail"])),
            conforme(),
            llamadas(peticion("c", "cierre")),
            buscar("x"),
            RESPUESTA,
        )
        self.assertEqual(self.cierre.call_count, 1)
        self.assertEqual(r["recuperacion"]["reintentos"], 0)
        self.assertEqual(r["referencias"], ["E1"])
        self.espera.assert_not_called()

    def test_proveedor_limitado_en_plan_y_auditoria_no_publica_resultado(self):
        for previas in [[], [plan(META)], [plan(META), conforme()]]:
            with self.subTest(previas=previas), self.assertRaises(ValueError):
                self.ejecutar(*previas, gateway.LimiteProveedor(PRIVADO))
            self.assertNotIn("resultado", [e["tipo"] for e in self.eventos])
            self.assertEqual(self.avisos()[0]["codigo"], "limite_proveedor")
            self.leer.assert_not_called()
            self.assertNotIn(PRIVADO, str(self.eventos))

    def test_proveedor_interrumpido_despues_de_consultar(self):
        for exc in (gateway.LimiteProveedor, gateway.InterrupcionProveedor):
            with self.subTest(exc=exc):
                r = self.ejecutar(plan(META), conforme(), buscar("x"), exc(PRIVADO))
                self.assertEqual(self.modelo.call_count, 4)
                self.assertEqual(r["parcial"], "proveedor")
                self.assertEqual(r["suficiencia"][0]["estado"], "recuperada")
                self.assertEqual(r["recuperacion"]["recuperaciones"], 0)
                self.assertNotIn(PRIVADO, str(self.eventos))

    def test_http_no_repite_post_ni_lee_diagnostico(self):
        for codigo, esperada in [
            (429, gateway.LimiteProveedor),
            (503, gateway.InterrupcionProveedor),
            (403, gateway.NoDisponible),
        ]:
            with self.subTest(codigo=codigo), patch("gateway.http.client.HTTPConnection") as abrir:
                res = abrir.return_value.getresponse.return_value
                res.status = codigo
                res.read.return_value = PRIVADO.encode()
                with self.assertRaises(esperada) as error:
                    gateway._enviar(gateway.urlsplit("http://127.0.0.1/v1"), {}, b"{}", 1)
                self.assertNotIn(PRIVADO, str(error.exception))
                abrir.return_value.request.assert_called_once()
                res.read.assert_not_called()

    def test_lectura_filtrada_por_privacidad_no_activa_espera(self):
        self.leer.return_value = dict(memoria(OCHO["evidencias"][0], estado="parcial"), filtrado=True)
        r = self.ejecutar(plan(META), conforme(), buscar("x"), fin("Hubo 8 personas [E1]."))
        self.espera.assert_not_called()
        self.assertEqual(self.leer.call_count, 1)
        self.assertEqual(r["suficiencia"][0]["estado"], "no_disponible")
        self.assertNotIn("Hubo 8", r["texto"])

    def test_dos_fallos_transitorios_no_generan_dos_esperas(self):
        self.leer.side_effect = [TimeoutError(PRIVADO), ConnectionError(PRIVADO)]
        r = self.ejecutar(plan(META), conforme(), buscar("x"), fin("Fuente interrumpida [E1]."))
        self.espera.assert_called_once()
        self.assertEqual(r["recuperacion"]["reintentos"], 1)
        self.assertEqual(r["suficiencia"][0]["estado"], "no_disponible")
        self.assertNotIn(PRIVADO, str(self.eventos))

    def test_sin_cotizacion_conserva_alternativas_por_consultar(self):
        self.catalogo["simular_dotacion"] = harness.Herramienta(
            "Equipo",
            {"personas": {"type": "integer", "minimum": 8, "maximum": 10, "enum": [8, 10]}},
            ("personas",),
            lambda personas: {
                "personas": personas,
                "utilidad": None if personas == 10 else 50,
                "cotizacion_disponible": personas == 8,
            },
            "S05",
        )
        meta_costo = {
            "objetivo": "comparar utilidad",
            "herramientas": ["simular_dotacion"],
            "indicador": "utilidad",
        }
        r = self.ejecutar(
            llamadas(peticion("p", "delimitar_escenarios", personas=[10, 8], metas=[meta_costo])),
            conforme(),
            llamadas(peticion("x", "simular_dotacion", personas=10)),
            llamadas(peticion("y", "simular_dotacion", personas=8)),
            fin("10 personas [E1]. 8 personas, utilidad 50 CLP [E2]."),
        )
        self.assertTrue(self.modelo.call_args_list[3].args[2])
        self.assertFalse(self.modelo.call_args_list[4].args[2])
        self.assertEqual(self.avisos()[0]["codigo"], "sin_cotizacion")
        self.assertEqual(r["parcial"], "fuentes")
        self.assertEqual(len(r["pasos"]), 2)
        self.assertEqual(r["recuperacion"]["reintentos"], 0)
