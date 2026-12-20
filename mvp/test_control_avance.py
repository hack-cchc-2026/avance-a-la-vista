"""Restricciones de la ficha, el control documental y la cita de una medición."""
import unittest

import alcance_obra
import avance_corte
import harness
import suficiencia


class Control(unittest.TestCase):
    def setUp(self):
        self.p = dict(codigo="RED", avance=45, cantidad=100, unidad="punto")
        self.origen = dict(corte="2030-05-26", vigencia="historica", fuente=dict(obra=1, revision=1))
        self.control = dict(folio="P-12", asunto="Producción", evento=20, ref="F3", restringida=False,
                            corte=self.origen["corte"], texto="Para RED se reconocen 45 puntos acumulados.")
        self.meta = dict(id="O1", objetivo="Avance validado", partida="RED", fecha=self.origen["corte"],
                         indicador="validado", historica=True, herramientas=["consultar_avance_corte"])

    def verificar(self, *filas):
        return avance_corte.contrastar(self.p, self.origen, dict(estado="verificada", evidencias=filas))

    def test_control_incompatible(self):
        for cambio in (dict(restringida=True), dict(asunto="Borrador"), dict(corte="2030-05-25"),
                       dict(texto="Para RED se reconocen 45 m² acumulados."),
                       dict(texto="Para OTRA se reconocen 45 puntos acumulados."),
                       dict(texto="Se instalaron 45 puntos."), dict(texto="Se aceptaron 45 puntos.")):
            with self.subTest(cambio=cambio):
                self.assertEqual(set(self.verificar(dict(self.control, **cambio))), {"falta"})
        otro = dict(self.control, texto="Para RED se reconocen 46 puntos acumulados.")
        self.assertEqual(self.verificar(self.control, otro), {"estado": "contradiccion"})

    def test_cita_por_unidad_medicion_y_fecha(self):
        pruebas = {"1": dict(codigo="AC", datos=self.verificar(self.control))}
        base = "RED al 2030-05-26, avance validado de 45 puntos según P-12 [E1]."
        harness.verificar(base, pruebas)
        for antes, despues in (("puntos", "t"), ("puntos", ""), ("validado", "aceptado"),
                                ("validado", "instalado"), ("P-12", "P-13"),
                                ("2030-05-26", "2030-06-16"), ("45", "75")):
            with self.subTest(cambio=despues), self.assertRaises(ValueError):
                harness.verificar(base.replace(antes, despues), pruebas)

    def test_sin_sustituir_partida_fecha_ni_concepto(self):
        paso = dict(datos={"AC": self.verificar(self.control)},
                    solicitud=dict(herramienta="consultar_avance_corte", referencia="E1",
                                   argumentos=dict(partida="RED", fecha=self.origen["corte"])))
        for cambio in (dict(partida="B"), dict(fecha="2030-06-16"), dict(unidad="un"),
                       dict(indicador="aceptado"), dict(indicador="instalado"), dict(historica=False)):
            with self.subTest(cambio=cambio):
                estado = suficiencia.revisar(dict(self.meta, **cambio), [paso], None, {})["estado"]
                self.assertNotEqual(estado, "recuperada")
        self.assertTrue(alcance_obra.revisar(self.meta, "¿Cuántos puntos validados al 2030-06-16?"))
