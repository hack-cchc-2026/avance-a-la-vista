"""La vigencia, la proyección y el respaldo proceden del mismo cierre de DEMO-01."""
import unittest
from unittest.mock import patch

import chat_nativo
import cobertura
import fechas_respuesta
import harness
import servicio
import supervisor_grail
import test_mvp
from test_chat import enviar
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan


class Promesa(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.enterContext(patch.object(supervisor_grail, "habilitado", False))

    def datos(self):
        panel = self.app.req("estado")
        herramienta = chat_nativo.capacidades(servicio.DB, panel, {}, {})["evaluar_promesa"]
        self.assertFalse(herramienta.validar({"personas": 12}))
        return herramienta.ejecutar()

    def test_promesa_de_partida_separa_fechas_y_reservas_de_la_obra(self):
        pregunta = "El administrador promete terminar P165 el 18 de abril. Es creible esa promesa?"
        meta = dict(objetivo="Contrastar la promesa", partida="P165", herramientas=["evaluar_promesa"], indicador="fin")
        for n, termino, dias, entrega, atraso in (
                (8, "2026-04-27", 9, "2026-09-04", 4), (12, "2026-04-23", 5, "2026-08-31", 0)):
            if n == 12:
                self.app.accion("dotacion", personas=n)
            antes = self.app.req("estado")
            resumen = (
                f"No es creíble. El administrador promete terminar P165 el 2026-04-18, pero con {n} personas "
                f"el término se proyecta para el {termino}, {dias} días después [E1].\n\n"
                f"Para la obra, entrega proyectada para {entrega}, con {atraso} días de atraso. "
                "Hay 0 de 4 respaldos confirmados [E1].\n\n"
                "Antes de decidir, confirmar dotación y frentes con Jefatura de terreno, reposición de placa "
                "con Bodega, fabricación y oferta con Administración y presupuesto con Dirección de obra [E1]."
            )
            turnos = [plan(meta), conforme(), llamadas(peticion("p", "evaluar_promesa", partida="P165")),
                      fin(resumen.replace(termino, "2026-04-19")),
                      fin(resumen.replace("No es creíble.", "La promesa está confirmada.")), fin(resumen)]
            with self.subTest(n=n), patch("gateway.turno", side_effect=turnos) as modelo:
                r = enviar(self.app, pregunta)
                self.assertEqual(modelo.call_count, len(turnos))
                self.assertFalse(r.get("parcial"))
                self.assertEqual(r["texto"], resumen)
                self.assertEqual(r["referencias"], ["E1"])
                self.assertEqual(r["suficiencia"][0]["estado"], "confirmada")
                rutas = {h["ruta"] for h in r["pasos"][0]["hechos"]}
                self.assertTrue({"/contraste_partida/fin", "/contraste_partida/fecha_indicada",
                                 "/contraste_partida/diferencia_dias", "/entrega", "/atraso"} <= rutas, rutas)
                self.assertEqual(antes, self.app.req("estado"))

    def test_comparacion_solo_con_fecha_y_partida_explicitas(self):
        panel = self.app.req("estado")

        def herramienta(pregunta):
            return chat_nativo.capacidades(servicio.DB, panel, {}, {}, pregunta=pregunta)["evaluar_promesa"]

        for texto in ("P165", "18 de abril", "P165 el 31 de abril", "P165 o P123 el 18 de abril",
                      "P165 el 18 de abril o el 19 de abril"):
            self.assertFalse(herramienta(texto).validar({"partida": "P165"}))
        h = herramienta("P165 el 2026-04-29")
        self.assertFalse(h.validar({"partida": "P123"}))
        self.assertFalse(h.validar({"partida": "P165", "fecha_indicada": "2026-04-18"}))
        self.assertNotIn("contraste_partida", h.ejecutar())
        c = h.ejecutar(partida="P165")["contraste_partida"]
        self.assertEqual((c["fecha_indicada"], c["diferencia_dias"], c["relacion"]), ("2026-04-29", 2, "antes"))

    def test_acepta_redaccion_libre_y_rechaza_contenido_falso(self):
        meta = dict(objetivo="Contrastar la promesa", partida="P165", herramientas=["evaluar_promesa"], indicador="fin")
        bueno = ("No es creíble. P165 termina el 27 de abril y prometieron el 18 de abril, 9 días antes [E1]. "
                 "La obra se entregaría el 4 de septiembre de 2026 [E1].")
        malos = [bueno.replace("27 de abril", "19 de abril"), bueno.replace("9 días", "6 días"),
                 bueno.replace("No es creíble.", "La promesa está confirmada."),
                 "No es creíble. La obra se entregaría el 4 de septiembre de 2026 [E1]."]
        base = [plan(meta), conforme(), llamadas(peticion("p", "evaluar_promesa", partida="P165"))]
        for malo in [None, *malos]:
            turnos = base + ([fin(malo)] if malo else []) + [fin(bueno)]
            with self.subTest(malo=malo), patch("gateway.turno", side_effect=turnos) as modelo:
                r = enviar(self.app, "Prometen terminar P165 el 18 de abril. Es creíble?")
                self.assertEqual(modelo.call_count, len(turnos))
                self.assertFalse(r.get("parcial"))
                self.assertIn("P165 termina el 2026-04-27", r["texto"])
                self.assertIn("entregaría el 2026-09-04 [E1]", r["texto"])

    def test_partida_por_nombre_y_fuente_de_direccion(self):
        pregunta = "Prometen terminar Pavimento de terciado estructural del Bloque D el 18 de abril. Es creíble?"
        bueno = "No es creíble. El término proyectado es el 27 de abril, 9 días después del 18 de abril [E1]."
        for herramienta in ("evaluar_promesa", "consultar_direccion"):
            meta = dict(objetivo="Contrastar la promesa", partida="P165", herramientas=[herramienta], indicador="fin")
            turnos = [plan(meta), conforme(), llamadas(peticion("p", herramienta, partida="P165")),
                      fin(bueno + " El atraso costará $7.000.000 [E1].")]
            with self.subTest(herramienta=herramienta), patch("gateway.turno", side_effect=turnos) as modelo:
                r = enviar(self.app, pregunta)
                self.assertEqual(modelo.call_count, 4)
                self.assertFalse(r.get("parcial"))
                self.assertIn("2026-04-27, 9 días después del 2026-04-18 [E1]", r["texto"])
                self.assertNotIn("7.000.000", r["texto"])
                self.assertIn("Se omitió una frase", r["texto"])

    def test_auditoria_fallida_no_impide_un_calculo_del_cierre(self):
        meta = dict(objetivo="Contrastar la promesa", partida="P165", herramientas=["evaluar_promesa"], indicador="fin")
        consulta = [llamadas(peticion("p", "evaluar_promesa", partida="P165")),
                    fin("No es creíble. P165 termina el 27 de abril, 9 días después del 18 de abril [E1].")]
        rechazo = llamadas(peticion("a", "auditar_plan", estado="corregir", cubiertos=[], errores=["omision"],
                                    fragmentos=[]))
        invalido = llamadas(peticion("a", "auditar_plan", estado="completo", cubiertos=[]))
        for previos in ([plan(meta), invalido], [plan(meta), rechazo, plan(meta), rechazo]):
            with self.subTest(n=len(previos)), patch("gateway.turno", side_effect=previos + consulta) as modelo:
                r = enviar(self.app, "Prometen terminar P165 el 18 de abril. Es creíble?")
                self.assertEqual(modelo.call_count, len(previos) + 2)
                self.assertFalse(r.get("parcial"))
                self.assertIn("2026-04-27", r["texto"])

    def test_auditoria_fallida_sigue_bloqueando_documentos(self):
        meta = dict(objetivo="Revisar el acta", herramientas=["buscar_grail"])
        invalido = llamadas(peticion("a", "auditar_plan", estado="completo", cubiertos=[]))
        with patch("gateway.turno", side_effect=[plan(meta), invalido]):
            self.assertEqual(enviar(self.app, "Qué dice el acta de P165?")["parcial"], "plan_invalido")

    def test_comparar_escenarios_ofrece_todas_las_dotaciones(self):
        panel = self.app.req("estado")
        catalogo = chat_nativo.capacidades(servicio.DB, panel, {}, {})
        guia = cobertura.comparacion_abierta(catalogo)
        self.assertIn("6, 8, 12 personas", guia)
        self.assertIn(guia, cobertura.guia(catalogo))
        self.assertEqual(cobertura.comparacion_abierta({}), "")

    def test_plan_mal_formado_se_limpia_o_se_rehace(self):
        def borrador(**campos):
            return llamadas(peticion("pl", "delimitar_escenarios", personas=[], **campos))

        meta = dict(objetivo="Evaluar la entrega", herramientas=["evaluar_promesa"], indicador="entrega")
        consulta = [conforme(), llamadas(peticion("p", "evaluar_promesa")),
                    fin("No es creíble en las condiciones actuales. Entrega 2026-09-04 [E1].")]
        for planes in (
            [borrador(metas=[dict(meta, partida=None)], aclaracion="¿Qué corte?", supuestos=[{}])],
            [borrador(metas=[dict(meta, objetivo="Evaluar la entrega. " * 20)])],
            [borrador(metas=[dict(meta, herramientas=["inexistente"])]), plan(meta)],
        ):
            turnos = planes + consulta
            with self.subTest(n=len(turnos)), patch("gateway.turno", side_effect=turnos) as modelo:
                r = enviar(self.app, "Prometen entregar la obra el 31 de agosto, es creíble?")
                self.assertEqual(modelo.call_count, len(turnos))
                self.assertFalse(r.get("parcial"))
                self.assertIn("2026-09-04", r["texto"])

    def test_no_niega_el_efecto_del_refuerzo_si_el_cierre_lo_muestra(self):
        meta = dict(objetivo="Evaluar la entrega", herramientas=["evaluar_promesa"], indicador="entrega")
        texto = ("No es creíble en las condiciones actuales. Entrega 2026-09-04 [E1].\nObjetivo 2026-08-31 [E1].\n"
                 "Atraso 4 días [E1].\nReforzar Pavimento de terciado estructural no cambia la entrega [E1].")
        turnos = [plan(meta), conforme(), llamadas(peticion("p", "evaluar_promesa")), fin(texto)]
        with patch("gateway.turno", side_effect=turnos):
            r = enviar(self.app, "Prometen entregar la obra el 31 de agosto. Es creíble?")
        self.assertIn("No es creíble", r["texto"])
        self.assertIn("2026-09-04", r["texto"])
        self.assertNotIn("no cambia la entrega", r["texto"])
        self.assertFalse(r.get("parcial"))

    def test_fechas_en_espanol_contra_las_fuentes(self):
        f = fechas_respuesta.normalizar
        self.assertEqual(f("Termina el 27 de abril.", "2026-04-27"), "Termina el 2026-04-27.")
        self.assertEqual(f("El 4 sept 2026 y 4 sep. 2026", "2026-09-04 4 sept 2026"), "El 4 sept 2026 y 2026-09-04")
        self.assertEqual(f("Son 9 marcos y 3 mayores", ""), "Son 9 marcos y 3 mayores")
        for texto, origen in (("27 de abril", "2026-04-28"), ("27 de abril de 2025", "2026-04-27"),
                              ("27 de abril", "2025-04-27 2026-04-27")):
            with self.subTest(texto=texto, origen=origen), self.assertRaises(ValueError):
                f(texto, origen)

    def test_parcial_no_confunde_el_dictamen_global_con_el_de_la_partida(self):
        meta = dict(objetivo="Evaluar el término de P165", herramientas=["evaluar_promesa"], indicador="fin")
        turnos = [plan(meta), conforme(), llamadas(peticion("p", "evaluar_promesa", partida="P165")),
                  *[fin("P165 termina el 2026-04-19 [E1].")] * 6]
        with patch("gateway.turno", side_effect=turnos):
            r = enviar(self.app, "¿Es creíble que P165 termine el 18 de abril?")
        self.assertEqual(r["parcial"], "cita_invalida")
        self.assertFalse(r["guardado"])
        self.assertNotIn("2026-04-19", r["texto"])
        self.assertNotIn("contradicha", r["texto"])
        for s in ("2026-04-18", "2026-04-27", "9 días después", "2026-09-04", "Bodega", "[E1]"):
            self.assertIn(s, r["texto"])
        self.assertIn("/contraste_partida/fin", [h["ruta"] for h in r["pasos"][0]["hechos"]])

    def test_dotacion_no_confirma_respaldos(self):
        inicial = self.datos()
        self.assertEqual((inicial["promesa"], inicial["entrega"], inicial["atraso"]),
                         ("Contradicha", "2026-09-04", 4))
        self.app.accion("dotacion", personas=12)
        d = self.datos()
        self.assertEqual((d["entrega"], d["objetivo"], d["promesa"]),
                         ("2026-08-31", "2026-08-31", "Condicionada"))
        self.assertEqual(d["criticas"], ["P123", "P148", "P165"])
        self.assertEqual((d["confirmados"], d["total_respaldos"]), (0, 4))
        self.assertEqual(d["responsables_pendientes"], {
            "Dotación y frentes": "Jefatura de terreno", "Reposición de placa": "Bodega",
            "Fabricación y oferta": "Administración", "Presupuesto y atribuciones": "Dirección de obra"})
        for clave in servicio.CHECKS:
            self.app.accion("validar", clave=clave, valor=True)
        d = self.datos()
        self.assertEqual(d["promesa"], "Respaldada")
        self.assertEqual(d["responsables_pendientes"], {})
        self.assertIsNone(self.app.req("estado")["estado"]["decision"])

    def test_ruta_sin_recuperacion(self):
        self.app.accion("dotacion", personas=12)
        self.app.aplicar("04_ruta.xlsx")
        d = self.datos()
        self.assertEqual((d["entrega"], d["objetivo"], d["atraso"]), ("2026-09-16", "2026-08-31", 16))
        self.assertEqual(d["criticas"], ["P040"])
        self.assertTrue(d["reforzar_no_cambia_entrega"])
        with self.assertRaises(ValueError):
            harness.verificar("Entrega proyectada para 2026-08-31 [E1].", {"1": dict(codigo="C01", datos=d)})

    def test_chat_verifica_fecha_aunque_coincida_con_objetivo(self):
        self.app.accion("dotacion", personas=12)
        antes = self.app.req("estado")
        meta = dict(objetivo="Entrega proyectada", herramientas=["evaluar_promesa"], indicador="entrega")
        turnos = [plan(meta), conforme(), llamadas(peticion("p", "evaluar_promesa")),
                  fin("Entrega proyectada para 2026-08-31 [E1]. La promesa está condicionada [E1].")]
        with patch("gateway.turno", side_effect=turnos):
            r = enviar(self.app, "¿Qué fecha proyecta la obra?")
        self.assertFalse(r.get("parcial"))
        self.assertEqual(r["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual(r["pasos"][0]["hechos"][0]["ruta"], "/entrega")
        self.assertEqual(antes, self.app.req("estado"))

    def test_parcial_conserva_el_cierre_vigente(self):
        for n in (6, 8, 12):
            self.app.accion("dotacion", personas=n)
        meta = dict(objetivo="Credibilidad de la promesa", herramientas=["evaluar_promesa"])
        turnos = [plan(meta), conforme(), llamadas(peticion("p", "evaluar_promesa")),
                  *[fin("Entrega proyectada para 2026-09-04 [E1].")] * 6]
        with patch("gateway.turno", side_effect=turnos):
            r = enviar(self.app, "¿Es creíble la promesa de entrega?")
        self.assertTrue(r["parcial"])
        for valor in ("12 personas", "2026-08-31", "condicionada", "Bodega", "[E1]"):
            self.assertIn(valor, r["texto"])
        self.assertNotIn("2026-09-04", r["texto"])

    def test_antecedente_debe_identificarse(self):
        import suficiencia

        h = dict(historico=True, indicador="personas", valor="8", segmento=1)
        with self.assertRaises(ValueError):
            suficiencia.validar_vigencia("8 personas [E1]", {"1": [h]})
        balance = [dict(id="O1", estado="confirmada", referencias=["E1"])]
        texto = suficiencia.informe(balance, {"1": [h]}, "8 personas [E1]",
                                    metas=[dict(id="O1", historica=True)])
        self.assertIn("En un cierre anterior, se consideraban 8 personas", texto)
        suficiencia.validar_vigencia(texto, {"1": [h]})

    def test_documentacion_pendiente_no_oculta_la_proyeccion(self):
        import suficiencia

        datos = self.datos()
        paso = dict(solicitud=dict(herramienta="evaluar_promesa", referencia="E1"), datos={"C01": datos})
        balance = [dict(id="O1", estado="confirmada", objetivo="Condiciones pendientes", referencias=["E1"]),
                   dict(id="O2", estado="memoria_desactivada", objetivo="Acta de origen",
                        detalle="Memoria desactivada", referencias=["E2"])]
        texto = suficiencia.informe(balance, {}, pasos=[paso])
        self.assertIn("Reposición de placa (Bodega)", texto)
        self.assertIn("Memoria documental desactivada", texto)
