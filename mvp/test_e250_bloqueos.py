"""Reproducción sin red de las secuencias de herramientas de la evaluación E250.

Las trazas originales conservan nombres y orden de herramientas, sin argumentos.
Los dictámenes y filtros de prueba reproducen los rechazos observados.
"""

import json
import os
import unittest
from dataclasses import replace
from unittest.mock import patch

import agente_obra_nativo
import gateway
import gestion
import harness
import observabilidad
import resguardo
import test_gestion
from test_ag16 import plan
from test_fidelidad import dictamen
from test_harness import conforme, fin, llamadas, peticion

P41 = "¿Cuánto suma el costo directo registrado y pendiente del 2026-06-02?"
P50 = "¿Qué utilidad proyecta la ficha económica del cuarto corte con gastos generales?"
ARCHIVO = {
    "objetivo": "Ficha económica del cuarto corte",
    "herramientas": ["buscar_grail", "reconstruir_actas"],
    "historica": True,
    "indicador": "utilidad_clp",
}
ENTREGA = {"objetivo": "Entrega", "herramientas": ["cierre"], "indicador": "entrega"}
COSTO = {"objetivo": "Costo", "herramientas": ["cierre"], "indicador": "costo_clp"}
CIERRE = llamadas(peticion("c", "cierre"))
ACTAS = llamadas(peticion("a", "reconstruir_actas", partida="TAB"))


