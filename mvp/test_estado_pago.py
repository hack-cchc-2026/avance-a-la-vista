"""E250-05. Conciliación, cita y acceso al comprobante del cobro."""
import importlib.util
import json
import unittest
from unittest.mock import patch

import agente_obra_nativo
import alcance_obra
import estado_pago
import harness
import suficiencia
import test_actas_grail
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan

PARTIDA = dict(codigo="INST", cantidad=100, unidad="punto")
HERRAMIENTA = "conciliar_estado_pago"
META = dict(objetivo="Verificar si el monto respaldado cubre la solicitud", herramientas=[HERRAMIENTA],
            partida="INST", indicador="respaldado_clp", unidad="CLP")


def fila(folio, asunto, texto, dia=16):
    return dict(folio=folio, asunto=asunto, texto=texto, corte=f"2030-06-{dia}",
                ref="F3", evento=100*dia+int(folio[1:]), restringida=False)


CONTRATO = fila("D01", "Contrato · SC-9", "Se contrataron 100 puntos de instalaciones por 480.000.000 CLP netos. "
                "Valorización lineal por punto.")
ABONO = fila("D02", "Tesorería · comprobante", "Acumulado efectivamente pagado a SC-9 hasta el estado anterior, "
             "336.000.000 CLP. No hay otros abonos registrados al corte.")
SOLICITUD = fila("D03", "Contratista · EP-8", "Solicito valorizar 90 puntos acumulados. El cobro nuevo es de "
                 "96.000.000 CLP. Se adjuntó protocolo preliminar sin firma de inspección.")
TERRENO = fila("D04", "Terreno · medición", "Se contabilizan 85 puntos instalados.")
ITO = fila("D05", "ITO · acta 7", "Medición acumulada firmada. Se reciben conformes los puntos 1 al 75.")
CALIDAD = fila("D06", "Calidad · pendientes", "Los puntos 76 a 80 esperan firma sobre pruebas realizadas.")
REGLA = fila("D07", "Contrato · anexo", "El pago de SC-9 se calcula sobre aceptación acumulada firmada por ITO "
             "menos abonos previos.")
BASE = [CONTRATO, ABONO, SOLICITUD, TERRENO, ITO, CALIDAD, REGLA]
MANDATO = fila("D10", "Gerencia · mandato", "La decisión de desembolso corresponde a jefatura financiera.")
PROTOCOLO = fila("E01", "Calidad · protocolo C", "Pruebas satisfactorias. Falta recepción formal de inspección.", 17)
ACTA = fila("E02", "ITO · acta 8 firmada", "En reemplazo del borrador 8, quedan aceptados los puntos 1 al 80 acumulados.", 18)
CONFIRMACION = fila("E03", "Tesorería · confirmación", "La solicitud EP-8 continúa en revisión. El acumulado pagado "
                    "sigue siendo 336.000.000 CLP. No se ha transferido el monto recién respaldado.", 19)


def calcular(filas):
    return estado_pago.conciliar(PARTIDA, dict(estado="verificada", evidencias=filas))


