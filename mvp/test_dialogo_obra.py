"""E250-10. Todas las escrituras van a una cartera temporal. Solo el proveedor es simulado."""
import asyncio
from contextlib import closing
import importlib.util
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch
from uuid import uuid4

import dialogo_obra
import gestion
import grail_obras
import test_agentes_obra
import test_gestion
from test_ag16 import plan
from test_fidelidad import dictamen
from test_harness import conforme, fin, llamadas, peticion
from test_mvp import file


def mensajes(modelo):
    """Lo que vieron el planificador y el auditor antes de invocar las herramientas."""
    planificador = modelo.call_args_list[0].args[1][1:-1]
    if modelo.call_count > 1:
        auditor = json.loads(modelo.call_args_list[1].args[1][-1]["content"])["historial"]
        if auditor != planificador:
            raise AssertionError("El auditor recibió un historial diferente.")
    return planificador


class Dialogo(unittest.TestCase):
    def setUp(self):
        self.app = test_agentes_obra.Agentes()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.api = self.app.api
        self.enterContext(patch("gateway.opciones", return_value=[dict(id="uno"), dict(id="dos")]))
        self.hilo = str(uuid4())

    def preguntar(self, pregunta, respuestas, **kw):
        b = dict(self.app.base, hilo=self.hilo, proveedor="uno", consentimiento=True, pregunta=pregunta)
        b.update(kw)
        cursor = self.api("agentes", dict(b, accion="ver"))["cursor"]
        with patch("gateway.turno", side_effect=respuestas) as modelo:
            turno = self.api("agentes", dict(b, accion="chat", cursor=cursor))["chat"][-1]
        return turno, modelo

    def entrega(self, pregunta, tema="", dia=15, intentos=(), **kw):
        meta = dict(objetivo="Comprobar fecha final", herramientas=["cierre"], indicador="entrega")
        if tema:
            meta["referente"] = tema
        return self.preguntar(pregunta, [plan(meta), conforme(), llamadas(peticion("c", "cierre")),
                                         *intentos, fin(f"Entrega el 2030-01-{dia} [E1].")], **kw)

    def test_aclaracion_solo_completa_la_pregunta_del_mismo_dialogo(self):
        pregunta = "¿Ya se acreditó la recepción?"
        duda = "¿Te refieres a la recepción en bodega o al acuse de un traslado?"
        respuesta = "Me refiero al traslado a la obra Cordillera."
        t, _ = self.preguntar(pregunta, [plan(aclaracion=duda)])
        self.assertTrue(t["aclaracion"])
        self.assertFalse(t["pasos"] or t["referencias"] or t["citas_actas"])
        _, otro = self.preguntar(respuesta, [plan(aclaracion=duda)], hilo=str(uuid4()))
        self.assertEqual(mensajes(otro), [])
        _, modelo = self.preguntar(respuesta, [plan(aclaracion=duda)])
        self.assertEqual(mensajes(modelo), [dict(role="user", content=pregunta),
                                             dict(role="assistant", content=duda)])
        self.assertIn(respuesta, modelo.call_args_list[0].args[1][-1]["content"])
        editor = dict(usuario="visita", nombre="Visita", rol="editor", clave="clave de pruebas",
                      activa=True, obras=[1])
        self.api("usuario", editor)
        self.api("entrar", editor)
        _, otro = self.preguntar(respuesta, [plan(aclaracion=duda)])
        self.assertEqual(mensajes(otro), [])

    def test_aclaracion_no_reenvia_datos_ni_sobrevive_a_un_cambio(self):
        t, _ = self.preguntar("¿Se recibió?", [plan(aclaracion="¿Cuál traslado?")])
        vista = self.app.ver(hilo=self.hilo)
        def historial(**cambio):
            return dialogo_obra.historial(dict(vista, chat=[dict(t, **cambio)]), "uno", t["hilo"], True)
        self.assertEqual(len(historial()), 2)
        for cambio in (dict(cursor=t["cursor"]-1), dict(revision=t["revision"]-1),
                       dict(proveedor="dos"), dict(compartir_texto=True), dict(parcial="plan_invalido"),
                       dict(pasos=[dict(rol="cierre")]), dict(referencias=["E1"]), dict(citas_actas=[{}]),
                       dict(suficiencia=[dict(estado="confirmada")]), dict(fuentes=["C01"]),
                       dict(conclusion="¿Cuál traslado [E1]?"), dict(conclusion="Dato sin verificar.")):
            with self.subTest(cambio=cambio):
                self.assertEqual(historial(**cambio), [])

    def test_mismo_hilo_tras_acta_y_revision_rechaza_fecha_vencida(self):
        original, _ = self.entrega("¿Y la entrega de las 852 t de barras del patio?", "barras del patio")
        self.app.acta(9)
        segundo, modelo = self.entrega("¿Y ahora?")
        self.assertNotEqual(original["cursor"], segundo["cursor"])
        self.assertEqual(original["revision"], segundo["revision"])
        anterior = mensajes(modelo)
        self.assertIn("barras del patio", str(anterior))
        self.assertIn('"indicador_consultado": "entrega"', str(anterior))
        for dato in ("852", original["pregunta"], original["conclusion"], "2030-01-15", "[E1]", self.hilo):
            self.assertNotIn(dato, str(anterior))
        trabajo = self.api("memoria", dict(self.app.base, clase="trabajo", accion="leer", hilo=self.hilo))
        self.assertEqual([t["pregunta"] for t in trabajo["turnos"]], ["¿Y ahora?"])
        obra = test_gestion.proyecto()
        obra["partidas"][0]["dias"] += 4
        obra["termino"] = "2030-02-15"
        self.api("obra", dict(accion="guardar", id=1, revision=1, obra=obra))
        self.app.base["revision"] = 2
        gestion.preparar()
        tercero, modelo = self.entrega("¿Y tras cambiar el programa?", dia=19,
                                      intentos=[fin(segundo["conclusion"])])
        self.assertEqual(tercero["revision"], 2)
        self.assertIn("barras del patio", str(mensajes(modelo)))
        self.assertNotIn("2030-01-15", str(modelo.call_args_list[:4]))
        self.assertEqual(modelo.call_count, 5)
        self.assertIn("fechas ISO", str(modelo.call_args.args[1]))
        self.assertEqual(tercero["conclusion"], "Entrega el 2030-01-19 [E1].")
        self.assertEqual(json.loads(tercero["pasos"][0]["dato"])["C01"]["fuente"]["revision"], 2)

    def test_el_indicador_requiere_unico_concepto_confirmado_y_catalogo_vigente(self):
        from types import SimpleNamespace
        catalogo = {"cierre": SimpleNamespace(descripcion="Indicadores: entrega, utilidad_clp.")}
        t = dict(metas=[dict(id="O1", indicador="entrega", herramientas=["cierre"])],
                 suficiencia=[dict(id="O1", estado="confirmada")])
        self.assertIsNone(dialogo_obra.indicador_anterior(t, {}))
        self.assertEqual(dialogo_obra.indicador_anterior(t, catalogo), "entrega")
        for nombre in ("entrega_1234", "utilidad", "instruccion_ajena", "valor 25 t"):
            invalido = dict(t, metas=[dict(t["metas"][0], indicador=nombre)])
            self.assertIsNone(dialogo_obra.indicador_anterior(invalido, catalogo))
        t["metas"].append(dict(id="O2", indicador="utilidad_clp", herramientas=["cierre"]))
        t["suficiencia"].append(dict(id="O2", estado="sin_hecho"))
        self.assertEqual(dialogo_obra.indicador_anterior(t, catalogo), "entrega")
        t["suficiencia"][-1]["estado"] = "confirmada"
        self.assertIsNone(dialogo_obra.indicador_anterior(t, catalogo))

    def test_misma_revision_indicador_sin_tema_literal_ni_texto_compartido(self):
        previo, _ = self.entrega("¿Cuándo se termina?", tema="referencia inventada",
                                 compartir_texto=True)
        self.assertFalse(dialogo_obra.referentes(previo))
        _, modelo = self.entrega("¿Y cuánto difiere del plan?", compartir_texto=True)
        historial = str(mensajes(modelo))
        self.assertIn('"indicador_consultado": "entrega"', historial)
        self.assertIn('"referentes_de_busqueda": []', historial)
        for dato in ("referencia inventada", previo["pregunta"], previo["conclusion"],
                     "2030-01-15", "[E1]"):
            self.assertNotIn(dato, historial)

    def test_ambiguedad_tras_cambio_sin_decidir_por_el_usuario(self):
        self.entrega("Compara los lotes L7 y L8")
        self.app.acta(7)
        duda = "¿Te refieres al lote L7 o al L8?"
        turno, modelo = self.preguntar("¿Y ese?", [plan(aclaracion=duda)])
        self.assertIn("L7", str(mensajes(modelo)))
        self.assertIn("L8", str(mensajes(modelo)))
        self.assertEqual(modelo.call_count, 1)
        self.assertTrue(turno["aclaracion"])
        self.assertFalse(turno["pasos"] or turno["referencias"])
        self.assertEqual(turno["conclusion"], duda)

    def test_el_auditor_puede_pedir_precision_si_falta_el_referente(self):
        self.entrega("¿Cómo vamos?", tema="referente ajeno a la pregunta")
        self.app.acta(7)
        duda = "¿Qué entrega quieres revisar?"
        meta = dict(objetivo="Entrega final", herramientas=["cierre"], indicador="entrega")
        turno, modelo = self.preguntar("¿Y esa?", [plan(meta), dictamen("aclarar", aclaracion=duda)])
        self.assertFalse(mensajes(modelo))
        self.assertEqual(modelo.call_count, 2)
        self.assertTrue(turno["aclaracion"])
        self.assertEqual(turno["conclusion"], duda)
        self.assertFalse(turno["pasos"] or turno["referencias"])

    def test_no_cruzar_obra_usuario_partida_hilo_proveedor_o_permiso(self):
        self.entrega("¿Qué ocurre con GD-88?", compartir_texto=True)
        self.app.acta(6)
        duda = [plan(aclaracion="¿Qué movimiento quieres revisar?")]
        for cambio in (dict(id=2), dict(partida="B"), dict(hilo=str(uuid4())),
                       dict(proveedor="dos"), dict(compartir_texto=False), dict(compartir_texto="true")):
            with self.subTest(cambio=cambio):
                _, modelo = self.preguntar("¿Y ahora?", duda, **dict({"compartir_texto": True}, **cambio))
                # La cadena "true" tampoco autoriza el texto de GD-88. Solo queda la
                # aclaración sin datos del intento anterior con compartir_texto=False.
                esperado = [dict(role="user", content="¿Y ahora?"),
                            dict(role="assistant", content="¿Qué movimiento quieres revisar?")]
                self.assertEqual(mensajes(modelo), esperado if cambio.get("compartir_texto") == "true" else [])
        self.assertFalse(self.app.ver()["chat"])
        editor = dict(usuario="visita", nombre="Visita", rol="editor", clave="clave de pruebas",
                      activa=True, obras=[1])
        self.api("usuario", editor)
        self.api("entrar", editor)
        turno, modelo = self.preguntar("¿Y ahora?", duda, compartir_texto=True)
        self.assertFalse(mensajes(modelo))
        self.assertEqual(self.app.ver(hilo=self.hilo)["chat"], [turno])
        self.api("entrar", self.app.app.alta)
        self.assertNotIn(turno, self.app.ver(hilo=self.hilo)["chat"])

    def test_borrar_y_objetar_solo_el_hilo_propio(self):
        acta = self.app.acta(7)["cursor"]
        anterior, _ = self.entrega("¿Cuándo se entrega AC-91?")
        otro = str(uuid4())
        segundo, _ = self.entrega("¿Y la entrega de BV-12?", hilo=otro)
        correccion = dict(turno=anterior["id"], afirmacion=anterior["conclusion"], motivo="interpretacion",
                          acta=acta, ref="F1", campo="personal")
        self.app.escribir("corregir", 422, hilo=otro, **correccion)
        v = self.app.escribir("corregir", hilo=self.hilo, **correccion)
        self.assertTrue(v["correcciones"])
        self.assertFalse(self.app.ver(hilo=otro)["correcciones"])
        self.app.escribir("borrar_correccion", 422, hilo=otro, correccion=v["correcciones"][0]["id"])
        self.app.acta(8)
        _, modelo = self.preguntar("¿Y ahora?", [plan(aclaracion="¿Qué entrega revisamos?")])
        self.assertFalse(mensajes(modelo))
        self.api("memoria", dict(self.app.base, clase="trabajo", accion="borrar", hilo=self.hilo.replace("-", "")))
        v = self.app.ver(hilo=self.hilo)
        self.assertFalse(v["chat"] or v["correcciones"])
        self.assertEqual(self.app.ver(hilo=otro)["chat"], [segundo])

    def test_no_admitir_adjuntos_historial_del_cliente_ni_hilo_invalido(self):
        with patch("gateway.turno") as modelo:
            for campos in (dict(documento="externo"), dict(archivo={}), dict(historial=[]),
                           dict(hilo=None), dict(hilo="0"*32), dict(hilo="otro"), dict(hilo=123)):
                with self.subTest(campos=campos):
                    self.app.escribir("chat", 422, pregunta="¿Cómo vamos?", proveedor="uno",
                                      consentimiento=True, **campos)
        modelo.assert_not_called()

    def test_referentes_literales_sin_resultados_supuestos_ni_turnos_futuros(self):
        t = dict(id=1, revision=1, cursor=7, proveedor="uno", nativo=True,
                 pregunta="¿Faltan 77 t del acero de GD-88 al 2030-06-12 según [E1]?",
                 conclusion="Dato anterior 1234", parcial="fuentes",
                 metas=[dict(referente=x, objetivo="No repetir", condicion="Costo anterior")
                        for x in ("77 t", "2030-06-12", "texto inventado", "acero", "cero", "E1")])
        self.assertEqual(dialogo_obra.referentes(t), ["acero", "GD-88"])
        v = dict(revision=1, cursor=8, correcciones=[])
        for cambio in (dict(revision=2), dict(cursor=9), dict(adjunto=True), dict(pasos=[dict(rol="leer_adjunto")]),
                       dict(conclusion="token=valor"),
                       dict(pregunta="Clave de GD-88, token=valor"), dict(nativo=False)):
            self.assertFalse(dialogo_obra.historial(dict(v, chat=[dict(t, **cambio)]), "uno", None, True))
        anterior = str(dialogo_obra.historial(dict(v, chat=[t]), "uno", None, True))
        for dato in ("77", "1234", "2030", "inventado", "No repetir", "Costo anterior"):
            self.assertNotIn(dato, anterior)


@unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
class Eventos(unittest.TestCase):
    def setUp(self):
        app = test_gestion.Gestion()
        app.setUp()
        self.addCleanup(app.doCleanups)
        self.api = app.api
        self.enterContext(patch("gateway.opciones", return_value=[dict(id="uno")]))
        db = Path(gestion.ruta_gestion())
        self.raiz = db.parent / ".grail" / db.name
        self.entrega = db.parent / "v2"
        generar = Path(__file__).resolve().parents[1] / "pruebas/e250/sinteticas/generar.py"
        runpy.run_path(str(generar))["entrega"](self.entrega)

    def escribir(self, accion, **datos):
        v = self.api("agentes", dict(self.ctx, accion="ver"))
        return self.api("agentes", dict(self.ctx, accion=accion, cursor=v["cursor"], **datos))

    def cargar(self, carpeta, folio):
        ruta = carpeta / ("eventos" if folio.startswith("E") else "base/documentos") / (folio + ".txt")
        contenido = ruta.read_bytes()
        lineas = contenido.decode().splitlines()
        corte = lineas[1].split(" | ")[1]
        v = self.escribir("acta", corte=corte, archivo=file("original-local.txt", contenido))
        with closing(gestion.conectar()) as con:
            asyncio.run(grail_obras.proyectar(con, self.raiz, self.ctx["id"]))
        return v["cursor"], lineas[4]

    def iniciar(self, obra):
        carpeta = self.entrega / "obras" / obra
        ficha = json.loads((carpeta / "base/corte-4.json").read_text(encoding="utf-8"))
        oid = self.api("obra", dict(accion="guardar", obra=ficha, sintetico=True))["id"]
        partida = ficha["partidas"][0]["codigo"]
        self.ctx = dict(id=oid, revision=1, partida=partida, hilo=str(uuid4()))
        return carpeta

    def serie(self, obra, inicial, tema, consultas):
        carpeta = self.iniciar(obra)
        partida = self.ctx["partida"]
        anteriores = []
        for fase, (pregunta, respuesta) in enumerate(consultas):
            folio = f"E0{fase}" if fase else inicial
            with self.subTest(obra=obra, folio=folio):
                cursor, cuerpo = self.cargar(carpeta, folio)
                meta = dict(objetivo="Revisar el alcance del respaldo", herramientas=["buscar_grail"], partida=partida)
                if not fase:
                    meta["referente"] = tema
                consulta = peticion("a", "buscar_grail", entidad=partida, consulta=folio, limite=1, modo="document")
                with patch("gateway.turno", side_effect=[
                    plan(meta), conforme(), llamadas(consulta), fin(respuesta + " [E1]."),
                ]) as modelo:
                    chat = self.escribir("chat", pregunta=pregunta, compartir_texto=True,
                                         consentimiento=True, proveedor="uno")["chat"]
                turno = chat[-1]
                self.assertEqual(len(chat), fase + 1)
                self.assertEqual(turno["cursor"], cursor)
                self.assertEqual([c["folio"] for c in turno["citas_actas"]], [folio])
                evidencia, = json.loads(turno["pasos"][0]["dato"])["GRAIL"]["evidencias"]
                self.assertEqual((evidencia["evento"], evidencia["estado"]), (cursor, "vigente"))
                self.assertNotIn("contenido", evidencia)
                previo = mensajes(modelo)
                if fase:
                    self.assertIn(tema, str(previo))
                    self.assertTrue(all(m["role"] == "user" for m in previo))
                else:
                    self.assertFalse(previo)
                self.assertIn(cuerpo, str(modelo.call_args.args[1]))
                for texto in anteriores:
                    self.assertNotIn(texto, str(modelo.call_args_list))
                anteriores.extend([cuerpo, turno["conclusion"]])

    def test_precisar_traslado_consulta_la_guia_sin_heredar_evidencia(self):
        carpeta = self.iniciar("DEMO-02")
        self.cargar(carpeta, "D07")
        self.cargar(carpeta, "E01")
        pregunta = "¿Ya se acreditó la recepción?"
        duda = "¿Te refieres a la recepción en bodega o al acuse de un traslado?"
        with patch("gateway.turno", return_value=plan(aclaracion=duda)):
            self.escribir("chat", pregunta=pregunta, consentimiento=True, proveedor="uno")
        meta = dict(objetivo="Verificar la recepción del traslado", herramientas=["buscar_grail"],
                    partida=self.ctx["partida"])
        buscar = peticion("a", "buscar_grail", entidad=self.ctx["partida"],
                          consulta="E01", limite=1, modo="document")
        respuesta = "Salieron 8 t de barras hacia obra Cordillera. Falta el acuse de la obra receptora [E1]."
        with patch("gateway.turno", side_effect=[plan(meta), conforme(), llamadas(buscar), fin(respuesta)]) as modelo:
            chat = self.escribir("chat", pregunta="Me refiero al traslado a la obra Cordillera.",
                                 consentimiento=True, compartir_texto=True, proveedor="uno")["chat"]
        self.assertEqual(mensajes(modelo), [dict(role="user", content=pregunta),
                                             dict(role="assistant", content=duda)])
        self.assertEqual(chat[-1]["conclusion"], respuesta)
        self.assertFalse(chat[-1]["aclaracion"])
        self.assertEqual([c["folio"] for c in chat[-1]["citas_actas"]], ["E01"])

    def test_hechos_sucesivos_antes_y_despues_de_cada_evento(self):
        self.serie("DEMO-02", "D07", "traslado de barras", [
            ("¿Cómo va el traslado de barras?", "Se reservó transporte, sin acreditar ejecución"),
            ("¿Ya se acreditó la recepción?", "La guía acredita salida y falta el acuse"),
            ("¿Y ahora?", "El acuse corresponde a la misma carga"),
            ("¿Qué cambió tras el recuento?", "El recuento no identificó otro vale firmado"),
        ])
        self.serie("DEMO-04", "D03", "áreas comunes", [
            ("¿Se reconoce el ingreso por áreas comunes?", "La cotización carece de orden firmada"),
            ("¿Y con la minuta?", "La propuesta aún carece de firma"),
            ("¿Ahora sí?", "La orden firmada reconoce un importe adicional"),
            ("¿Hubo una ampliación?", "La revisión ratifica el costo, sin ampliar la orden"),
        ])
        self.serie("DEMO-05", "D10", "primer banco de pruebas", [
            ("¿Qué permite abrir el primer banco de pruebas?", "Se requiere compatibilidad de los tableros"),
            ("¿Ya hay oferta?", "La oferta requiere revisión técnica"),
            ("¿Se comprobó la compatibilidad?", "Se verificó la del primer lote"),
            ("¿Qué falta confirmar?", "Falta constancia escrita del segundo envío"),
        ])
        self.serie("DEMO-06", "D05", "lotes L7 y L8", [
            ("¿Dónde se usaron los lotes L7 y L8?", "El comedor y la biblioteca usaron lotes distintos"),
            ("¿El muestreo cubrió ambos?", "Se recibieron muestras de un solo lote"),
            ("¿El resultado permite descartar el otro?", "El informe solo cubre las muestras ensayadas"),
            ("¿Qué cambió con la reinspección?", "Consta recepción adicional en aulas norte"),
        ])

    def tesoreria(self, meta):
        informe = dict(objetivo="Alcance del informe de tesorería", herramientas=["buscar_grail"], partida="INST")
        pagado = dict(meta, objetivo="Abonos efectivos", indicador="pagado_clp")
        expuesto = dict(meta, objetivo="Adelanto al desembolsar el cobro completo", indicador="expuesto_clp")
        filtros = dict(entidad="INST", limite=1, modo="document")
        return [
            plan(informe, pagado, meta, expuesto), conforme(4),
            llamadas(peticion("a", "buscar_grail", consulta="Tesorería", **filtros),
                     peticion("b", "conciliar_estado_pago", partida="INST")),
            llamadas(peticion("c", "buscar_grail", consulta="E03", **filtros)),
            fin("Tesorería mantiene la solicitud en revisión [E3].\nPagado 336000000 CLP [E2].\n"
                "Respaldado 48000000 CLP [E2].\nExpuesto 48000000 CLP [E2]."),
        ]

    def test_actualiza_cantidades_e_importes_con_el_acta_vigente(self):
        carpeta = self.iniciar("DEMO-03")
        for folio in ("D01", "D02", "D03", "D04", "D05", "D06", "D07", "D10"):
            self.cargar(carpeta, folio)
        for fase, (pregunta, puntos, monto, acta, pago) in enumerate([
            ("¿Cuánto del EP-8 tiene respaldo para presentar a jefatura?", 75, 24000000, "D05", "D02"),
            ("¿Y ahora con el protocolo?", 75, 24000000, "D05", "D02"),
            ("¿Y tras la firma?", 80, 48000000, "E02", "D02"),
            ("¿Y después del informe de tesorería?", 80, 48000000, "E02", "E03"),
        ]):
            if fase:
                self.cargar(carpeta, f"E0{fase}")
            herramienta = "conciliar_estado_pago"
            meta = dict(objetivo="Monto respaldado", herramientas=[herramienta], partida="INST",
                        indicador="respaldado_clp")
            respuestas = [plan(meta), conforme(), llamadas(peticion("c", herramienta, partida="INST"))]
            if fase == 2:
                respuestas.append(fin("Respaldado 24000000 CLP [E1]."))  # Cifra de la fase anterior.
            respuestas.append(fin(f"Respaldado {monto} CLP [E1]."))
            if fase == 3:
                respuestas = self.tesoreria(meta)
            with patch("gateway.turno", side_effect=respuestas) as modelo:
                turno = self.escribir("chat", pregunta=pregunta, consentimiento=True,
                                      compartir_texto=True, proveedor="uno")["chat"][-1]
            previo = str(mensajes(modelo))
            if fase:
                self.assertIn("EP-8", previo)
                self.assertNotIn("24000000", previo)
                self.assertNotIn("48000000", previo)
            self.assertEqual(turno["conclusion"], respuestas[-1]["content"])
            estados = [m["estado"] for m in turno["suficiencia"]]
            if fase == 3:
                self.assertIn("Aunque dos importes sean iguales", modelo.call_args.args[1][0]["content"])
                self.assertEqual(estados, ["solo_cita", "confirmada", "confirmada", "confirmada"])
                self.assertEqual(turno["referencias"], ["E3", "E2"])
            else:
                self.assertEqual(estados, ["confirmada"])
            self.assertFalse(turno["parcial"])
            pago_actual, = [json.loads(p["dato"])["EP"] for p in turno["pasos"] if p["rol"] == herramienta]
            self.assertEqual(pago_actual["cantidad_aceptada"], puntos)
            self.assertEqual(pago_actual["respaldado_clp"], monto)
            self.assertEqual(pago_actual["fuentes"]["aceptacion_ito_firmada"]["folio"], acta)
            self.assertEqual(pago_actual["fuentes"]["abono"]["folio"], pago)
        # Quinta consulta del mismo hilo. No hay actas en la revisión nueva.
        ficha = json.loads((carpeta / "base/corte-4.json").read_text(encoding="utf-8"))
        self.api("obra", dict(accion="guardar", id=self.ctx["id"], revision=1, obra=ficha))
        self.ctx["revision"] = 2
        with patch("gateway.turno", side_effect=[
            plan(meta), conforme(), llamadas(peticion("c", herramienta, partida="INST")),
            fin("¿Qué acta vigente de inspección respalda la recepción?"),
        ]) as modelo:
            chat = self.escribir("chat", pregunta="¿Y en la nueva revisión?", consentimiento=True,
                                 compartir_texto=True, proveedor="uno")["chat"]
        self.assertEqual(len(chat), 5)
        self.assertIn("EP-8", str(mensajes(modelo)))
        self.assertTrue(chat[-1]["parcial"])
        actual = json.loads(chat[-1]["pasos"][0]["dato"])["EP"]
        self.assertEqual((actual["fuente"]["revision"], actual["estado"]), (2, "incompleto"))
        for dato in ("24000000", "48000000", "336000000"):
            self.assertNotIn(dato, str(modelo.call_args_list) + chat[-1]["conclusion"])
