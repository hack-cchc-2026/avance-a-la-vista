"""AG24. La fecha civil del acta y el momento de registro pueden diferir."""

import asyncio
import importlib.util
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import agente_obra_nativo
import agentes_obra
import consulta_grail
import gestion
import grail_obras
import indice_costo
import indice_obra
import memoria_temporal
import obras
import productividad
import test_agentes_obra
import test_gestion
import test_mvp
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan


class Memoria(unittest.TestCase):
    def setUp(self):
        self.t = test_agentes_obra.Agentes()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.api = self.t.api
        self.sid = gestion.sesion(self.t.app.cookie)
        self.api(
            "obra",
            {
                "id": 1,
                "revision": 1,
                "accion": "guardar",
                "obra": test_gestion.proyecto(),
                "corte": "2026-01-10",
            },
        )
        self.t.base["revision"] = 2

    def consultar(self, clase="hechos", accion="leer", code=200, **kw):
        return self.api("memoria", dict(self.t.base, clase=clase, accion=accion, **kw), code)

    def acta(self, valor, dia="2026-01-10", **kw):
        return self.t.escribir(
            "acta",
            archivo=test_mvp.file("lista.txt", f"A. Terreno confirma {valor} personas.".encode()),
            corte=dia,
            **kw,
        )["cursor"]

    def prometer(self):
        return self.t.escribir(
            "promesa",
            meta="2026-01-15",
            responsable="Equipo",
            evidencia="Folio privado",
            productividad={"tipo": "Estructuras", "previo": "2", "meta": "1"},
        )["abierta"]

    def anular(self, evento, code=200):
        return self.t.escribir("anulacion", code, acta=evento, motivo="Folio privado anulado")

    def test_primera_emision_sin_actas(self):
        with closing(gestion.conectar()) as con:
            self.assertEqual(memoria_temporal.limite_emision(con, 999)["hasta_evento"], 0)
        p = self.prometer()
        self.acta(9)
        self.assertFalse(self.consultar(al_emitir=p["id"])["actas"])
        self.assertTrue(self.consultar()["actas"])
        # Compatibilidad con una emisión heredada sin máximo persistido.
        registros = self.t.ver()["registros"]
        promesa = next(r for r in registros if r["id"] == p["id"])
        promesa["datos"]["conocimiento"]["hasta_evento"] = None
        self.assertFalse(memoria_temporal.reconstruir(registros, al_emitir=p["id"])["actas"])

    def test_al_emitir_excluye_futuro_y_acta_tardia(self):
        original = self.acta(8)
        self.acta(11, "2026-01-17")
        futuro = self.acta(12, "2026-01-17")
        promesa = self.prometer()
        congelado = promesa["datos"]
        self.assertEqual(congelado["conocimiento"]["hasta_evento"], futuro)
        for d in (congelado, congelado["costo"], congelado["productividad"]):
            self.assertEqual(d["variables"][-1], 0)
        tardia = self.acta(15)
        disputa = self.consultar(fecha_hecho="2026-01-10")
        self.assertEqual(disputa["contradicciones"][0]["fuentes"], [original, tardia])
        correccion = self.acta(10, sustituye=tardia)
        self.assertEqual(
            self.consultar(fecha_hecho="2026-01-10", hasta_evento=tardia), dict(disputa, hasta_evento=tardia)
        )
        corregida = self.consultar(fecha_hecho="2026-01-10")
        self.assertEqual([a["evento"] for a in corregida["actas"]], [correccion, original])
        self.anular(correccion)
        self.anular(correccion, 422)
        self.anular(tardia, 422)
        gestion.preparar()
        posterior = self.consultar(fecha_hecho="2026-01-10")
        self.assertFalse(posterior["contradicciones"])
        self.assertEqual([a["evento"] for a in posterior["actas"]], [original])
        self.assertEqual([a["tipo"] for a in posterior["cambios"]], ["anulacion", "acta"])
        anterior = self.consultar(al_emitir=promesa["id"])
        self.assertEqual(anterior["actas"], posterior["actas"])
        self.assertFalse(anterior["contradicciones"] or anterior["cambios"])
        self.assertEqual(self.t.ver()["abierta"]["datos"], congelado)
        eventos = self.consultar("episodios")["episodios"]
        self.assertNotIn("privado", str(eventos))
        self.assertIn(tardia, [e["evento"] for e in eventos])

    def test_instante_de_conocimiento_y_aislamiento(self):
        a, b = self.acta(8), self.acta(9)
        with closing(gestion.conectar()) as con, con:
            con.execute("UPDATE memoria_obra SET fecha='2026-01-11 09:10:00' WHERE id=?", (a,))
            con.execute("UPDATE memoria_obra SET fecha='2026-01-15 09:10:00' WHERE id=?", (b,))
        corte = self.consultar(conocido_hasta="2026-01-11T09:10:00Z")
        self.assertEqual([r["evento"] for r in corte["actas"]], [a])
        self.assertEqual(corte["actas"][0]["conocido_en"], "2026-01-11T09:10:00Z")
        self.assertFalse(self.consultar(partida="B")["actas"])
        for kw in (
            {"hasta_evento": b, "partida": "B"},
            {"hasta_evento": True},
            {"fecha_hecho": "2026-02-31"},
            {"al_emitir": a},
            {"conocido_hasta": "2026-01-11T09:10:00"},
        ):
            self.consultar(code=422, **kw)
        self.t.base.update(id=2, revision=1)
        sur = self.acta(27)
        self.assertEqual([r["evento"] for r in self.consultar()["actas"]], [sur])
        self.consultar(code=422, hasta_evento=a)
        self.anular(a, 422)
        self.anular(sur)
        self.assertFalse(self.consultar()["actas"])
        self.assertEqual(len(self.consultar(id=1, revision=2)["actas"]), 2)

    def test_cierres_cargados_despues_de_la_emision_no_entran_en_el_entrenamiento(self):
        p = self.prometer()
        with closing(gestion.conectar()) as con, con:
            hasta = p["id"]
            for t, d in [
                ("resultado", {"fecha": "2026-01-13", "estado": "cumplida"}),
                ("costo_final", {"real": 83}),
                ("productividad", {"cumple": True, "error": 0}),
            ]:
                agentes_obra.registrar(
                    con, 1, 3, "A", "prueba", t, dict(d, corte="2026-01-14", promesa=p["id"])
                )
            self.assertEqual(len(indice_obra.historial(con, 1)), 1)
            self.assertEqual(indice_obra.historial(con, 1, hasta_evento=hasta), [])
            self.assertEqual(indice_obra.historial(con, 1, antes_de="2026-01-14"), [])
            self.assertEqual(len(indice_obra.historial(con, 1, antes_de="2026-01-15")), 1)
            self.assertEqual(len(indice_costo.historial(con, 1)), 1)
            self.assertEqual(indice_costo.historial(con, 1, hasta_evento=hasta), [])
            clave = ("Estructuras", "un")
            self.assertTrue(productividad.grupos(con, 1)[clave][0]["medicion"])
            self.assertIsNone(productividad.grupos(con, 1, hasta_evento=hasta)[clave][0]["medicion"])

    def editor(self):
        u = {
            "nombre": "Inspección",
            "usuario": "editor",
            "clave": "clave de prueba",
            "rol": "editor",
            "activa": True,
            "obras": [1],
        }
        self.api("usuario", u)
        self.api("entrar", u)

    def turno_confirmado(self, pregunta):
        self.t.preguntar(pregunta)
        # La respuesta simulada solo cita una fuente. No debe persistir como contexto.
        self.assertFalse(self.consultar("trabajo")["turnos"])
        entrega = obras.validar(test_gestion.proyecto())["entrega"]
        turnos = [
            plan({"objetivo": "Ver fecha", "herramientas": ["cierre"], "indicador": "entrega"}),
            conforme(),
            llamadas(peticion("c", "cierre")),
            fin(f"Entrega el {entrega} [E1]."),
        ]
        with (
            patch("gateway.opciones", return_value=[{"id": "deepseek"}]),
            patch("gateway.turno", side_effect=turnos),
        ):
            self.t.escribir("chat", pregunta=pregunta, proveedor="deepseek", consentimiento=True)
        self.assertEqual(self.consultar("trabajo")["turnos"][0]["respuesta"], f"Entrega el {entrega} [E1].")

    def test_borrado_privado_no_afecta_otra_cuenta_ni_la_bitacora(self):
        self.acta(8)
        self.turno_confirmado("Pregunta privada de administración")
        self.consultar("preferencias", "guardar", formato="breve")
        self.consultar("preferencias", "guardar", 422, formato="instrucción libre")
        self.consultar("preferencias", "leer", 422, cuenta=2)
        self.consultar("hechos", "borrar", 422)
        self.assertIsNone(self.consultar("preferencias", id=2, revision=1)["preferencia"])
        self.editor()
        self.assertIsNone(self.consultar("preferencias")["preferencia"])
        self.assertFalse(self.consultar("trabajo")["turnos"])
        self.consultar("preferencias", "guardar", formato="detallado")
        self.turno_confirmado("Pregunta de inspección")
        self.assertEqual(len(self.consultar("trabajo")["turnos"]), 1)
        self.consultar(code=403, id=2, revision=1)
        self.consultar("preferencias", "borrar")
        self.consultar("trabajo", "borrar")
        self.assertIsNone(self.consultar("preferencias")["preferencia"])
        self.assertFalse(self.t.ver()["chat"])
        self.api("entrar", self.t.app.alta)
        self.assertEqual(self.consultar("preferencias")["preferencia"]["formato"], "breve")
        self.assertEqual(len(self.consultar("trabajo")["turnos"]), 1)
        self.acta(9)
        self.assertFalse(self.consultar("trabajo")["turnos"])
        self.assertEqual(len(self.consultar()["actas"]), 2)
        with closing(gestion.conectar()) as con, con:
            con.execute("UPDATE preferencias_privadas SET vence='2000-01-01'")
            self.assertFalse(con.execute("SELECT 1 FROM dialogos WHERE cuenta=2").fetchone())
            self.assertNotIn("privada", str([r[0] for r in con.execute("SELECT resumen FROM memoria_obra")]))
        self.assertIsNone(self.consultar("preferencias")["preferencia"])

    def test_validacion_humana_caducidad_y_revocacion(self):
        primero = self.acta(8)
        segundo = self.acta(10)
        clave = self.t.ver()["conflictos"][0]["clave"]
        self.t.escribir("solicitud", clave=clave, motivo="Solicitar respaldo", destinatario="Terreno")
        fuente = self.t.escribir("resolucion", clave=clave, motivo="Folio aprobado", respaldo="reserva")[
            "cursor"
        ]
        self.consultar("procedimientos", "validar", 422, fuente=primero)
        self.editor()
        self.consultar("procedimientos", "validar", 403, fuente=fuente)
        self.anular(primero, 403)
        self.api("entrar", self.t.app.alta)

        def validar():
            return self.consultar("procedimientos", "validar", fuente=fuente)["procedimientos"][0]

        p = validar()
        self.assertEqual(p["actas"], [primero, segundo])
        self.assertNotIn("reserva", str(p))
        self.consultar("procedimientos", "validar", 422, fuente=fuente)
        self.consultar("procedimientos", "revocar", procedimiento=p["id"])
        self.assertFalse(self.consultar("procedimientos")["procedimientos"])
        validar()
        with closing(gestion.conectar()) as con, con:
            con.execute("UPDATE procedimientos_validados SET vence='2000-01-01'")
        self.assertFalse(self.consultar("procedimientos")["procedimientos"])
        validar()
        self.anular(primero)
        self.assertFalse(self.consultar("procedimientos")["procedimientos"])
        self.consultar("procedimientos", "validar", 422, fuente=fuente)

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_grail_emision_correccion_anulacion_y_acceso(self):
        primero = self.acta(8)
        p = self.prometer()
        self.acta(12, sustituye=primero)

        def proyectar():
            with closing(gestion.conectar()) as con:
                db = Path(gestion.ruta_gestion())
                carpeta = db.parent / ".grail" / db.name
                carpeta.mkdir(parents=True, exist_ok=True)
                asyncio.run(grail_obras.proyectar(con, carpeta, 1))

        def herramienta():
            return agente_obra_nativo.capacidades(self.sid, 1, 2)[0]["reconstruir_actas"].ejecutar

        h = herramienta()
        self.assertEqual(h(partida="A", al_emitir=p["id"])["estado"], "pendiente")
        proyectar()
        antes = h(partida="A", al_emitir=p["id"])
        self.assertEqual(antes["evidencias"][0]["hechos"][0]["valor"], 8)
        despues = h(partida="A", fecha_hecho="2026-01-10")
        self.assertEqual(despues["evidencias"][0]["hechos"][0]["valor"], 12)
        self.assertEqual(antes["vigencia"], "historica")
        self.assertNotIn("privado", str(antes))
        actual = despues["evidencias"][0]
        self.anular(actual["evento"])
        with self.assertRaises(gestion.Acceso):
            h(partida="A", al_emitir=p["id"])

        def leer():
            return consulta_grail.buscar_obra(
                sid=self.sid, obra=1, revision=2, observacion=actual["observacion"]
            )

        self.assertFalse(leer()["evidencias"])
        proyectar()
        self.assertFalse(leer()["evidencias"])
        h = herramienta()
        self.assertFalse(h(partida="A", fecha_hecho="2026-01-10")["evidencias"])
        self.assertEqual(h(partida="A", al_emitir=p["id"])["evidencias"][0]["evento"], primero)
        self.api("salir", {})
        with self.assertRaises(gestion.Acceso):
            h(partida="A", al_emitir=p["id"])