class Conciliacion(unittest.TestCase):
    def test_acumulados_por_fecha_y_sin_transferencia(self):
        filas = [*BASE, MANDATO]
        for evento, aceptado, respaldo, exposicion, folio, pago in (
            (None, 75, 24, 72, "D05", "D02"), (PROTOCOLO, 75, 24, 72, "D05", "D02"),
            (ACTA, 80, 48, 48, "E02", "D02"), (CONFIRMACION, 80, 48, 48, "E02", "E03"),
        ):
            if evento:
                filas.insert(0, evento)
            r = calcular(filas + [ABONO, ITO])
            self.assertEqual(r["cantidad_aceptada"], aceptado)
            self.assertEqual(r["respaldado_clp"], respaldo*10**6)
            self.assertEqual(r["expuesto_clp"], exposicion*10**6)
            self.assertEqual(r["pagado_clp"], 336_000_000)
            self.assertEqual(r["fuentes"]["aceptacion_ito_firmada"]["folio"], folio)
            self.assertEqual(r["fuentes"]["abono"]["folio"], pago)
            self.assertEqual("protocolo_sin_recepcion" in r["fuentes"], evento is PROTOCOLO)
            self.assertEqual("sin_transferencia" in r["fuentes"], evento is CONFIRMACION)
            self.assertFalse(r["autorizacion"])
            self.assertEqual(r["decision"], "jefatura financiera")

    def test_precio_variable_tope_y_abono_superior(self):
        for total, respaldo, saldo in ((500, 39, 39), (600, 96, 114), (400, 0, -36)):
            contrato = dict(CONTRATO, texto=CONTRATO["texto"].replace("480", str(total)))
            r = calcular([contrato, *BASE[1:]])
            self.assertEqual(r["precio_unitario_clp"], total*10000)
            self.assertEqual(r["saldo_clp"], saldo*10**6)
            self.assertEqual((r["respaldado_clp"], r["expuesto_clp"]), (respaldo*10**6, (96-respaldo)*10**6))
            self.assertEqual(r["decision"], "humana")
        r = calcular([dict(CONTRATO, texto=CONTRATO["texto"].replace("000 CLP", "001 CLP")), *BASE[1:]])
        self.assertNotIn("precio_unitario_clp", r)

    def test_otra_unidad_contrato_cobro_y_redaccion(self):
        p = dict(codigo="RED", cantidad=200, unidad="metro")
        actas = [
            fila("C11", "Contrato: SC-71", "Se contrataron 200 metros por 9.000.000 CLP. Pago lineal por metro."),
            fila("C12", "Contrato: anexo", "La valorización de SC-71 se determina como la medición acumulada "
                 "firmada por la ITO, deduciendo los pagos anteriores."),
            fila("S13", "Contratista: EP-32", "Monto solicitado: 1.500.000 CLP."),
            fila("A14", "ITO: acta 11 firmada", "Quedan aceptados los metros 1 al 40 acumulados."),
            fila("T15", "Tesorería: cierre", "Acumulado pagado: 1.000.000 CLP. No se transfirió el importe respaldado."),
            fila("M16", "Gerencia: mandato", "La autorización del pago corresponde a la jefatura financiera."),
        ]
        r = estado_pago.conciliar(p, dict(estado="verificada", evidencias=actas))
        self.assertEqual((r["subcontrato"], r["solicitud"], r["precio_unitario_clp"]), ("SC-71", "EP-32", 45_000))
        self.assertEqual((r["respaldado_clp"], r["expuesto_clp"]), (800_000, 700_000))
        self.assertEqual(r["decision"], "jefatura financiera")
        self.assertEqual(r["fuentes"]["sin_transferencia"]["folio"], "T15")

    def test_no_inferir_aceptacion_ni_suplir_pagos_ausentes(self):
        for faltante in (CONTRATO, ABONO, SOLICITUD, ITO, REGLA):
            r = calcular([x for x in BASE if x != faltante] + [PROTOCOLO])
            self.assertEqual(r["estado"], "incompleto")
            self.assertNotIn("respaldado_clp", r)
        for f in (dict(ITO, restringida=True), dict(ITO, asunto="Contratista · acta firmada"),
                  dict(ITO, asunto="ITO · borrador"), dict(ITO, texto=ITO["texto"].replace("firmada", "sin firma")),
                  dict(ITO, texto=ITO["texto"].replace("1 al", "51 al"))):
            r = calcular([x for x in BASE if x != ITO] + [f, PROTOCOLO])
            self.assertEqual(r["faltantes"], ["aceptacion_ito_firmada"])
            self.assertNotIn("expuesto_clp", r)

    def test_no_cruzar_contratos_ni_escoger_entre_versiones_en_conflicto(self):
        for otra in (dict(ABONO, texto=ABONO["texto"].replace("336", "300")),
                     dict(CONTRATO, asunto="Contrato · SC-91"), dict(SOLICITUD, asunto="Contratista · EP-9"),
                     dict(ITO, texto=ITO["texto"].replace("75", "71"))):
            r = calcular([*BASE, otra])
            self.assertEqual(r["estado"], "contradiccion")
            self.assertNotIn("respaldado_clp", r)
        for estado in ("pendiente", "inconsistente", "desactualizada", "no_disponible"):
            r = estado_pago.conciliar(PARTIDA, dict(estado=estado, evidencias=BASE))
            self.assertEqual(r["estado"], estado)
            self.assertNotIn("respaldado_clp", r)

    def test_una_cifra_no_acredita_otro_concepto_ni_da_autorizacion(self):
        datos = calcular(BASE)
        fuentes = {"1": dict(codigo="EP", datos=datos)}
        for falsa in ("Pagado 24000000 CLP", "Respaldado 72000000 CLP", "Expuesto 96000000 CLP",
                      "Respaldado 24000000 USD", "Aceptados 85 puntos", "Autorizo el pago",
                      "Paga el cobro", "Se aprobó el pago", "El pago está aprobado", "Se autoriza el pago",
                      "Se ha transferido el saldo", "Jefatura financiera decide", "SC-91", "Según D06",
                      "Acta 8", "Acta firmada N.º 8", "Según EP-9", "Con respaldo 24000000 millones CLP",
                      "Pagado 336000000 CLP según D05", "Aceptado según acta ITO 8 por 360000000 CLP"):
            with self.subTest(falsa=falsa), self.assertRaises(ValueError):
                harness.verificar(falsa+" [E1].", fuentes)
        hechos = {}
        texto = ("Si se paga el cobro completo quedarían expuestos 72000000 CLP [E1]. "
                 "Con respaldo 24.000.000 CLP [E1]. Aceptados 75 puntos según acta ITO firmada N.º 7 (D05) [E1]. "
                 "El cálculo no constituye ni autoriza un pago [E1].")
        refs = harness.verificar(texto, fuentes, hechos)
        self.assertEqual([h["ruta"] for h in hechos["1"]], ["/expuesto_clp", "/respaldado_clp", "/cantidad_aceptada"])
        paso = dict(solicitud=dict(herramienta=HERRAMIENTA, referencia="E1", argumentos=dict(partida="INST")),
                    datos={"EP":datos})
        for indicador, esperado in (("respaldado_clp", "confirmada"), ("pagado_clp", "sin_hecho")):
            meta = dict(META, id="O1", indicador=indicador)
            self.assertEqual(suficiencia.evaluar([meta], [paso], refs, hechos, texto)[0]["estado"], esperado)
        for estado in ("incompleto", "pendiente", "contradiccion"):
            paso["datos"] = {"EP": dict(datos, estado=estado)}
            self.assertNotEqual(suficiencia.evaluar([meta], [paso])[0]["estado"], "recuperada")

    def test_el_cobro_total_es_un_escenario_del_motor(self):
        self.assertFalse(alcance_obra.revisar(META, "¿Apruebo el cobro?"))
        meta = dict(META, indicador="expuesto_clp", objetivo="Cuánto quedaría adelantado si se paga todo")
        self.assertFalse(alcance_obra.revisar(meta, "¿Cuánto quedaría adelantado?"))
        self.assertTrue(alcance_obra.revisar(dict(meta, condicion="si cambia el precio"), "si cambia el precio"))
        self.assertTrue(alcance_obra.hipotesis(dict(meta, objetivo="Adelanto si cambia el precio")))
        self.assertFalse(alcance_obra.hipotesis(dict(meta, objetivo="Adelanto si se desembolsa todo")))
        self.assertFalse(alcance_obra.hipotesis(dict(META, objetivo="Decidir si corresponde aprobar el cobro")))
        self.assertTrue(alcance_obra.hipotesis(dict(meta, objetivo="Exposición al pagar la mitad")))

    def test_fecha_de_protocolo_y_fecha_de_aceptacion(self):
        pago = calcular([*BASE, PROTOCOLO])
        self.assertEqual(pago["corte"], PROTOCOLO["corte"])
        evidencia = {"1": dict(codigo="EP", datos=pago)}
        texto = ("El protocolo E01 del 2030-06-17 no autoriza el pago [E1]. "
                 "Aceptado según D05 del 2030-06-16 por 360000000 CLP [E1]. "
                 "Pagado anteriormente, descontado del acumulado aceptado, 336000000 CLP [E1].")
        self.assertEqual(harness.verificar(texto, evidencia), ["1"])
        with self.assertRaises(ValueError):
            harness.verificar(texto.replace("E01 del 2030-06-17", "E01 del 2030-06-16"), evidencia)

    def test_no_inferir_transferencias_desde_el_saldo(self):
        estado = {"1": dict(codigo="EP", datos=calcular(BASE + [ACTA]))}
        respuesta = "No hubo un nuevo abono [E1]."
        with self.assertRaises(ValueError):
            harness.verificar(respuesta, estado)
        estado["1"]["datos"] = calcular(BASE + [ACTA, CONFIRMACION])
        self.assertEqual(harness.verificar(respuesta, estado), ["1"])
        for falsa in ("Hubo un nuevo abono", "Se transfirió el cobro", "Se ha pagado todo"):
            with self.assertRaises(ValueError):
                harness.verificar(falsa + " [E1].", estado)

    def test_importes_iguales_tras_nueva_acta_exigen_conceptos_distintos(self):
        evidencia = {"1": dict(codigo="EP", datos=calcular(BASE + [ACTA]))}
        texto = ("Según acta ITO firmada N.º 8, quedarían adelantados 48000000 CLP "
                 "si se paga la totalidad solicitada [E1]. "
                 "Respaldado tras descontar los abonos previos de la aceptación acumulada, 48000000 CLP [E1].")
        hechos = {}
        harness.verificar(texto, evidencia, hechos)
        self.assertEqual([h["indicador"] for h in hechos["1"]], ["expuesto_clp", "respaldado_clp"])
        paso = dict(solicitud=dict(herramienta=HERRAMIENTA, referencia="E1", argumentos=dict(partida="INST")),
                    datos={"EP":evidencia["1"]["datos"]})
        for numero, folio, valido in ((8, "8", True), (8, "E02", True), (8, "D05", False), (7, "E02", False)):
            meta = dict(META, id="O1", objetivo=f"Monto con respaldo tras el acta {numero}", folio=folio)
            item = suficiencia.evaluar([meta], [paso], ["1"], hechos, texto)[0]
            self.assertEqual(item["estado"] == "confirmada", valido)


@unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
class Chat(unittest.TestCase):
    @patch("gateway.opciones", return_value=[dict(id="deepseek")])
    def test_actas_de_grail_hasta_el_dialogo_y_anulacion(self, _):
        caso = test_actas_grail.Citas()
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        for f in [*BASE, MANDATO]:
            r = caso.acta(f"{f['folio']} | {f['corte']} | {f['asunto']}\nPartida vinculada: INST\n{f['texto']}")
            if f == ITO:
                firmada = r["id"]

        def consultar(codigo="INST"):
            catalogo, _ = agente_obra_nativo.capacidades(caso.sid, 1, 1)
            return catalogo[HERRAMIENTA].ejecutar(partida=codigo)

        self.assertEqual(consultar()["estado"], "pendiente")
        caso.proyectar()
        self.assertNotIn("respaldado_clp", consultar("BOM"))
        turnos = [plan(META), conforme(), llamadas(peticion("p", HERRAMIENTA, partida="INST")),
                  fin("Respaldado 24000000 CLP [E1]. Expuesto 72000000 CLP [E1]. Decide jefatura financiera [E1].")]
        with patch("gateway.turno", side_effect=turnos) as modelo:
            chat = caso.escribir("chat", pregunta="¿Cuánto elevo a revisión?", proveedor="deepseek",
                                  consentimiento=True, compartir_texto=False)["chat"][-1]
        self.assertNotIn("Se contrataron", str(modelo.call_args_list))
        self.assertNotIn("Se adjuntó protocolo", str(chat))
        self.assertFalse(chat["parcial"])
        self.assertEqual(chat["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual({f["folio"] for f in chat["citas_actas"]}, {"D01","D02","D03","D05","D07","D10"})
        self.assertEqual(json.loads(chat["pasos"][0]["dato"])["EP"]["pagado_clp"], 336_000_000)
        caso.escribir("anulacion", acta=firmada, motivo="Medición retirada")
        self.assertNotIn("respaldado_clp", consultar())
        caso.proyectar()
        self.assertEqual(consultar()["faltantes"], ["aceptacion_ito_firmada"])