class Investigacion(unittest.TestCase):
    def setUp(self):
        app = self.app = test_gestion.Gestion()
        app.setUp()
        self.addCleanup(app.doCleanups)
        proyecto = test_gestion.proyecto()
        proyecto["partidas"][0]["codigo"] = "TAB"
        proyecto["partidas"][2]["pre"][0] = "TAB"
        app.api("obra", dict(accion="guardar", obra=proyecto))
        sid = gestion.sesion(app.cookie)
        self.catalogo, self.vigente = agente_obra_nativo.capacidades(sid, 1, 1)
        self.buscar = self.enterContext(
            patch("consulta_grail.buscar_obra", return_value={"estado": "sin_resultados", "evidencias": []})
        )
        self.enterContext(patch.dict(os.environ, ODINIA_TRAZAS=str(app.db.parent)))

    def ejecutar(self, pregunta, respuestas, historial=(), **opciones):
        self.eventos = []
        with patch("gateway.turno", side_effect=respuestas) as self.modelo:
            self.eventos.extend(
                harness.investigar(pregunta, historial, self.catalogo, self.vigente, **opciones)
            )
        self.traza = observabilidad._almacen(self.app.db.parent)[0]
        return self.eventos[-1]

    def test_demo_03_p41_rechazo_repetido_sin_consultar_ni_inventar(self):
        borrador = plan(dict(ARCHIVO, objetivo="Buscar el costo registrado"))
        omision = dictamen("corregir", ["O1"], errores=["omision"], fragmentos=["pendiente"])
        r = self.ejecutar(P41, [borrador, omision] * 2)
        self.assertEqual(
            [c.args[2][0]["function"]["name"] for c in self.modelo.call_args_list],
            ["delimitar_escenarios", "auditar_plan"] * 2,
        )
        self.assertEqual(self.traza["incidencias"], {"plan_invalido": 1})
        self.assertEqual(r["parcial"], "plan_invalido")
        self.assertTrue(r["aclaracion"])
        self.assertIn("pendiente", r["texto"])
        self.assertNotIn("borrador", str(self.eventos))
        self.assertFalse(r["pasos"] or r["referencias"] or r["metas"])
        self.assertFalse(resguardo.reutilizable(r))
        self.buscar.assert_not_called()

    def test_demo_05_p50_tres_busquedas_y_reconstruccion_sin_filtro(self):
        anteriores = [
            dict(role="user", content=f"¿Qué cantidad de TAB estaba validada al {fecha} y en qué unidad?")
            for fecha in ("2026-05-26", "2026-06-02", "2026-06-09", "2026-06-16")
        ]
        lecturas = [
            llamadas(peticion(str(i), "buscar_grail", consulta=q))
            for i, q in enumerate(("utilidad", "ficha económica", "cuarto corte"))
        ]
        aclarar = "¿Cuál es la fecha del cuarto corte?"
        r = self.ejecutar(P50, [plan(ARCHIVO), conforme(), *lecturas, ACTAS, fin(aclarar)], anteriores)
        self.assertEqual(self.modelo.call_count, 7)
        self.assertEqual(self.buscar.call_count, 3)
        self.assertEqual(self.traza["incidencias"], {"herramienta_rechazada": 1})
        self.assertEqual(r["parcial"], "herramienta_rechazada")
        self.assertEqual(r["referencias"], ["E1", "E2", "E3"])
        self.assertEqual(r["recuperacion"]["intentos"], 4)
        self.assertIn(aclarar, r["texto"])
        self.assertNotIn("E4", r["texto"])
        self.assertNotIn("ValueError", str(self.eventos))
        self.assertNotIn("TAB", str(self.traza))
        mensajes, ids = gateway._historial(self.modelo.call_args.args[1])
        self.assertEqual(ids, {"0", "1", "2", "a"})
        pares = [m for m in mensajes if m.get("tool_call_id") == "a"]
        (par,) = pares
        aviso = json.loads(par["content"])
        self.assertEqual(list(aviso), ["bloqueo"])
        self.assertIn("fecha_hecho", aviso["bloqueo"]["causa"])
        self.assertFalse(resguardo.reutilizable(r))

    def test_una_ultima_revision_solo_si_hay_progreso_y_quedan_rondas(self):
        pregunta = "¿Cuáles son el costo y la entrega?"
        inicial = plan(dict(COSTO, objetivo="Costo pendiente"))
        primero = dictamen("corregir", [], errores=["omision"], fragmentos=["costo", "entrega"])
        segundo = dictamen("corregir", ["O1"], errores=["omision"], fragmentos=["entrega"])
        previas = [inicial, primero, plan(COSTO), segundo]
        r = self.ejecutar(pregunta, previas, rondas=3)
        self.assertEqual(self.modelo.call_count, 4)
        self.assertEqual(r["parcial"], "plan_invalido")
        self.assertFalse(r["pasos"])
        respuestas = [
            *previas, plan(COSTO, ENTREGA), conforme(2), CIERRE,
            fin("Costo 315 CLP [E1].\nEntrega 2026-01-15 [E1]."),
        ]
        r = self.ejecutar(pregunta, respuestas, rondas=4, segundos=12)
        self.assertEqual([m["estado"] for m in r["suficiencia"]], ["confirmada", "confirmada"])
        self.assertEqual(len([e for e in self.eventos if e["tipo"] == "objetivos"]), 1)
        self.assertEqual(self.traza["correcciones"], 2)
        self.assertEqual(self.modelo.call_count, 8)
        self.assertEqual(self.modelo.call_args.args[2], [])  # Dos rondas reasignadas a plan y auditoría.
        self.assertTrue(all(c.kwargs["timeout"] <= 12 for c in self.modelo.call_args_list))

    def test_plan_vacio_se_rehace_y_requiere_auditoria(self):
        r = self.ejecutar("Entrega", [plan(), plan(ENTREGA), conforme(), CIERRE, fin("Entrega 2026-01-15 [E1].")])
        self.assertEqual(r["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual(self.modelo.call_args_list[2].args[2][0]["function"]["name"], "auditar_plan")
        r = self.ejecutar("Entrega", [plan(), plan()])
        self.assertEqual(r["parcial"], "plan_invalido")
        self.assertFalse(r["pasos"])

    def test_p41_sin_cita_pide_el_respaldo_del_objetivo_y_conserva_las_fuentes(self):
        m = dict(objetivo="Costo directo del 2026-06-02", herramientas=["consultar_administracion"])
        consulta = llamadas(peticion("c", "consultar_administracion", partida="TAB"),
                            peticion("b", "buscar_grail", consulta="costos"))
        fallo = fin("Revisar la información [E2].")
        r = self.ejecutar(P41, [plan(m), conforme(), consulta, *[fallo] * 3], rondas=2)
        self.assertEqual(r["parcial"], "rondas")
        self.assertEqual(r["suficiencia"][0]["estado"], "sin_cita")
        self.assertEqual(r["referencias"], ["E1"])
        self.assertNotIn("O1", r["texto"])
        self.assertNotIn("Falta citar", r["texto"])
        self.assertNotIn("Qué fecha", r["texto"])
        self.assertIn("documento o folio", r["texto"])
        self.assertIn(m["objetivo"], r["texto"])
        self.assertIn(harness.CIERRE_PARCIAL, [m["content"] for m in self.modelo.call_args.args[1]])

    def test_p50_sin_coincidencias_prefiere_la_pregunta_del_agente(self):
        aclarar = "¿En qué ficha puedo comprobar los gastos generales de ese corte?"
        consulta = llamadas(peticion("b", "buscar_grail", consulta="ficha económica"))
        r = self.ejecutar(P50, [
            plan(ARCHIVO), conforme(), consulta, fin("Revisar antecedentes [E1].\n" + aclarar),
        ], rondas=2)
        self.assertEqual(r["parcial"], "rondas")
        self.assertEqual(r["suficiencia"][0]["estado"], "sin_resultados")
        self.assertEqual(r["texto"], aclarar)
        self.assertEqual(r["referencias"], ["E1"])

    def test_no_copiar_citas_del_plan_ni_montos_ajenos_en_la_aclaracion(self):
        metadato = {"estado": "sin_hecho", "objetivo": "El costo es 987654 [E9]"}
        aclarar = harness._pedir_respaldo("¿Confirmas el costo 987654?", [metadato], P41)
        self.assertNotIn("987654", aclarar)
        self.assertNotIn("E9", aclarar)
        self.assertIn("documento o folio", aclarar)

    def test_parametros_invalidos_consumen_accion_sin_consulta_ni_cita(self):
        invalida = llamadas(peticion("x", "reconstruir_actas", fecha_hecho="2026-06-16"))
        r = self.ejecutar(P50, [plan(ARCHIVO), conforme(), invalida, ACTAS], max_acciones=1)
        self.assertFalse(self.modelo.call_args.args[2])
        self.assertEqual(r["parcial"], "herramienta_rechazada")
        self.assertIn("fecha de corte", r["texto"])
        self.assertEqual(r["recuperacion"]["intentos"], 0)
        self.assertFalse(r["pasos"] or r["referencias"])

    def test_consulta_rechazada_reformula_sin_devolver_argumentos_ni_reintentar(self):
        meta = dict(ENTREGA, herramientas=["reconstruir_actas", "cierre"])
        rechazada = llamadas(peticion("x", "reconstruir_actas", partida="TAB", fecha_hecho="2026-02-30"))
        r = self.ejecutar("Ver entrega", [
            plan(meta), conforme(), rechazada, CIERRE, fin("Entrega 2026-01-15 [E1]."),
        ])
        self.assertNotIn("parcial", r)
        self.assertEqual(r["referencias"], ["E1"])
        self.assertEqual(r["recuperacion"]["recuperaciones"], 1)
        self.assertEqual(r["recuperacion"]["reintentos"], 0)
        self.assertNotIn("2026-02-30", str(self.eventos) + str(self.modelo.call_args_list))
        self.assertEqual(self.traza["incidencias"], {"herramienta_rechazada": 1})

    def test_conservar_entrega_al_pedir_el_corte_para_otro_objetivo(self):
        r = self.ejecutar("Entrega y utilidad anterior", [
            plan(ENTREGA, ARCHIVO), conforme(2), CIERRE, fin("Entrega 2026-01-15 [E1]."),
            ACTAS, fin("¿Qué corte quieres comprobar?"),
        ])
        self.assertEqual(r["parcial"], "herramienta_rechazada")
        self.assertIn("2026-01-15", r["texto"])
        self.assertIn("¿Qué corte quieres comprobar?", r["texto"])
        self.assertEqual(r["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual(r["suficiencia"][1]["estado"], "sin_consulta")

    def test_aclaracion_sin_rechazo_conserva_solo_el_hallazgo_citado(self):
        r = self.ejecutar("Entrega y utilidad anterior", [
            plan(ENTREGA, ARCHIVO), conforme(2), CIERRE, fin("Entrega 2026-01-15 [E1]."),
            fin("¿Qué corte de utilidad quieres comprobar?"),
        ])
        self.assertEqual(r["parcial"], "fuentes")
        self.assertIn("2026-01-15", r["texto"])
        self.assertIn("¿Qué corte de utilidad quieres comprobar?", r["texto"])
        self.assertEqual(r["referencias"], ["E1"])

    def test_cita_invalida_aisla_la_linea_fallida_y_revalida_el_resto(self):
        fallo = fin("Entrega 2026-01-15 [E1].\nCosto inventado 987654 CLP [E8].")
        r = self.ejecutar("Costo y entrega", [plan(ENTREGA, COSTO), conforme(2), CIERRE, *[fallo] * 3], rondas=2)
        self.assertEqual(self.traza["incidencias"], {"cita_invalida": 3})
        self.assertEqual(r["parcial"], "cita_invalida")
        self.assertIn("2026-01-15", r["texto"])
        self.assertNotIn("987654", str(self.eventos))
        self.assertNotIn("[E8]", str(self.eventos))
        self.assertEqual(r["pasos"][0]["hechos"][0]["ruta"], "/entrega")
        self.assertEqual([m["estado"] for m in r["suficiencia"]], ["confirmada", "sin_hecho"])
        self.assertFalse(resguardo.reutilizable(r))

    def test_revocacion_y_privacidad_no_son_rechazos_corregibles(self):
        for error in (PermissionError("privado"), gestion.Acceso("privado"), resguardo.ContenidoReservado("privado")):
            with self.subTest(error=type(error)), patch("memoria_temporal.consultar_grail", side_effect=error):
                with self.assertRaises(type(error)):
                    self.ejecutar(P50, [plan(ARCHIVO), conforme(), ACTAS])
                self.assertNotIn("privado", str(self.eventos))
                self.assertFalse(any(e["tipo"] in ("bloqueo", "resultado") for e in self.eventos))

    def test_fuera_del_plan_tras_un_acta_detiene_todo_el_lote_y_no_reintenta(self):
        self.buscar.return_value = {
            "estado": "verificada",
            "evidencias": [{"partida": "TAB", "tipo": "acta", "fragmento": "F1"}],
        }
        # Simular solo el límite del plan, nunca una denegación de la sesión.
        def frontera():
            raise resguardo.FueraDePlan("privado")

        self.catalogo["cierre"] = replace(self.catalogo["cierre"], ejecutar=frontera)
        r = self.ejecutar(P41, [
            plan(dict(ARCHIVO, partida="TAB")), conforme(),
            llamadas(peticion("b", "buscar_grail", entidad="TAB")),
            llamadas(peticion("c", "cierre"), peticion("otra", "buscar_grail", consulta="avance")),
        ])
        self.assertEqual(self.modelo.call_count, 4)
        self.buscar.assert_called_once()
        self.assertEqual(self.eventos[-2]["datos"]["accion"], "detener")
        self.assertEqual(r["parcial"], "herramienta_rechazada")
        self.assertEqual(len(r["pasos"]), 1)
        self.assertNotIn("privado", str(self.eventos))

    def test_api_no_guarda_un_fallo_de_permisos_como_respuesta(self):
        ambito = dict(id=1, revision=1, partida="TAB")
        cursor = self.app.api("agentes", dict(ambito, accion="ver"))["cursor"]
        b = dict(ambito, cursor=cursor, accion="chat", pregunta=P50, proveedor="prueba", consentimiento=True)
        with (
            patch("gateway.opciones", return_value=[dict(id="prueba")]),
            patch("gateway.turno", side_effect=[plan(ARCHIVO), conforme(), ACTAS]),
            patch("memoria_temporal.consultar_grail", side_effect=PermissionError("privado")),
        ):
            r = self.app.api("agentes", b, 403)
        self.assertNotIn("privado", str(r))
        self.assertFalse(self.app.api("agentes", dict(ambito, accion="ver"))["chat"])
