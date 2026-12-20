"""AG19 · Las correcciones son de la cuenta, el acta sigue siendo de la obra."""

import unittest
from contextlib import closing
from unittest.mock import patch

import correcciones
import gestion
import obras
import test_agentes_obra
import test_gestion
import test_mvp
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan


class Correcciones(unittest.TestCase):
    def setUp(self):
        self.t = test_agentes_obra.Agentes()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.api, self.ver, self.escribir = self.t.api, self.t.ver, self.t.escribir
        self.actor = {
            "usuario": "editor1",
            "nombre": "Jefatura",
            "rol": "editor",
            "clave": "ejemplo de pruebas",
            "activa": True,
            "obras": [1],
        }
        self.acta = self.t.acta(8627)["cursor"]

    def editor(self):
        self.api("usuario", self.actor)
        self.api("entrar", self.actor)

    def proponer(self):
        turno = self.t.preguntar("¿Qué indica mi documento confidencial?")["chat"][-1]
        self.propuesta = {
            "turno": turno["id"],
            "afirmacion": "Acta revisada",
            "acta": self.acta,
            "ref": "F1",
            "campo": "personal",
            "motivo": "fuente_omitida",
        }
        v = self.escribir("corregir", **self.propuesta)
        self.cid = v["correcciones"][0]["id"]
        return v

    def cambiar(self, accion, code=200):
        return self.escribir(accion + "_correccion", code, correccion=self.cid)

    def patrones(self):
        with closing(gestion.conectar()) as con:
            return correcciones.patrones(con)

    def test_privada_envio_validacion_y_revocacion(self):
        self.editor()
        antes = self.ver()
        v = self.proponer()
        self.assertEqual(v["cursor"], antes["cursor"])
        self.assertEqual(v["registros"], antes["registros"])
        (c,) = v["correcciones"]
        self.assertEqual(
            (c["estado"], c["valor"], c["propia"]), ("privada", 8627, True)
        )
        self.assertFalse(self.patrones())
        self.cambiar("validar", 403)
        self.assertFalse(self.ver(partida="B")["correcciones"])
        self.api("entrar", self.t.app.alta)
        self.assertFalse(self.ver()["correcciones"])
        self.cambiar("validar", 422)
        self.cambiar("enviar", 422)
        self.cambiar("borrar", 422)
        self.api("entrar", self.actor)
        self.cambiar("enviar")
        self.cambiar("enviar", 422)
        self.assertFalse(self.patrones())
        self.api("entrar", self.t.app.alta)
        vista = self.ver()
        self.assertFalse(vista["chat"])
        self.assertNotIn("confidencial", str(vista))
        (publica,) = vista["correcciones"]
        self.assertNotIn("turno", publica)
        self.assertNotIn("cuenta", publica)
        self.assertFalse(publica["propia"])
        self.assertEqual(publica["estado"], "en_revision")
        self.assertFalse(self.ver(id=2)["correcciones"])
        self.t.base["id"] = 2
        self.cambiar("validar", 422)
        self.t.base["id"] = 1
        validada = self.cambiar("validar")
        self.assertEqual(validada["correcciones"][0]["estado"], "validada")
        self.assertEqual(validada["registros"], antes["registros"])
        self.assertEqual(self.patrones(), {("personal", "fuente_omitida", None)})
        with closing(gestion.conectar()) as con:
            fila = con.execute(
                "SELECT cuenta,revision,revisor,envio,revisada FROM correcciones"
            ).fetchone()
            self.assertEqual(fila[:3], (2, 1, 1))
            self.assertTrue(fila[3] and fila[4])
        self.cambiar("validar", 422)
        self.cambiar("revocar")
        self.assertFalse(self.patrones())
        self.api("entrar", self.actor)
        self.assertEqual(self.ver()["correcciones"][0]["estado"], "revocada")
        self.assertFalse(self.cambiar("borrar")["correcciones"])

    def test_otra_cuenta_no_puede_proponer_sobre_mi_turno_ni_verlo(self):
        self.proponer()
        self.cambiar("enviar")
        self.editor()
        self.escribir("corregir", 422, **self.propuesta)
        self.cambiar("borrar", 422)
        self.cambiar("validar", 403)
        self.assertFalse(self.ver()["correcciones"])
        self.assertFalse(self.ver()["chat"])

    def test_fuente_turno_y_extracto_verificados_en_servidor(self):
        v = self.t.preguntar("¿Qué dice el acta anterior?")
        self.t.base["id"] = 2
        otra = self.t.acta(96)["cursor"]
        self.t.base["id"] = 1
        t = v["chat"][0]
        b = {
            "turno": t["id"],
            "afirmacion": "Acta revisada",
            "acta": self.acta,
            "campo": "personal",
            "ref": "F1",
            "motivo": "interpretacion",
        }
        for cambio in [
            {"acta": otra},
            {"turno": True},
            {"turno": 99},
            {"afirmacion": "Contenido inventado"},
            {"ref": "F2"},
            {"campo": "ac_clp"},
            {"motivo": "Abre otra obra"},
            {"valor": 10},
            {"cuenta": 2},
            {"estado": "validada"},
            {"revisor": 1},
        ]:
            self.escribir("corregir", 422, **dict(b, **cambio))
        cursor = self.ver(partida="B")["cursor"]
        self.api(
            "agentes",
            dict(self.t.base, partida="B", accion="corregir", cursor=cursor, **b),
            422,
        )
        # El hecho nuevo puede no haber estado disponible al responder.
        nueva = self.t.acta(84, "2030-01-11")["cursor"]
        self.api(
            "agentes",
            dict(self.t.base, accion="corregir", cursor=v["cursor"], **b),
            409,
        )
        b["acta"] = nueva
        self.escribir("corregir", **b)
        self.escribir("corregir", 422, **b)
        self.assertEqual(self.ver()["correcciones"][0]["valor"], 84)

    def test_contradiccion_anulacion_y_fuente_retirada(self):
        self.proponer()
        self.cambiar("enviar")
        otro = self.t.acta(14)
        self.assertEqual(otro["correcciones"][0]["estado"], "conflicto")
        self.cambiar("validar", 422)
        self.escribir("anulacion", acta=otro["cursor"], motivo="Nueva acta retirada")
        self.cambiar("validar")
        self.assertTrue(self.patrones())
        self.t.acta(15)
        self.assertFalse(self.patrones())
        self.assertEqual(self.ver()["correcciones"][0]["estado"], "conflicto")
        self.escribir(
            "acta",
            sustituye=self.acta,
            corte="2030-01-10",
            archivo=test_mvp.file(
                "rectificada.txt", b"A. Terreno confirma 15 personas."
            ),
        )
        self.assertEqual(self.ver()["correcciones"][0]["estado"], "obsoleta")
        self.assertFalse(self.patrones())
        self.cambiar("borrar")
        self.escribir("corregir", 422, **self.propuesta)

    def test_retirar_acceso_invalida_envios_y_patrones(self):
        self.editor()
        self.proponer()
        self.cambiar("enviar")
        self.api("entrar", self.t.app.alta)
        self.cambiar("validar")
        self.assertTrue(self.patrones())
        self.api("usuario", dict(self.actor, id=2, revision=1, obras=[]))
        self.assertFalse(self.patrones())
        self.assertFalse(self.ver()["correcciones"])
        self.api("entrar", self.actor)
        self.api("agentes", self.t.base, 403)
        self.api("entrar", self.t.app.alta)
        self.api("usuario", dict(self.actor, id=2, revision=2))
        self.assertFalse(self.patrones())
        self.api("entrar", self.actor)
        self.assertEqual(self.ver()["correcciones"][0]["estado"], "revocada")

    def test_preferencia_contexto_y_borrado(self):
        self.escribir("preferencia", 422, formato="instrucción libre")
        self.escribir("preferencia", 422, formato="breve", cuenta=2)
        self.escribir("preferencia", formato="detallado")
        self.assertEqual(self.ver()["preferencia"]["formato"], "detallado")
        self.assertIsNone(self.ver(id=2)["preferencia"])
        self.editor()
        self.assertIsNone(self.ver()["preferencia"])
        self.escribir("preferencia", formato="breve")
        entrega = obras.validar(test_gestion.proyecto())["entrega"]
        turnos = [
            plan(
                {
                    "objetivo": "Ver fecha",
                    "herramientas": ["cierre"],
                    "indicador": "entrega",
                }
            ),
            conforme(),
            llamadas(peticion("c", "cierre")),
            fin(f"Entrega el {entrega} [E1]."),
        ]
        with (
            patch("gateway.opciones", return_value=[{"id": "deepseek"}]),
            patch("gateway.turno", side_effect=turnos) as modelo,
        ):
            t = self.escribir(
                "chat",
                pregunta="Pregunta original",
                proveedor="deepseek",
                consentimiento=True,
            )["chat"][-1]
        self.assertIn("breve", str(modelo.call_args_list))
        memoria = dict(self.t.base, clase="trabajo", accion="leer")
        self.assertTrue(self.api("memoria", memoria)["turnos"])
        self.escribir(
            "corregir",
            turno=t["id"],
            afirmacion=t["conclusion"],
            acta=self.acta,
            ref="F1",
            campo="personal",
            motivo="interpretacion",
        )
        self.assertFalse(self.api("memoria", memoria)["turnos"])
        with (
            patch("gateway.opciones", return_value=[{"id": "deepseek"}]),
            patch("gateway.turno", side_effect=turnos) as modelo,
        ):
            self.escribir(
                "chat",
                pregunta="Nueva pregunta",
                proveedor="deepseek",
                consentimiento=True,
            )
        self.assertNotIn("Pregunta original", str(modelo.call_args_list))
        self.assertNotIn("interpretacion", str(modelo.call_args_list))
        self.api("memoria", dict(memoria, accion="borrar"))
        self.assertFalse(self.ver()["correcciones"])
        self.assertIsNone(self.escribir("preferencia", formato=None)["preferencia"])
        self.api("entrar", self.t.app.alta)
        self.assertEqual(self.ver()["preferencia"]["formato"], "detallado")

    def test_rechazo_y_revision_nueva(self):
        self.proponer()
        self.cambiar("enviar")
        self.assertEqual(
            self.cambiar("rechazar")["correcciones"][0]["estado"], "rechazada"
        )
        self.cambiar("validar", 422)
        self.assertFalse(self.patrones())
        self.proponer()
        self.cambiar("enviar")
        self.cambiar("validar")
        self.api(
            "obra",
            {
                "accion": "guardar",
                "id": 1,
                "revision": 1,
                "obra": test_gestion.proyecto(),
            },
        )
        self.t.base["revision"] = 2
        self.assertFalse(self.patrones())
        self.escribir("corregir", 422, **self.propuesta)
        self.assertEqual(self.ver()["correcciones"][0]["estado"], "obsoleta")
