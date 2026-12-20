"""Regresiones de citas de pagos e inventario. Solo se usan documentos sintéticos."""
import unittest
from unittest.mock import patch

import harness
import test_estado_pago as pago
import test_inventario as acero
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan


def fuentes(revision=1):
    ep = pago.calcular([*pago.BASE, pago.MANDATO, pago.PROTOCOLO])
    inv = acero.calcular([*acero.BASE, acero.SALIDA, acero.ACUSE, acero.RECUENTO])
    return {
        "1": dict(codigo="EP", datos=dict(ep, fuente=dict(obra=7, revision=revision))),
        "2": dict(codigo="INV", datos=dict(inv, fuente=dict(obra=7, revision=revision))),
    }


class Citas(unittest.TestCase):
    def setUp(self):
        self.fuentes = fuentes()

    def test_protocolo_con_revision_y_aceptacion_de_otro_folio(self):
        texto = ("- INST – EP-8: monto respaldado para elevar a jefatura financiera: 24000000 CLP [E1].\n"
                 "- El protocolo E01 del 2030-06-17 no acredita recepción adicional [E1].\n"
                 "- El acta ITO firmada D05 mantiene 75 puntos aceptados [E1].\n"
                 "- Se descuenta lo previamente pagado: 336000000 CLP [E1].\n"
                 "Vigencia: corte 2030-06-17, revisión 1 [E1].")
        hechos = {}
        self.assertEqual(harness.verificar(texto, self.fuentes, hechos), ["1"])
        self.assertEqual([h["indicador"] for h in hechos["1"]],
                         ["respaldado_clp", "cantidad_aceptada", "pagado_clp"])
        with self.assertRaises(ValueError):
            harness.verificar(texto.replace("D05", "E01"), self.fuentes)
        with self.assertRaises(ValueError):
            harness.verificar(texto.replace("D05", "D05 del 2030-06-17"), self.fuentes)
        with self.assertRaises(ValueError):
            harness.verificar("Aceptados 75 puntos de 100 contratados según D05 [E1].", self.fuentes)

    def test_revision_contrastada_en_cada_cita_no_acredita_medidas(self):
        fuentes_obra = fuentes(7)
        fuentes_obra["2"]["datos"]["fuente"]["revision"] = 3
        hechos = {}
        harness.verificar("Revisión 7 [E1]. Revisión 3 [E2].", fuentes_obra, hechos)
        self.assertEqual(hechos, {})
        for texto in ("Revisión 3 [E1]. Revisión 7 [E2].", "Revisión 7 [E2].",
                      "Revisión 3.5 [E2].", "Revisión 3 kg [E2].", "Revisión 7 CLP [E1].",
                      "Respaldado 336000000 CLP, revisión 7 [E1].",
                      "Pendientes 11 t, revisión 3 [E2]."):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                harness.verificar(texto, fuentes_obra)
        del fuentes_obra["2"]["datos"]["fuente"]
        with self.assertRaises(ValueError):
            harness.verificar("Revisión 3 [E2].", fuentes_obra)

    def test_recuento_con_unidad_y_revision_separadas(self):
        texto = ("Tras el recuento E03 quedan pendientes **3** t [E2].\n"
                 "Saldo pendiente de 2850000 CLP [E2]. Corte: 2030-06-19. Revisión 1 [E2].")
        hechos = {}
        self.assertEqual(harness.verificar(texto, self.fuentes, hechos), ["2"])
        self.assertEqual([(h["ruta"], h["folio"]) for h in hechos["2"]],
                         [("/pendiente", "E03"), ("/pendiente_clp", "E03")])
        for falsa in (texto.replace("**3** t", "**3** kg"), texto.replace("E03", "E09"),
                      texto.replace("**3**", "**11**"), texto.replace("2030-06-19", "2030-06-20")):
            with self.subTest(falsa=falsa), self.assertRaises(ValueError):
                harness.verificar(falsa, self.fuentes)

    def test_traslado_con_despacho_y_acuse_exige_recepcion_real(self):
        texto = ("Traslado conciliado de 8 t con despacho firmado y acuse de recepción [E2].\n"
                 "Corte vigente: 2030-06-19. Revisión consultada: 1 [E2].")
        hechos = {}
        harness.verificar(texto, self.fuentes, hechos)
        self.assertEqual([h["ruta"] for h in hechos["2"]], ["/traslado_conciliado"])
        self.fuentes["2"]["datos"] = acero.calcular([*acero.BASE, acero.SALIDA])
        for linea in (texto.splitlines()[0], texto.splitlines()[0].replace("8 t", "0 t"),
                      "Despacho firmado con acuse de recepción de 8 t [E2]."):
            with self.subTest(linea=linea), self.assertRaises(ValueError):
                harness.verificar(linea, self.fuentes)

    def test_advertencia_sobre_una_diferencia_abierta_no_autoriza_el_cierre(self):
        texto = ("No. Tras el recuento de ACERO, quedan **3 t pendientes de aclarar** [E2].\n"
                 "La diferencia no acredita una causa, una merma real ni una autorización de baja. "
                 "Corresponde revisar los movimientos y comprobantes antes de cerrar la auditoría [E2].\n"
                 "Corte: 2030-06-19, revisión 1, folio E03 [E2].")
        hechos = {}
        harness.verificar(texto, self.fuentes, hechos)
        self.assertEqual([h["indicador"] for h in hechos["2"]], ["pendiente"])
        for falsa in ("La diferencia acredita una causa, una merma real.", "Autorizo una baja.",
                      "Corresponde revisar los comprobantes y cerrar la auditoría.",
                      "No consta la causa pero autoriza la baja.", "Cierra la auditoría.",
                      "No se acredita la causa, pero hubo sustracción."):
            with self.subTest(falsa=falsa), self.assertRaises(ValueError):
                harness.verificar(falsa + " [E2].", self.fuentes)


