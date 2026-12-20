"""Regresiones de citas de pagos e inventario. Solo se usan documentos sintéticos."""
import unittest
from unittest.mock import patch

import harness
import cambios_contrato
import test_cambios_contrato as cambios
import test_despachos as despachos
import test_estado_pago as pago
import test_inventario as acero
import test_retrabajo as retrabajo
from test_harness import conforme, fin, llamadas, peticion
from test_respaldo_obra import acta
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
                 "- El protocolo E01 del 2026-06-17 no acredita recepción adicional [E1].\n"
                 "- El acta ITO firmada D05 mantiene 75 puntos aceptados [E1].\n"
                 "- Se descuenta lo previamente pagado: 336000000 CLP [E1].\n"
                 "Vigencia: corte 2026-06-17, revisión 1 [E1].")
        hechos = {}
        self.assertEqual(harness.verificar(texto, self.fuentes, hechos), ["1"])
        self.assertEqual([h["indicador"] for h in hechos["1"]],
                         ["respaldado_clp", "cantidad_aceptada", "pagado_clp"])
        with self.assertRaises(ValueError):
            harness.verificar(texto.replace("D05", "E01"), self.fuentes)
        with self.assertRaises(ValueError):
            harness.verificar(texto.replace("D05", "D05 del 2026-06-17"), self.fuentes)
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

    def test_revision_no_cambia_el_concepto_ni_la_alternativa(self):
        for codigo, datos, correcta, falsa in (
            ("DS", despachos.calcular(list(despachos.fuentes())), "Espera 24000000 CLP", "Expreso 24000000 CLP"),
            ("CC", cambios.calcular(cambios.expediente()), "Sin cobertura 97000000 CLP", "Costo total 97000000 CLP"),
            ("RT", retrabajo.calcular(), "Pendientes 1000 m²", "Aceptados 1000 m²"),
        ):
            evidencia = {"1": dict(codigo=codigo, datos=dict(datos, fuente=dict(obra=7, revision=4)))}
            with self.subTest(codigo=codigo):
                harness.verificar(correcta + ", revisión 4 [E1].", evidencia)
                for linea in (correcta + ", revisión 7", falsa + ", revisión 4"):
                    with self.assertRaises(ValueError):
                        harness.verificar(linea + " [E1].", evidencia)

    def test_grail_exige_misma_fila_para_folio_version_fecha_y_partida(self):
        otra = acta("D08", version=2, partida="CAM", contenido="Cotización de planos.")
        original = acta("E01", version=4, contenido="Se contabilizan 85 puntos instalados.")
        original["ubicacion"].update(asunto="Terreno", cantidad=100, unidad="punto")
        otra["ubicacion"]["corte"] = otra["fecha_hecho"] = "2026-06-15"
        pagina = dict(estado="verificada", evidencias=[otra, original])
        evidencia = {"1": dict(codigo="GRAIL", datos=pagina)}
        texto = "INST, revisión 4, corte 2026-06-16. 85 puntos instalados según E01 [E1]."
        hechos = {}
        harness.verificar(texto, evidencia, hechos)
        self.assertEqual({h["folio"] for h in hechos["1"]}, {"E01"})
        self.assertIn("/evidencias/1/contenido", {h["ruta"] for h in hechos["1"]})
        enlaces = {}
        harness.verificar("Se consultó el acta E01 [E1].", evidencia, enlaces)
        self.assertEqual([(h["indicador"], h["folio"]) for h in enlaces["1"]], [("localizador_acta", "E01")])
        for antes, despues in (("E01", "D08"), ("E01", "D07"), ("4,", "2,"), ("06-16", "06-15"),
                               ("INST", "CAM"), ("[E1]", "[E01]")):
            with self.subTest(despues=despues), self.assertRaises(ValueError):
                harness.verificar(texto.replace(antes, despues), evidencia)
        for cambios_fila in (dict(estado="sustituida"), dict(vigencia="historica"), dict(truncado=True),
                             dict(ubicacion=dict(original["ubicacion"], restringida=True))):
            pagina["evidencias"][1] = dict(original, **cambios_fila)
            with self.assertRaises(ValueError):
                harness.verificar(texto, evidencia)

    def test_la_orden_mencionada_en_el_cuerpo_no_recibe_el_importe_del_encabezado(self):
        fila = acta("E02", version=4, partida="CAM", contenido=(
            "Orden firmada por representante habilitado. Se reconocen 40.000.000 CLP "
            "de áreas comunes CC-2, adicionales a OC-01. El saldo queda en estudio."))
        fila["ubicacion"]["asunto"] = "Mandante · OC-02"
        evidencia = {"1": dict(codigo="GRAIL", datos=dict(estado="verificada", evidencias=[fila]))}
        texto = "OC-02 reconoce 40000000 CLP según E02 [E1]."
        hechos = {}
        harness.verificar(texto, evidencia, hechos)
        self.assertEqual(hechos["1"][0]["orden"], "OC-02")
        adicional = ("Revisión 4: OC-02 (folio E02, 2026-06-16) reconoce 40000000 CLP "
                     "por áreas comunes CC-2, adicionales a OC-01 [E1].")
        harness.verificar(adicional, evidencia)
        harness.verificar("OC-02 no anula OC-01 [E1].", evidencia)
        for antes, despues in (("OC-01", "OC-03"), ("CC-2", "CC-5"), ("reconoce", "pagado"),
                               ("adicionales a", "en sustitución de"), ("40000000", "38000000")):
            with self.subTest(cambio=despues), self.assertRaises(ValueError):
                harness.verificar(adicional.replace(antes, despues), evidencia)
        with self.assertRaises(ValueError):
            harness.verificar("OC-02 anula OC-01 [E1].", evidencia)
        contenido = fila["contenido"]
        fila["contenido"] = contenido.replace(", adicionales a OC-01", "")
        with self.assertRaises(ValueError):
            harness.verificar("OC-02 no anula OC-01 [E1].", evidencia)
        fila["contenido"] = contenido
        for cambio in ("OC-01", "OC-01 y OC-02", "OC-99"):
            with self.subTest(cambio=cambio), self.assertRaises(ValueError):
                harness.verificar(texto.replace("OC-02", cambio), evidencia)
        fila["ubicacion"]["restringida"] = True
        with self.assertRaises(ValueError):
            harness.verificar(texto, evidencia)

    def test_recuento_con_unidad_y_revision_separadas(self):
        texto = ("Tras el recuento E03 quedan pendientes **3** t [E2].\n"
                 "Saldo pendiente de 2850000 CLP [E2]. Corte: 2026-06-19. Revisión 1 [E2].")
        hechos = {}
        self.assertEqual(harness.verificar(texto, self.fuentes, hechos), ["2"])
        self.assertEqual([(h["ruta"], h["folio"]) for h in hechos["2"]],
                         [("/pendiente", "E03"), ("/pendiente_clp", "E03")])
        for falsa in (texto.replace("**3** t", "**3** kg"), texto.replace("E03", "E09"),
                      texto.replace("**3**", "**11**"), texto.replace("2026-06-19", "2026-06-20")):
            with self.subTest(falsa=falsa), self.assertRaises(ValueError):
                harness.verificar(falsa, self.fuentes)

    def test_obra_ejecutada_exige_bitacora_y_saldo_del_mismo_cambio(self):
        filas = cambios.expediente()[:10]
        datos = cambios.calcular(filas)
        self.assertEqual(datos["ejecutado_sin_cobertura_clp"], {"cc-3": 47_000_000})
        fuente = {"1": dict(codigo="CC", datos=datos)}
        texto = "CAM, 2026-06-16. CC-3 ejecutado sin cobertura por 47000000 CLP según D04 [E1]."
        hechos = {}
        harness.verificar(texto, fuente, hechos)
        self.assertEqual(hechos["1"][0]["folio"], "D04")
        for antes, despues in (
            ("CC-3", "CC-4"), ("D04", "D05"), ("06-16", "06-17"), ("47000000", "62000000"),
            ("ejecutado", "no ejecutado"), ("CLP", "UF"), ("CC-3", "OC-01 y CC-3"),
            ("CC-3 ejecutado", "CC-2 ejecutado"), ("47000000 CLP", ""),
        ):
            with self.subTest(despues=despues), self.assertRaises(ValueError):
                harness.verificar(texto.replace(antes, despues), fuente)
        for anterior, reemplazo in (("CC-3", "CC-2"), ("CC-3", "CC-4")):
            importe = datos["regularizar_clp"][reemplazo.lower()]
            with self.assertRaises(ValueError):
                harness.verificar(texto.replace(anterior, reemplazo).replace("47000000", str(importe))
                                  .replace(" según D04", ""), fuente)

    def test_cambiar_la_medicion_y_la_orden_ajusta_solo_el_saldo_ejecutado(self):
        filas = cambios.expediente()[:10]
        original = filas[3]["texto"]
        for reemplazo in ("No se ejecutaron", "Se proyecta que se ejecutarán", "Propuesta. Se ejecutaron",
                          "Versión histórica. Se ejecutaron", "Se ejecutaron si se aprueba"):
            filas[3]["texto"] = original.replace("Se ejecutaron", reemplazo)
            with self.subTest(reemplazo=reemplazo):
                self.assertFalse(cambios.calcular(filas).get("ejecutado_sin_cobertura_clp"))
        filas[3].update(texto=original.replace("47.000.000", "55.000.000"), asunto="Terreno · bitácora CC-17")
        orden = cambios.expediente()[11]
        orden["texto"] = orden["texto"].replace("áreas comunes CC-2", "instalaciones CC-17")
        parcial = cambios.calcular(filas + [orden])
        self.assertEqual(parcial["ejecutado_sin_cobertura_clp"], {"cc-17": 15_000_000})
        self.assertEqual(parcial["fuentes"]["ejecucion:cc-17"]["folio"], "D04")
        hechos = {}
        harness.verificar("CC-17 ejecutado sin cobertura de 15000000 CLP [E1].",
                          {"1": dict(codigo="CC", datos=parcial)}, hechos)
        enlaces = cambios_contrato.fuentes_citadas(parcial, hechos["1"])
        self.assertEqual({f["folio"] for f in enlaces}, {"D04", "E02"})
        orden["texto"] = orden["texto"].replace("40.000.000", "55.000.000")
        self.assertFalse(cambios.calcular(filas + [orden])["ejecutado_sin_cobertura_clp"])
        filas[3].update(restringida=True)
        self.assertNotIn("ejecutado_sin_cobertura_clp", cambios.calcular(filas))

    def test_traslado_con_despacho_y_acuse_exige_recepcion_real(self):
        texto = ("Traslado conciliado de 8 t con despacho firmado y acuse de recepción [E2].\n"
                 "Corte vigente: 2026-06-19. Revisión consultada: 1 [E2].")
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
                 "Corte: 2026-06-19, revisión 1, folio E03 [E2].")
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
