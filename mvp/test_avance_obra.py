"""E250-02. La base es temporal y el transporte de los turnos está simulado."""

import json
import unittest
from unittest.mock import patch

import agente_obra_nativo
import avance_obra
import gestion
import harness
import suficiencia
import test_gestion
from test_harness import conforme, fin, llamadas, peticion
from test_mvp import file
from test_suficiencia import plan

CORTE = "2030-06-16"


class Avance(unittest.TestCase):
    def setUp(self):
        self.app = test_gestion.Gestion()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.api = self.app.api

    def obra(self, partida="MON", unidad="punto", total=100, validado=75):
        proyecto = test_gestion.proyecto()
        proyecto["partidas"] = [
            dict(proyecto["partidas"][0], codigo=partida, unidad=unidad, cantidad=total, avance=validado),
            proyecto["partidas"][1],
        ]
        oid = self.api("obra", dict(accion="guardar", obra=proyecto, corte=CORTE))["id"]
        self.ctx = dict(id=oid, partida=partida, revision=1)
        self.cursor = self.api("agentes", dict(self.ctx, accion="ver"))["cursor"]

    def escribir(self, accion, **kw):
        vista = self.api("agentes", dict(self.ctx, accion=accion, cursor=self.cursor, **kw))
        self.cursor = vista["cursor"]
        return vista

    def acta(self, texto, folio="RT-1", fecha=CORTE, asunto="Terreno", **kw):
        doc = f"{folio} | {fecha} | {asunto}\nPartida vinculada: {self.ctx['partida']}\n{texto}"
        return self.escribir("acta", archivo=file("nota-local.txt", doc.encode()), corte=fecha, **kw)

    def leer(self):
        sid = gestion.sesion(self.app.cookie)
        cat = agente_obra_nativo.capacidades(sid, self.ctx["id"], self.ctx["revision"])[0]
        return cat["consultar_terreno"].ejecutar(partida=self.ctx["partida"])

    def caso(self, partida, unidad, total, validado, instalacion, aceptacion, pregunta, incorrecta, correcta):
        self.obra(partida, unidad, total, validado)
        for folio, contenido in (instalacion, aceptacion):
            self.acta(contenido, folio)
        metas = [
            dict(objetivo=i, herramientas=["consultar_terreno"], indicador=i, partida=partida)
            for i in ("instalado", "aceptado")
        ]
        for n in range(3):
            respuestas = [
                plan(*metas), conforme(2),
                llamadas(peticion("t", "consultar_terreno", partida=partida)),
                fin(incorrecta), fin(correcta),
            ]
            with (self.subTest(intento=n),
                  patch("gateway.opciones", return_value=[dict(id="deepseek")]),
                  patch("gateway.turno", side_effect=respuestas) as modelo):
                resultado = self.escribir("chat", pregunta=pregunta, consentimiento=True, proveedor="deepseek")
                self.assertEqual(modelo.call_count, 5)
                self.assertNotIn("nota-local", str(modelo.call_args_list))
                self.assertNotIn(instalacion[1], str(modelo.call_args_list))
                turno = resultado["chat"][-1]
                self.assertEqual(turno["conclusion"], correcta)
                self.assertFalse(turno["parcial"])
                self.assertEqual([o["estado"] for o in turno["suficiencia"]], ["confirmada"] * 2)
                terreno = json.loads(turno["pasos"][0]["dato"])["R04"]
                medidas = {f["indicador"]: f for f in terreno["mediciones"]}
                for indicador, folio in (("instalado", instalacion[0]), ("aceptado", aceptacion[0])):
                    f = medidas[indicador]
                    self.assertEqual((f["partida"], f["unidad"], f["corte"]), (partida, unidad, CORTE))
                    self.assertEqual((f["fuente"]["folio"], f["fuente"]["ref"]), (folio, "F3"))
                self.assertEqual(medidas["validado"]["fuente"]["tipo"], "programa")
                self.assertEqual(medidas["aceptado"]["valor"], validado)
                self.assertEqual([(c["folio"], c["ref"], c["cita"]) for c in turno["citas_actas"]],
                                 [(instalacion[0], "F3", "E1"), (aceptacion[0], "F3", "E1")])

    @patch("gateway.opciones", return_value=[dict(id="deepseek")])
    def test_chat_abre_solo_el_parrafo_de_la_medicion_confirmada(self, _):
        self.obra("INST")
        instalados = "Se contabilizan 85 puntos instalados."
        aceptados = "Medición acumulada firmada. Se reciben conformes los puntos 1 al 75."
        self.acta(instalados, "D04")
        self.acta(aceptados, "D05")
        for campo, texto, folio, parrafo in (
            ("instalado", "85 puntos instalados en D04", "D04", instalados),
            ("aceptado", "75 puntos aceptados en D05", "D05", aceptados),
            ("validado", "75 puntos validados en el programa", None, None),
        ):
            meta = dict(objetivo=campo, herramientas=["consultar_terreno"], indicador=campo, partida="INST")
            respuestas = [plan(meta), conforme(), llamadas(peticion("t", "consultar_terreno", partida="INST")),
                          fin(texto + ", corte " + CORTE + ", revisión 1 [E1].")]
            with self.subTest(campo=campo), patch("gateway.turno", side_effect=respuestas):
                vista = self.escribir("chat", pregunta="¿Cuánto se ha " + campo + "?",
                                      consentimiento=True, proveedor="deepseek")
                turno = vista["chat"][-1]
                self.assertFalse(turno["parcial"])
                if not folio:
                    self.assertFalse(turno["citas_actas"])
                    continue
                cita, = turno["citas_actas"]
                self.assertEqual((cita["cita"], cita["folio"]), ("E1", folio))
                acta = next(r for r in vista["registros"] if r["id"] == cita["acta"])
                self.assertEqual(acta["fragmentos"][cita["ref"]]["texto"], parrafo)
                self.assertNotIn(parrafo, str(turno))

    def test_inst_por_concepto_tres_turnos(self):
        self.caso(
            "INST", "punto", 100, 75,
            ("D04", "Se contabilizan 85 puntos instalados. Del 86 al 90 permanecen en taller."),
            ("D05", "Medición acumulada firmada. Se reciben conformes los puntos 1 al 75."),
            "¿Cuántos puntos están instalados en obra y cuántos aceptados?",
            "INST: Hay 75 de 100 puntos instalados en obra. [E1]",
            "INST tiene 85 puntos instalados según D04 [E1]. Aceptados 75 puntos según D05 [E1].",
        )

    def test_rev_por_concepto_tres_turnos(self):
        self.caso(
            "REV", "m²", 7500, 4800,
            ("D01", "Se instalaron 6.000 m² de revestimientos interiores. El total contratado es de 7.500 m²."),
            ("D02", "Superficie aceptada de REV, 4.800 m². Los sectores observados quedan pendientes. "
                    "No se firma recepción por sola declaración del instalador."),
            "¿Qué superficie se instaló y cuál se aceptó?",
            "REV: Se instalaron 4800 m² de un total de 7500 m², según el registro de terreno [E1].",
            "Se instalaron 6.000 m² de REV según D01 [E1]. D02 acredita 4.800 m² aceptados [E1].",
        )

    def test_validado_no_prueba_ninguna_otra_magnitud(self):
        self.obra()
        f = self.leer()
        self.assertEqual(f["sin_respaldo"], [k for k in avance_obra.INDICADORES if k != "validado"])
        evidencias = {"1": dict(datos=f)}
        harness.verificar("Avance validado de 75 puntos [E1]", evidencias)
        harness.verificar("Avance validado de 75 puntos [E1]. No hay puntos instalados confirmados.", evidencias)
        with self.assertRaises(ValueError):
            harness.verificar("Avance validado de 75 puntos [E1]. Están instalados y pagados.", evidencias)
        for frase in ("75 puntos", "75 puntos validados y pagados", "75 puntos instalados",
                      "Los puntos se pagaron", "Ya fueron instalados", "75 puntos validados y están instalados",
                      "Se aceptaron 75 puntos", "75 pagados", "Pago de 75 puntos",
                      "Se facturaron 75 puntos", "Declarado 75 puntos", "75 de 100 puntos instalados"):
            with self.subTest(frase=frase), self.assertRaises(ValueError):
                harness.verificar(frase + " [E1]", evidencias)

    def test_seis_indicadores_y_abono_sin_conversion(self):
        self.obra()
        v = self.acta("\n".join(f"MON. Avance {k} {n} puntos." for k, n in
                               zip(avance_obra.INDICADORES, (95, 83, 75, 66, 50, 41))))
        self.assertFalse(v["conflictos"])
        self.assertEqual({h["campo"] for h in v["fuentesCorreccion"]}, set(avance_obra.INDICADORES))
        self.acta("Pagado 23000 CLP.", "AB-5")
        datos = self.leer()
        self.assertFalse(datos["sin_respaldo"])
        pagos = {(h["valor"], h["unidad"]) for h in datos["mediciones"] if h["indicador"] == "pagado"}
        self.assertEqual(pagos, {(41, "punto"), (23000, "CLP")})
        harness.verificar("Pagados 23000 CLP [E1].", {"1": dict(datos=datos)})
        for texto in ("Facturado 41 puntos", "Pagados 23000 puntos", "Pagados 41 CLP"):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                harness.verificar(texto + " [E1].", {"1": dict(datos=datos)})

    def test_solo_evidencia_vigente_de_la_partida(self):
        self.obra()
        self.acta("Se contabilizan 83 puntos instalados.", "RT-3")
        id_primero = self.cursor
        self.acta("Se contabilizan 87 puntos instalados.", "RT-4")
        self.assertEqual(self.leer()["conflictos_medicion"][0]["indicador"], "instalado")
        self.assertIn("instalado", self.leer()["sin_respaldo"])
        self.escribir("anulacion", acta=id_primero, motivo="Medición corregida")
        datos = self.leer()
        self.assertFalse(datos["conflictos_medicion"])
        self.assertEqual(next(h for h in datos["mediciones"] if h["indicador"] == "instalado")["valor"], 87)
        self.ctx.update(partida="B")
        self.assertIn("instalado", self.leer()["sin_respaldo"])

    def test_descarta_notas_rangos_y_documentos_dudosos(self):
        self.obra()
        for i, (asunto, texto) in enumerate((
            ("Acta no firmada", "Se reciben conformes los puntos 1 al 55."),
            ("Acta sin firma", "Se reciben conformes los puntos 1 al 45."),
            ("Acta firmada", "Se reciben conformes los puntos 1 al 101."),
            ("Acta firmada", "Se reciben conformes los puntos 15 al 56."),
            ("Inspección", "Superficie aceptada de B, 40 puntos."),
            ("Propuesta", "Se contabilizan 93 puntos instalados."),
            ("Medición", "Se contabilizan 62 kg instalados."),
            ("Inspección", "Partida vinculada: B\nSe aceptaron 42 puntos."),
            ("Inspección", "Sin firma. Se aceptaron 52 puntos."),
            ("Terreno", "No se instalaron 60 puntos."),
            ("Terreno", "Nota interna\nSe instalaron 64 puntos."),
            ("Tesorería", "Uso interno\nSe pagaron 1000 CLP."),
            ("Tesorería", "Confidencial\nSe pagaron 3000 CLP."),
        )):
            self.acta(texto, f"T{i}", asunto=asunto)
        self.assertEqual([h["indicador"] for h in self.leer()["mediciones"]], ["validado"])

    def test_cita_de_fragmento_autorizado_de_grail_y_terreno(self):
        self.obra()
        texto = "Se contabilizan 85 puntos instalados."
        self.acta(texto, "D04")
        self.acta("Medición acumulada firmada. Se reciben conformes los puntos 1 al 75.", "D05")
        fila = dict(tipo="acta", partida="MON", fecha_hecho=CORTE, estado="vigente", fragmento="F3",
                    contenido=texto, folio="D04", fuente="memoria_obra:2", observacion="grail",
                    ubicacion=dict(ref="F3", unidad="punto", cantidad=100, corte=CORTE, asunto="Terreno"))
        e = {"1": dict(datos=self.leer()), "2": dict(datos=dict(evidencias=[fila], estado="verificada"))}
        vinculados = {}
        harness.verificar("D04 registra 85 puntos instalados [E2][E1].", e, vinculados)
        self.assertEqual(vinculados["2"][0]["indicador"], "instalado")
        self.assertEqual(vinculados["2"][0]["ruta"], "/evidencias/0/contenido")
        for texto in ("75 puntos aceptados según D04 [E1]", "D05 indica 85 puntos instalados [E1]",
                      "100 puntos instalados [E2]", "85 puntos aceptados [E2]", "85 m² instalados [E2]"):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                harness.verificar(texto, e)
        fila.update(contenido='{"campo":"instalado","valor":100,"unidad":"punto"}')
        with self.assertRaises(ValueError):
            harness.verificar("100 puntos instalados [E2]", e)

    def test_reemplazo_acumulado_y_unidades_sin_inferir(self):
        self.obra()
        self.acta("Medición acumulada firmada. Se reciben conformes los puntos 1 al 61.", "IT-9")
        self.acta("Resultados satisfactorios de los puntos 62 a 65.", "IT-10", "2030-06-17")
        def aceptado():
            return next(h for h in self.leer()["mediciones"] if h["indicador"] == "aceptado")
        self.assertEqual(aceptado()["valor"], 61)
        self.acta("Quedan aceptados los puntos 1 al 65 acumulados.", "IT-11", "2030-06-18", "Acta firmada")
        self.assertEqual(aceptado()["valor"], 65)
        self.assertEqual(aceptado()["fuente"]["folio"], "IT-11")
        self.acta("Se instalaron 3 puntos.", "TE-92")
        with self.assertRaises(ValueError):
            harness.verificar("Se instalaron 3.000 puntos [E1]", {"1": dict(datos=self.leer())})

    def test_fecha_de_archivo_y_ambito_de_notas(self):
        self.obra()
        v = self.acta("Uso interno\nMON. Avance pagado 50 puntos.")
        self.assertFalse(v["registros"][0]["datos"]["hechos"])
        doc = file("acta.txt", b"A04 | 2030-06-17 | Terreno\nPartida: MON\nMON. Avance instalado 84 punto.")
        v = self.escribir("acta", archivo=doc, corte=CORTE)
        self.assertFalse(v["registros"][0]["datos"]["hechos"])
        self.assertEqual([h["indicador"] for h in self.leer()["mediciones"]], ["validado"])

    def test_el_folio_de_otra_columna_no_acredita_la_meta(self):
        self.obra()
        self.acta("Se instalaron 85 puntos.", "TA-5")
        self.acta("Se aceptaron 75 puntos.", "TA-6")
        paso = dict(solicitud=dict(herramienta="consultar_terreno", referencia="E1",
                                    argumentos=dict(partida="MON")), datos=dict(R04=self.leer()))
        meta = dict(id="O1", objetivo="Instalación", herramientas=["consultar_terreno"],
                    partida="MON", indicador="instalado", identificador="TA-6")
        self.assertEqual(suficiencia.evaluar([meta], [paso])[0]["estado"], "sin_hecho")
        meta["identificador"] = "TA-5"
        self.assertEqual(suficiencia.evaluar([meta], [paso])[0]["estado"], "recuperada")
