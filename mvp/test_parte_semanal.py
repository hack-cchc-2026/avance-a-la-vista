"""E250-21. Controles del parte y de la cita semanal."""
import unittest

import harness
import parte_personal


class Parte(unittest.TestCase):
    def setUp(self):
        self.p = dict(codigo="ACERO", unidad="t")
        self.origen = dict(corte="2026-05-26", vigencia="historica", fuente=dict(obra=1, revision=1))
        self.fila = dict(folio="D13", asunto="Personal", corte=self.origen["corte"], restringida=False,
                         evento=22, ref="F4", texto="Q01 registra 4 personas con 164 horas totales en la semana.")

    def consultar(self, *filas):
        return parte_personal.consultar(self.p, self.origen, dict(estado="verificada", evidencias=filas))

    def test_falta_duplicado_y_otra_semana(self):
        self.assertIn("falta", self.consultar())
        for cambio in (dict(restringida=True), dict(asunto="Borrador"), dict(corte="2026-06-02"),
                       dict(texto="Q01 registra 4 personas con 164 horas totales."), dict(folio="")):
            with self.subTest(cambio=cambio):
                self.assertIn("falta", self.consultar(dict(self.fila, **cambio)))
        for otra in (self.fila, dict(self.fila, evento=28, texto=self.fila["texto"].replace("164", "200"))):
            self.assertEqual(self.consultar(self.fila, otra), {"estado": "contradiccion"})

    def test_equipo_y_horas_en_la_misma_cita(self):
        pruebas = {"1": dict(codigo="PP", datos=self.consultar(self.fila))}
        base = "2026-05-26, equipo Q01, 164 horas según D13 [E1]."
        vinculados = {}
        harness.verificar(base, pruebas, vinculados)
        self.assertEqual(vinculados["1"][0]["orden"], "Q01")
        for antes, despues in (("Q01", "Q02"), ("Q01", ""), ("164", "4"), ("horas", "personas"),
                                ("2026-05-26", "2026-06-02"), ("D13", "D17"), ("164", "328")):
            with self.subTest(cambio=despues), self.assertRaises(ValueError):
                harness.verificar(base.replace(antes, despues), pruebas)