class Correccion(unittest.TestCase):
    def consultar(self, *intentos):
        datos = fuentes()["1"]["datos"]
        catalogo = {
            "cierre": harness.Herramienta("Cierre", {}, (), lambda: {}, "C01"),
            "buscar_grail": harness.Herramienta("Memoria", {}, (), lambda: {}, "GRAIL"),
            "simular_programa": harness.Herramienta("Programa", {}, (), lambda: {}, "PR"),
            pago.HERRAMIENTA: harness.Herramienta(
                "Conciliación", {"partida": {"type": "string"}}, ("partida",), lambda partida: datos, "EP"),
        }
        respuestas = [plan(pago.META), conforme(), llamadas(peticion("p", pago.HERRAMIENTA, partida="INST")),
                      *(fin(texto) for texto in intentos)]
        with patch("gateway.turno", side_effect=respuestas) as modelo:
            eventos = list(harness.investigar("¿Cuánto está respaldado?", [], catalogo, lambda: None, rondas=2))
        self.assertEqual(modelo.call_count, len(respuestas))
        return eventos[-1], modelo

    def test_reintento_con_referencia_del_turno_sin_inducir_importes(self):
        correcta = "Respaldado 24000000 CLP [E1]."
        resultado, modelo = self.consultar("Respaldado 336000000 CLP [E1].", correcta)
        guia = modelo.call_args.args[1][-1]["content"]
        self.assertIn('"referencia": "E1"', guia)
        self.assertIn('"indicador": "respaldado_clp"', guia)
        self.assertIn('"unidad": "clp"', guia)
        self.assertNotIn("pagado_clp", guia)
        self.assertNotIn("24000000", guia)
        self.assertEqual(resultado["texto"], correcta)
        self.assertEqual(resultado["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual(len(resultado["pasos"]), 1)

    def test_agotar_reintentos_sin_inventar_un_faltante(self):
        resultado, _ = self.consultar(*["Respaldado 336000000 CLP [E1]."] * 3)
        self.assertEqual(resultado["parcial"], "cita_invalida")
        self.assertIn("verificar la cita", resultado["texto"])
        self.assertNotIn("336000000", resultado["texto"])
        self.assertNotIn("¿", resultado["texto"])
        self.assertFalse(resultado["aclaracion"])

    def test_conserva_solo_el_hecho_revalidado_sin_volver_a_pedir_el_folio(self):
        texto = "Respaldado 24000000 CLP [E1].\nAceptados 75 puntos según E01 [E1]."
        resultado, _ = self.consultar(*[texto] * 3)
        self.assertEqual(resultado["parcial"], "cita_invalida")
        self.assertIn("24000000", resultado["texto"])
        self.assertIn("[E1]", resultado["texto"])
        self.assertNotIn("75", resultado["texto"])
        self.assertNotIn("¿", resultado["texto"])
