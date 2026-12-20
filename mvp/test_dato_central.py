"""#160. Una fuente pertinente no basta para acreditar el dato solicitado."""
import importlib.util
import unittest
from unittest.mock import patch

import cierre_respuesta
import cambios_contrato
import despachos
import harness
import suficiencia
import test_actas_grail
import test_cambios_contrato as cc
import test_despachos as ds
import test_retrabajo as rt
from test_harness import conforme, fin, llamadas, peticion
from test_relaciones_obra import verificar, folios
from test_respaldo_obra import acta
from test_suficiencia import plan


DIA = "¿Qué cuesta cada día adicional?"
MUESTRA = "¿Qué lote quedó fuera del muestreo?"
ACTA = "Se recibieron tres muestras de L7. El resultado está pendiente. No se recibieron muestras de L8."
EXCLUSION = "Laboratorio no recibió muestras del lote L8 según E01"


def pendiente(pregunta, codigo, datos, frase):
    evidencia = {"1": dict(codigo=codigo, datos=dict(datos, fuente=dict(obra=3, revision=4)))}
    hechos = {}
    texto = frase + " [E1]."
    refs = harness.verificar(texto, evidencia, hechos)
    return cierre_respuesta.pendiente(pregunta, [], texto, evidencia, refs, hechos)


class SaldoConOrden(unittest.TestCase):
    def setUp(self):
        self.filas = cc.expediente()[:12]
        self.datos = cc.calcular(self.filas)

    def test_incluir_una_orden_no_convierte_el_total_en_ingreso_de_la_orden(self):
        meta = dict(id="O1", herramientas=["conciliar_cambios"], partida="CAM", unidad="CLP",
                    indicador="descubierto_clp", identificador="OC-02",
                    objetivo="Determinar el costo sin cobertura considerando el alcance vigente de OC-02.")
        paso = dict(solicitud=dict(herramienta="conciliar_cambios", argumentos={}, referencia="E1"),
                    datos={"CC": self.datos})
        def balance(hechos, pedido=meta, datos=self.datos):
            return suficiencia.evaluar([pedido], [dict(paso, datos={"CC": datos})], ["1"], {"1": hechos})[0]["estado"]

        total = verificar("CC", self.datos, "CAM con OC-02 al 2030-06-18 queda sin cobertura por 97000000 CLP [E1].")
        self.assertEqual([h["ruta"] for h in total], ["/descubierto_clp"])
        self.assertTrue({"E02", "D02", "D08"} <= folios(cambios_contrato, self.datos, total))
        self.assertEqual(balance(total), "confirmada")
        anterior = dict(meta, objetivo="Determinar el costo que quedaría sin cobertura al considerar la OC-02.")
        self.assertEqual(balance(total, anterior), "confirmada")
        for texto in ("OC-02 reconoce 40000000 CLP", "Saldo de CC-2 sin cobertura 22000000 CLP"):
            self.assertNotEqual(balance(verificar("CC", self.datos, texto+" [E1].")), "confirmada")
        for cambio in (dict(identificador="OC-77"), dict(objetivo="Saldo de OC-02"),
                       dict(objetivo="Saldo de CC-2 con OC-02")):
            self.assertNotEqual(balance(total, dict(meta, **cambio)), "confirmada")
        # Un nombre en el texto libre no sustituye a la orden vigente.
        sin_orden = dict(self.datos, ordenes={}, nota="OC-02")
        self.assertNotEqual(balance(total, datos=sin_orden), "confirmada")
        self.assertNotEqual(balance(total, datos=dict(self.datos, fuentes={})), "confirmada")

    def test_la_orden_debe_estar_conciliada_y_la_cifra_corresponder_al_total(self):
        texto = "Con OC-02 quedarían 97000000 CLP sin cobertura [E1]."
        for a, b in (("Con", "Sin"), ("Con", "Solo con"), ("Con", "Saldo de"), ("OC-02", "OC-52"),
                     ("97000000", "40000000"), ("97000000", "22000000"), ("CLP", "EUR"),
                     ("quedarían", "se reconocen"), ("quedarían", "quedarían para CC-2")):
            with self.subTest(b=b), self.assertRaises(ValueError):
                verificar("CC", self.datos, texto.replace(a, b))
        with self.assertRaises(ValueError):
            verificar("CC", cc.calcular(self.filas[:-1]), texto.replace("97000000", "137000000"))
        for fila in self.filas:
            for campo in ("asunto", "texto"):
                fila[campo] = fila[campo].replace("OC-02", "OC-52").replace("40.000.000", "41.000.000")
        h, = verificar("CC", cc.calcular(self.filas), texto.replace("OC-02", "OC-52").replace("97000000", "96000000"))
        self.assertEqual((h["ruta"], h["valor"]), ("/descubierto_clp", "96000000"))


