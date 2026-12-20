"""#160. Una fuente pertinente no basta para acreditar el dato solicitado."""
import importlib.util
import unittest
from unittest.mock import patch

import cierre_respuesta
import despachos
import harness
import test_actas_grail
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


class SaldoReparacion(unittest.TestCase):
    def test_la_estimacion_del_saldo_no_liquida_costos_previos(self):
        datos = rt.calcular()
        h, = verificar("RT", datos, "Quedan pendientes de reparación 1000 m². "
                       "El costo ya incurrido requiere conciliación separada [E1].")
        self.assertEqual(h["indicador"], "retrabajo_pendiente")
        self.assertIsNone(datos["costo_incurrido_clp"])
        with self.assertRaises(ValueError):
            verificar("RT", datos, "Costo incurrido de retrabajo 32000000 CLP [E1].")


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
                      "L8 quedó fuera del muestreo y se confirmó su falla según E01"):
            with self.subTest(frase=frase), self.assertRaises(ValueError):
                verificar("GRAIL", self.datos, frase+" [E1].")
        self.assertTrue(pendiente(MUESTRA, "GRAIL", self.datos, "Constan los lotes L7 y L8 en E01"))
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
