"""E250-01. Actas ya proyectadas y nuevas, con el SDK local y proveedor simulado."""
import asyncio
from contextlib import closing
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import actas_grail
import agente_obra_nativo
import consulta_grail
import gestion
import grail_obras
import test_gestion
from test_harness import conforme, fin, llamadas, peticion
from test_mvp import file
from test_suficiencia import plan

CORTE = "2030-06-16"
D04 = f"""Centro Médico Nueva Esperanza · DEMO-03
D04 | {CORTE} | Terreno · medición
Partida vinculada: INST

Se contabilizan 85 puntos instalados. Del 86 al 90 permanecen en taller, sin montaje confirmado al cierre.

Registro sintético · Oficina técnica · CLP netos"""
D05 = f"""Centro Médico Nueva Esperanza · DEMO-03
D05 | {CORTE} | ITO · acta 7
Partida vinculada: INST

Medición acumulada firmada. Se reciben conformes los puntos 1 al 75. Para los restantes se exige protocolo individual de prueba.

Registro sintético · Oficina técnica · CLP netos"""


class Contenido(unittest.TestCase):
    def test_reserva_de_inventario_y_codigos_con_nombre_comun(self):
        def extraer(texto, vinculo=True):
            cabecera = f"AX8 | {CORTE} | Obra\n"
            if vinculo:
                cabecera += "Partida vinculada: INST\n"
            filas = {f"F{i}": dict(texto=t, origen=f"línea {i}")
                     for i,t in enumerate((cabecera+texto).splitlines(),1)}
            local = dict(fragmentos=filas, huella=actas_grail.huella(filas))
            return actas_grail.fragmentos(local, "INST", {"DRENAJE", "W2-014"}, CORTE)

        for texto in ("Saldo L7 reservado para gimnasio.", "Se estima el drenaje complementario."):
            self.assertEqual(extraer(texto)[0]["texto"], texto)
        for texto in ("Reservado para jefatura", "Mensaje reservado para bodega",
                      "Saldo L7 reservado para obra. Nota privada de turno.",
                      "Nota interna\nSaldo L7 reservado para gimnasio.", "drenaje. Avance pendiente",
                      "La partida drenaje está pendiente.", "El código de la partida es el drenaje.",
                      "Cambió el DRENAJE del contrato.", "Se estima el w2-014 en 30 días.",
                      "Partida vinculada: drenaje\nEl avance es de 50 metros."):
            with self.subTest(texto=texto):
                self.assertFalse(extraer(texto))
        self.assertFalse(extraer("Se estima el drenaje complementario.", vinculo=False))

    def test_sin_hecho_ni_fragmentos(self):
        for texto in [
            D04.replace(CORTE, "2030-06-17"),
            D04.replace("vinculada: INST", "vinculada: BOM"),
            D04.replace(D04.splitlines()[4], ""),
            "Membrete\nActa\nFolio: AJ-4\nNota privada\nPendiente de revisión",
            "BOM. Acreditar el fondo de reserva.",
            "INST. Contraseña: NO-PUBLICAR",
        ]:
            with self.subTest(texto=texto):
                filas = {f"F{i}": dict(texto=t, origen=f"línea {i}") for i,t in enumerate(texto.splitlines(),1)}
                local = dict(fragmentos=filas, huella=actas_grail.huella(filas))
                self.assertFalse(actas_grail.fragmentos(local, "INST", {"BOM"}, CORTE))


@unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
class Citas(unittest.TestCase):
    def setUp(self):
        self.t = test_gestion.Gestion()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.api = self.t.api
        self.obra = test_gestion.proyecto()
        self.obra["partidas"] = [
            dict(self.obra["partidas"][0], codigo=c, cantidad=100, unidad="punto") for c in ("INST", "BOM")
        ]
        for nombre in ("Centro", "Parque"):
            self.api("obra", dict(accion="guardar", obra=dict(self.obra, nombre=nombre)))
        self.ctx = dict(id=1, revision=1, partida="INST")
        self.sid = gestion.sesion(self.t.cookie)
        db = Path(gestion.ruta_gestion())
        self.raiz = db.parent/".grail"/db.name

    def escribir(self, accion, **datos):
        v = self.api("agentes", dict(self.ctx, accion="ver"))
        return self.api("agentes", dict(self.ctx, accion=accion, cursor=v["cursor"], **datos))

    def acta(self, texto):
        v = self.escribir("acta", corte=CORTE, archivo=file("nombre-local.txt", texto.encode()))
        return v["registros"][0]

    def proyectar(self):
        with closing(gestion.conectar()) as con:
            for obra in (1,2):
                asyncio.run(grail_obras.proyectar(con, self.raiz, obra))

    def buscar(self, **kw):
        args = dict(sid=self.sid, obra=self.ctx["id"], revision=self.ctx["revision"],
                    entidad="INST", texto_partida="INST", modo="document")
        return consulta_grail.buscar_obra(**dict(args, **kw))

    def test_antes_y_despues_de_la_huella_navegacion_y_aislamiento(self):
        # Reproducir el resumen antiguo sin hechos y sin reingerir el documento.
        with patch("agentes_obra.hechos", return_value=[]):
            d4 = self.acta(D04)
        self.assertFalse(d4["datos"]["hechos"])
        self.assertEqual(d4["lectura"][0]["valor"], 85)
        self.assertEqual(d4["consultables"], 1)
        self.assertEqual(self.buscar(consulta="instalados")["estado"], "pendiente")
        with patch("actas_grail.sello", return_value=""):
            self.proyectar()  # Antes de E250-01 la observación solo incluía el resumen.
        d5 = self.acta(D05)
        self.assertEqual(d5["datos"]["hechos"][0]["valor"], 75)
        self.proyectar()
        consulta = agente_obra_nativo.capacidades(self.sid, 1, 1, texto_partida="INST")[0]["buscar_grail"]
        self.assertFalse(consulta.validar(dict(consulta="acta", texto_partida="BOM")))
        self.assertFalse(consulta.validar(dict(compartir_texto=True)))
        for folio, texto, pregunta in (("D04", D04, "85 puntos instalados"), ("D05", D05, "Se reciben conformes")):
            r = consulta.ejecutar(entidad="INST", consulta=pregunta, modo="document")
            self.assertEqual(r["estado"], "verificada")
            e = r["evidencias"][0]
            self.assertEqual((e["folio"], e["partida"], e["fecha_hecho"], e["version"], e["estado"]),
                             (folio, "INST", CORTE, 1, "vigente"))
            self.assertEqual(e["contenido"], texto.splitlines()[4])
            self.assertEqual(e["ubicacion"]["origen"], "línea 5")
            self.assertEqual(e["ubicacion"]["unidad"], "punto")
            self.assertEqual(e["ubicacion"]["cantidad"], 100)
            self.assertEqual(e["ubicacion"]["ref"], "F4")
            self.assertEqual(self.buscar(consulta=folio)["evidencias"][0]["contenido"], e["contenido"])
            ref = e["recuperar_con"]
            self.assertEqual(consulta.ejecutar(observacion=ref)["evidencias"][0]["contenido"], e["contenido"])
            for opciones in [dict(texto_partida=None), dict(texto_partida="BOM"), dict(obra=2),
                             dict(cortes=(2,)),dict(actas_historicas=set()), dict(entidad="BOM")]:
                self.assertFalse(self.buscar(observacion=ref, **opciones)["evidencias"])
        # Solo los campos estructurados del registro nuevo quedan disponibles sin texto.
        for filtro in (dict(consulta="acta"), {}):
            filas = self.buscar(texto_partida=None, **filtro)["evidencias"]
            self.assertEqual([e["evento"] for e in filas], [d5["id"]])
            self.assertNotIn("fragmento", filas[0])
            self.assertNotIn("se reciben conformes", str(filas).lower())
        memoria = self.api("agentes",dict(self.ctx,accion="ver"))["gemelos"]["memoria"]
        self.assertIn("aceptado 75 punto", memoria)
        self.assertNotIn("instalado 85", memoria)

    def test_rol_notas_y_firma(self):
        fuente = self.acta(D04 + "\nBOM. Dotación ajena\nNota privada\nTexto restringido")
        with closing(gestion.conectar()) as con, con:
            f = con.execute("SELECT * FROM memoria_obra WHERE id=?", (fuente["id"],)).fetchone()
            self.assertNotIn("instalados", grail_obras.observacion(f)["content"])
            self.assertIn(fuente["huella"], grail_obras.observacion(f)["content"])
            local = dict(json.loads(f["contenido"]), notas="No divulgar", llamadas=["Mensaje interno"])
            con.execute("UPDATE memoria_obra SET contenido=? WHERE id=?", (json.dumps(local), fuente["id"]))
        self.proyectar()
        ref = self.buscar(consulta="instalados")["evidencias"][0]["recuperar_con"]
        lectura = self.buscar(observacion=ref)
        self.assertIn("instalados", str(lectura))
        for secreto in ("No divulgar", "Mensaje interno", "restringido", "privada", "ajena", "nombre-local", fuente["huella"]):
            self.assertNotIn(secreto, str(lectura))
        u = dict(usuario="visita", nombre="Equipo", rol="lector", clave="solo para pruebas", activa=True, obras=[1])
        self.api("usuario", u)
        self.api("entrar", u)
        with self.assertRaises(gestion.Acceso) as denied:
            self.buscar(sid=gestion.sesion(self.t.cookie), observacion=ref)
        self.assertEqual(denied.exception.codigo, 403)
        self.api("entrar", self.t.alta)
        self.sid = gestion.sesion(self.t.cookie)
        with self.assertRaises(gestion.Acceso):
            self.buscar(vigilancia=(1,"grail:1"), observacion=ref)
        with closing(gestion.conectar()) as con, con:
            local["fragmentos"]["F4"]["texto"] = "Se contabilizan 92 puntos"
            con.execute("UPDATE memoria_obra SET contenido=? WHERE id=?", (json.dumps(local), fuente["id"]))
        self.assertFalse(self.buscar(observacion=ref)["evidencias"])
        local["huella"] = actas_grail.huella(local["fragmentos"])
        with closing(gestion.conectar()) as con, con:
            con.execute("UPDATE memoria_obra SET contenido=? WHERE id=?", (json.dumps(local), fuente["id"]))
        self.assertEqual(self.buscar(observacion=ref)["estado"], "inconsistente")

    def test_corte_no_ve_futuro_anulacion_inmediata(self):
        d4 = self.acta(D04)
        self.api("obra", dict(accion="guardar", obra=self.obra, id=1, revision=1))
        self.ctx["revision"] = 2
        d5 = self.acta(D05)
        self.proyectar()
        ref = self.buscar(consulta="D05")["evidencias"][0]["recuperar_con"]
        self.assertFalse(self.buscar(observacion=ref, cortes=(1,))["evidencias"])
        self.assertFalse(self.buscar(consulta="D05", cortes=(1,))["evidencias"])
        self.assertFalse(self.buscar(observacion=ref, actas_historicas={d4["id"]})["evidencias"])
        anterior = self.buscar(consulta="D04", cortes=(1,))["evidencias"][0]
        self.assertEqual(anterior["vigencia"], "historica")
        self.assertNotIn("cantidad", anterior["ubicacion"])
        self.escribir("anulacion", acta=d5["id"], motivo="Se retiró el respaldo")
        self.assertFalse(self.buscar(observacion=ref)["evidencias"])

    @patch("gateway.opciones", return_value=[dict(id="deepseek")])
    def test_permiso_por_turno_fuera_del_historial(self, _):
        self.acta(D04)
        self.proyectar()
        b = dict(pregunta="¿Qué señala el recuento?", proveedor="deepseek", consentimiento=True)
        meta = dict(objetivo="Medición de terreno", herramientas=["buscar_grail"], partida="INST")
        preguntas = [plan(meta), conforme(),
                     llamadas(peticion("a","buscar_grail",consulta="instalados",entidad="INST",modo="document"))]
        with patch("gateway.turno",side_effect=[*preguntas, fin("Se contabilizan 85 puntos instalados [E1].")]) as modelo:
            turno = self.escribir("chat", compartir_texto=True, **b)["chat"][-1]
            self.assertIn("permanecen en taller",str(modelo.call_args_list))
            catalogo = modelo.call_args.args[2]
            self.assertEqual([t["function"]["name"] for t in catalogo], ["buscar_grail"])
            params = catalogo[0]["function"]["parameters"]
            self.assertEqual(params["properties"]["entidad"]["enum"], ["INST"])
            self.assertEqual(params["required"], ["entidad"])
            self.assertIn("plan auditado", str(modelo.call_args.args[1]))
            self.assertGreater(len(modelo.call_args_list[2].args[2]), 1)
            self.assertEqual(turno["citas_actas"][0]["folio"], "D04")
            self.assertNotIn("permanecen en taller",str(turno))
        for permiso in [False, "true"]:
            with patch("gateway.turno",side_effect=[*preguntas, fin("¿Qué folio debo consultar?")]) as modelo:
                self.escribir("chat", compartir_texto=permiso, **b)
                self.assertNotIn("85 puntos",str(modelo.call_args_list))
                self.assertNotIn("permanecen en taller",str(modelo.call_args_list))
        memoria = self.api("memoria",dict(self.ctx, accion="leer", clase="trabajo"))
        self.assertFalse(memoria["turnos"])