class TarifaDiaria(unittest.TestCase):
    def setUp(self):
        self.filas = list(ds.fuentes())[:10]
        self.datos = ds.calcular(self.filas)
        self.texto = "La extensión por atraso de la entrega final cuesta 2000000 CLP por día según D03"

    def test_cambia_con_el_documento_no_con_el_precio_de_una_alternativa(self):
        for valor in (2000000, 16000000, 575000):
            fila = self.filas[2]
            tarifa = dict(fila, texto=fila["texto"].replace("2.000.000", str(valor)))
            datos = ds.calcular(self.filas[:2]+[tarifa]+self.filas[3:])
            frase = self.texto.replace("2000000", str(valor))
            h, = verificar("DS", datos, frase+" [E1].")
            self.assertEqual((h["indicador"], h["unidad"], h["valor"]), ("tarifa_diaria_clp", "clp/dia", str(valor)))
            self.assertEqual(folios(despachos, datos, [h]), {"D03"})
            self.assertFalse(pendiente(DIA, "DS", datos, frase.replace("por día", "/día")))

    def test_no_confundir_extension_con_recargo_holgura_ni_atraso(self):
        for a, b in (("2000000", "8000000"), ("por día", ""), ("por día", "por hora"),
                     ("D03", "D07"), ("extensión", "multa"), ("atraso", "holgura"),
                     ("extensión", "extensión ya pagada"), ("CLP", "USD")):
            with self.subTest(b=b), self.assertRaises(ValueError):
                verificar("DS", self.datos, self.texto.replace(a, b)+" [E1].")
        for cambio in (dict(restringida=True), dict(truncado=True), dict(vigencia="sustituida"),
                       dict(texto="Condición vigente. No se aplica una extensión de 2.000.000 CLP por día."),
                       dict(texto="Extensión por definir. Multa de 2.000.000 CLP por día.")):
            datos = ds.calcular(self.filas[:2]+[dict(self.filas[2], **cambio)]+self.filas[3:])
            self.assertNotIn("tarifa_diaria_clp", datos)
        self.assertTrue(pendiente(DIA, "DS", self.datos, "Expreso 16000000 CLP"))
        self.assertTrue(pendiente(DIA, "DS", self.datos, "La extensión no se aplica al período de holgura"))
        self.assertFalse(pendiente("¿Cuánto cuesta el expreso?", "DS", self.datos, "Expreso 16000000 CLP"))

    def test_el_historial_distingue_numerador_y_denominador(self):
        hs = verificar("DS", self.datos, "Llegaron tarde 4 de 5 entregas anteriores [E1].")
        self.assertEqual([h["indicador"] for h in hs], ["entregas_tardias", "entregas_observadas"])
        with self.assertRaises(ValueError):
            verificar("DS", self.datos, "Llegaron tarde 4 de 6 entregas anteriores [E1].")

    def test_ahorro_condicionado_conserva_el_corte(self):
        datos = ds.calcular(list(ds.fuentes())[:12])
        texto = ("TAB al 2030-06-18. El plan parcial ofrece un ahorro proyectado de 8000000 CLP "
                 "frente al reemplazo, siempre que se cumpla la segunda entrega [E1].")
        h, = verificar("DS", datos, texto)
        self.assertEqual((h["indicador"], h["corte"]), ("ahorro_parcial_clp", "2030-06-18"))
        for a, b in (("siempre que se cumpla", "aunque falle"), ("18", "16"), ("parcial", "expreso")):
            with self.subTest(b=b), self.assertRaises(ValueError):
                verificar("DS", datos, texto.replace(a, b))

    def test_el_total_de_una_oferta_no_resuelve_una_pregunta_por_dia(self):
        nombre = "comparar_despachos"
        herramienta = harness.Herramienta("Despachos", {"partida": {"type": "string"}}, ("partida",),
                                          lambda partida: self.datos, "DS")
        catalogo = {k: herramienta for k in ("cierre", "buscar_grail", nombre)}
        meta = dict(objetivo="Medir el costo de la opción expresa", herramientas=[nombre],
                    partida="TAB", indicador="expreso_clp")
        turnos = [plan(meta), conforme(), llamadas(peticion("d", nombre, partida="TAB")),
                  fin("Costo del expreso 16000000 CLP [E1].")]
        with patch("gateway.turno", side_effect=turnos):
            res = list(harness.investigar(DIA, [], catalogo, lambda: None))[-1]
        self.assertEqual(res["parcial"], "fuentes")
        self.assertIn("por día", res["texto"])
        self.assertNotIn("16000000", res["texto"])


