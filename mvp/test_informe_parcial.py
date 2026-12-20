import unittest

import suficiencia


def objetivo(i, estado, ref, tema):
    return dict(id=f"O{i}", estado=estado, referencias=[ref], detalle=estado, objetivo=tema)


class InformeParcial(unittest.TestCase):
    def test_confirmacion_compartida_no_aprueba_la_promesa(self):
        balance = [objetivo(1, "sin_hecho", "E1", "Fecha de entrega"),
                   objetivo(2, "confirmada", "E1", "Restricciones pendientes")]
        paso = dict(solicitud=dict(herramienta="cierre", referencia="E1"),
                    datos={"C01": dict(condiciones_pendientes=["Dotación y frentes", "Reposición de placa"])})
        salida = suficiencia.informe(balance, {}, "Entrega aprobada [E1]. Hay restricciones [E1].", pasos=[paso])
        self.assertNotIn("aprobada", salida)
        self.assertIn("Falta confirmar Dotación y frentes, Reposición de placa [E1]", salida)

    def test_dos_medidas_en_la_misma_cita(self):
        balance = [objetivo(1, "confirmada", "E3", "Entrega"), objetivo(2, "confirmada", "E3", "Atraso")]
        hechos = {"3": [dict(indicador="entrega", valor="2030-09-20"), dict(indicador="atraso", valor=20)]}
        salida = suficiencia.informe(balance, hechos, "Entrega 2030-09-20 [E3].")
        self.assertEqual(salida.count("2030-09-20"), 1)
        self.assertEqual(salida.count("20 días [E3]"), 1)

    def test_objetivo_sin_frase_no_se_oculta(self):
        balance = [objetivo(1, "sin_hecho", "E1", "Costo"), objetivo(2, "confirmada", "E1", "Plazo")]
        salida = suficiencia.informe(balance, {}, "Costo aprobado [E1].", incluir_estados=False)
        self.assertIn("Hay respaldo para «Plazo»", salida)
        self.assertNotIn("aprobado", salida)
