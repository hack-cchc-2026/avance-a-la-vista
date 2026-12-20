"""El monto de una oferta y la diferencia contra la cuadrilla activa son datos distintos."""
import unittest

import chat_nativo
import harness
import test_mvp


class Refuerzo(unittest.TestCase):
    def test_totales_y_diferencias_por_base(self):
        app = test_mvp.Pruebas()
        app.setUp()
        self.addCleanup(app.doCleanups)
        costos = {6: 0, 8: 920000, 12: 1920000}
        for activa, origen in costos.items():
            app.accion("dotacion", personas=activa)
            simular = chat_nativo.capacidades(None, app.req("estado"), {}, {})["simular_dotacion"]
            for n, total in costos.items():
                with self.subTest(activa=activa, alternativa=n):
                    datos = simular.ejecutar(personas=n)
                    evidencia = {"1": dict(codigo="S05", datos=datos)}
                    diferencia = total - origen
                    self.assertEqual(datos["refuerzo"], total)
                    self.assertEqual(datos["refuerzo_adicional"], diferencia)
                    harness.verificar(f"Con {n} personas el costo de refuerzo es CLP {total} [E1].", evidencia)
                    harness.verificar(f"Refuerzo total: {n} personas CLP {total} [E1].", evidencia)
                    adicional = f"Con {n} personas el refuerzo adicional es CLP {diferencia}"
                    harness.verificar(f"{adicional} frente a {activa} personas [E1].", evidencia)
                    harness.verificar(
                        f"Refuerzo total: CLP {total} y refuerzo adicional: CLP {diferencia} frente a {activa} personas [E1].",
                        evidencia,
                    )
                    for mal in (adicional, adicional + " frente a 7 personas", f"Refuerzo total: CLP {total+1}"):
                        with self.assertRaises(ValueError):
                            harness.verificar(mal + " [E1].", evidencia)
                    if diferencia != total:
                        with self.assertRaises(ValueError):
                            harness.verificar(f"Refuerzo total: CLP {diferencia} [E1].", evidencia)

        for n, error in (
            (6, "Refuerzo total: -$1.920.000"),
            (6, "Refuerzo adicional: -$1.920.000"),
            (12, "El costo de refuerzo es $0"),
        ):
            datos = simular.ejecutar(personas=n)
            with self.subTest(error=error), self.assertRaises(ValueError):
                harness.verificar(error + " [E1].", {"1": dict(codigo="S05", datos=datos)})