class SaldoReparacion(unittest.TestCase):
    def test_la_estimacion_del_saldo_no_liquida_costos_previos(self):
        datos = rt.calcular()
        h, = verificar("RT", datos, "Quedan pendientes de reparación 1000 m². "
                       "El costo ya incurrido requiere conciliación separada [E1].")
        self.assertEqual(h["indicador"], "retrabajo_pendiente")
        self.assertIsNone(datos["costo_incurrido_clp"])
        with self.assertRaises(ValueError):
            verificar("RT", datos, "Costo incurrido de retrabajo 32000000 CLP [E1].")

    def test_el_costo_pendiente_de_liquidar_requiere_constancia_en_la_reinspeccion(self):
        datos = rt.calcular()
        texto = "Falta liquidar el costo ya incurrido según E03 [E1]."
        h, = verificar("RT", datos, texto)
        self.assertEqual((h["indicador"], h["folio"], h.get("unidad", "")), ("costo_por_conciliar", "E03", ""))
        self.assertTrue(pendiente("¿Cuánto costaron las reparaciones?", "RT", datos, "Falta liquidar el costo ya incurrido"))
        for origen in ("y firmadas por inspección", "en reinspección"):
            recibida, = verificar("RT", datos, f"Correcciones recibidas {origen} 200 m² (E03) [E1].")
            self.assertEqual(recibida["indicador"], "recibido_adicional")
        with self.assertRaises(ValueError):
            verificar("RT", datos, "Correcciones recibidas en reinspección 200 m² (D06) [E1].")
        for falso in (texto.replace("E03", "D04"), texto.replace("Falta liquidar", "Ya se liquidó"),
                      texto.replace("Falta liquidar", "No falta liquidar")):
            with self.subTest(falso=falso), self.assertRaises(ValueError):
                verificar("RT", datos, falso)
        for cambio in (dict(truncado=True), dict(restringida=True),
                       dict(texto=rt.DOCS[-1]["texto"].split("Falta liquidar")[0])):
            sin_nota = rt.calcular([*rt.DOCS[:-1], dict(rt.DOCS[-1], **cambio)])
            self.assertNotIn("costo_por_conciliar", sin_nota)
            with self.assertRaises(ValueError):
                verificar("RT", sin_nota, texto)


class Muestreo(unittest.TestCase):
    def setUp(self):
        self.fila = acta("E01", partida="REV", version=4, contenido=ACTA)
        self.fila["ubicacion"]["asunto"] = "Laboratorio · muestras"
        self.datos = dict(estado="verificada", evidencias=[self.fila])

    def test_el_lote_sale_del_parrafo_explicito(self):
        for lote in ("L8", "L23"):
            datos = dict(self.datos, evidencias=[dict(self.fila, contenido=ACTA.replace("L8", lote))])
            for frase in (EXCLUSION, "El lote L8 quedó fuera del muestreo, folio E01",
                          "No se recibieron muestras de L8. Folio E01"):
                texto = frase.replace("L8", lote)
                h, = verificar("GRAIL", datos, texto+" [E1].")
                self.assertEqual((h["indicador"], h["valor"], h["folio"]), ("lote_sin_muestras", lote, "E01"))
                self.assertFalse(pendiente(MUESTRA, "GRAIL", datos, texto))

    def test_no_inferir_exclusion_de_un_silencio_o_de_otro_lote(self):
        for cambio in (dict(contenido="Se recibieron tres muestras de L7."), dict(truncado=True),
                       dict(vigencia="historica"), dict(restringida=True), dict(estado="anulada"),
                       dict(contenido=ACTA.replace("L7", "L8")),
                       dict(ubicacion=dict(self.fila["ubicacion"], asunto="Bodega · registro"))):
            datos = dict(self.datos, evidencias=[dict(self.fila, **cambio)])
            with self.subTest(cambio=cambio), self.assertRaises(ValueError):
                verificar("GRAIL", datos, EXCLUSION+" [E1].")
        for frase in (EXCLUSION.replace("L8", "L7"), EXCLUSION.replace("E01", "D05"),
                      "El lote L8 no quedó fuera del muestreo según E01",
                      "L8 no es el lote sin muestras según E01",
                      "L8 quedó fuera del muestreo y se confirmó su falla según E01"):
            with self.subTest(frase=frase), self.assertRaises(ValueError):
                verificar("GRAIL", self.datos, frase+" [E1].")
        self.assertTrue(pendiente(MUESTRA, "GRAIL", self.datos, "Constan los lotes L7 y L8 en E01"))
        self.assertTrue(pendiente("¿Cuántas muestras se recibieron?", "GRAIL", self.datos, EXCLUSION))
        self.assertFalse(pendiente("¿Qué acta menciona lotes?", "GRAIL", self.datos, "El acta E01 menciona lotes"))

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_buscar_muestreo_abre_solo_la_linea_de_laboratorio(self):
        caso = test_actas_grail.Citas()
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        caso.acta("Acta de obra\nE01 | 2030-06-16 | Laboratorio · muestras\nPartida vinculada: INST\n\n"+ACTA)
        caso.acta("D05 | 2030-06-16 | Bodega\nPartida vinculada: INST\nComedor recibió lote L8.")
        caso.proyectar()
        meta = dict(objetivo="Identificar el lote sin muestras", partida="INST",
                    herramientas=["buscar_grail"], indicador="lote_sin_muestras")
        turnos = [plan(meta), conforme(), llamadas(peticion("g", "buscar_grail", entidad="INST",
                  consulta="muestreo", modo="document")), fin(EXCLUSION+" [E1].")]
        with patch("gateway.opciones", return_value=[dict(id="deepseek")]), patch("gateway.turno", side_effect=turnos):
            t = caso.escribir("chat", pregunta=MUESTRA, proveedor="deepseek",
                              consentimiento=True, compartir_texto=True)["chat"][-1]
        self.assertIsNone(t["parcial"])
        self.assertEqual(t["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual([(f["folio"], f["ref"]) for f in t["citas_actas"]], [("E01", "F4")])
