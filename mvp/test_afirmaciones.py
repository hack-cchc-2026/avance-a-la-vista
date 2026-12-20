"""Pruebas de regresión de asociaciones entre afirmaciones y fuentes (AG12)."""

import unittest
from unittest.mock import patch

import harness
from test_harness import fin, llamadas, peticion


class Afirmaciones(unittest.TestCase):
    def setUp(self):
        self.est = {"partida": "EST", "dotacion": 8, "corte": "2030-04-15"}
        self.ele = {"partida": "ELE", "dotacion": 12, "corte": "2030-04-15"}

    def verificar(self, texto, *datos):
        return harness.verificar(texto, {str(i): {"datos": d} for i, d in enumerate(datos, 1)})

    def rechaza(self, texto, *datos):
        with self.subTest(texto=texto), self.assertRaises(ValueError):
            self.verificar(texto, *datos)

    def test_entidad(self):
        tabla = {"partidas": [self.est, self.ele]}
        self.rechaza("EST 12 personas y ELE 8 personas [E1].", tabla)
        self.rechaza("est 12 personas y ele 8 personas [E1].", tabla)
        self.rechaza("EST 12 y ELE 8 [E1] [E2].", self.est, self.ele)
        self.rechaza("EST 12 y ELE 8 [E1].", {"EST": 8, "ELE": 12})
        self.rechaza("P999 tiene 8 personas [E1].", self.est)
        self.assertEqual(self.verificar("EST 8 personas y ELE 12 personas [E1].", tabla), ["1"])
        self.assertEqual(self.verificar("EST 8 [E1] y ELE 12 [E2].", self.est, self.ele), ["1", "2"])

    def test_citas_locales(self):
        self.rechaza("8 personas [E2]. 12 personas [E1].", self.est, self.ele)
        self.rechaza("8 personas [E1]. Otros 12 trabajadores.", self.est, self.ele)
        self.rechaza("Utilidad 120 CLP y costo 100 CLP [E1].", {"costo": 120, "utilidad": 100})
        self.verificar("Costo 120 CLP y utilidad 100 CLP [E1].", {"costo": 120, "utilidad": 100})
        self.rechaza("12 personas [E1].", {"version": 12, "personas": 8})
        self.rechaza("8 personas [E1].", {"corte": "2030-08-01"})

    def test_estados(self):
        for datos in [
            {"compra": "pendiente"},
            {"estado": "pendiente"},
            {"compra": {"estado": "propuesta"}},
            {"compra": "no aprobada"},
            {"compra": "pendiente", "pago": "aprobado"},
        ]:
            self.rechaza("La compra está aprobada [E1].", datos)
        self.rechaza("Se aprobó la compra [E1].", {"compra": "pendiente"})
        self.rechaza("Compra pendiente de aprobación [E1].", {"compra": "aprobada"})
        self.rechaza("La compra fue ejecutada [E1].", {"compra": "aprobada"})
        self.rechaza("Compra verificada [E1].", {"estado": "verificada", "evidencias": []})
        self.rechaza("Compra aprobada [E1].", {"compras": [{"estado": "pendiente"}, {"estado": "aprobada"}]})
        self.verificar("Compra pendiente [E1].", {"compra": "pendiente"})
        self.verificar("Compra aprobada [E1].", {"compra": {"estado": "aprobada"}})
        self.verificar("La compra no está aprobada [E1].", {"compra": "pendiente"})

    def test_fecha_unidad_y_vigencia(self):
        historia = {"filas": [self.est, dict(self.est, corte="2030-04-16", dotacion=12)]}
        self.rechaza("EST al 2030-04-16 tenía 8 personas [E1].", historia)
        self.verificar("EST al 2030-04-15 tenía 8 personas [E1].", historia)
        self.rechaza("EST 8 kg [E1].", self.est)
        self.rechaza("Avance de 4 m² [E1].", {"avance": 4, "unidad": "m3"})
        self.verificar("Avance de 4 m³ [E1].", {"avance": 4, "unidad": "m3"})
        self.rechaza(
            "Hoy EST tiene 8 personas [E1].",
            {"estado": "parcial", "vigencia": "historica", "filas": [self.est]},
        )
        self.rechaza("Entrega 2030-04-15 [E1].", {"entrega": "2030-04-20", "corte": "2030-04-15"})

    def test_dos_cortes_y_entidad_posterior(self):
        filas = {"filas": [self.est, self.ele]}
        self.rechaza("8 personas para ELE y 12 para EST [E1]", filas)
        self.verificar("12 personas para ELE y 8 para EST [E1]", filas)
        fechas = {"datos": [self.est, dict(self.est, corte="2030-04-16", dotacion=12)]}
        self.rechaza("EST 12 al 2030-04-15 y 8 al 2030-04-16 [E1]", fechas)
        self.verificar("EST 8 al 2030-04-15 y 12 al 2030-04-16 [E1]", fechas)
        self.verificar("Utilidad superior en CLP 800000 [E1]", {"neto": 800000})
        self.rechaza("Utilidad de CLP 800000 [E1]", {"neto": 800000})

    def test_escenarios_y_unidades_del_motor(self):
        fuentes = {
            "1": {"codigo": "S05", "datos": {"personas": 8, "utilidad": 100}},
            "2": {"codigo": "S05", "datos": {"personas": 12, "utilidad": 120}},
        }
        harness.verificar("8 personas con utilidad 100 CLP [E1][E2].", fuentes)
        with self.assertRaises(ValueError):
            harness.verificar("8 personas con utilidad 120 CLP [E1][E2].", fuentes)
        self.verificar("Margen 2.5582 % [E1].", {"margen": 2.5582})
        self.verificar("Materiales pendientes por CLP 207649768 [E1].", {"materiales_pendientes": 207649768})
        self.rechaza("Utilidad 10 CLP [E1].", {"utilidad": 5, "utilidad_base_sin_alza": 10})

    def test_orden(self):
        compras = {
            "filas": [
                {"orden": "OC-777", "indicador": "decisión de compra", "valor": "pendiente"},
                {"orden": "OC-778", "indicador": "decisión de compra", "valor": "aprobada"},
            ]
        }
        self.rechaza("Compra OC-777 aprobada [E1]", compras)
        self.verificar("Compra OC-778 aprobada [E1]", compras)
        self.rechaza("La compra no está aprobada [E1]", {"compra": "aprobada"})

    def test_correccion_identifica_la_cita_que_debe_revisar_el_modelo(self):
        with self.assertRaisesRegex(ValueError, r"en \[E2\]"):
            self.verificar("EST 8 personas [E1]. ELE 8 personas [E2].", self.est, self.ele)
        with self.assertRaisesRegex(ValueError, r"en \[E1\]"):
            self.verificar(
                "Compra aprobada [E1].", {"compras": [{"estado": "pendiente"}, {"estado": "aprobada"}]}
            )

    def test_correccion_y_procedencia(self):
        ver = harness.Herramienta("Ver", {}, (), lambda: {"filas": [self.est, self.ele]}, "R04")
        with patch(
            "gateway.turno",
            side_effect=[
                llamadas(peticion("a", "ver")),
                fin("EST 12 personas [E1]."),
                fin("EST 8 personas [E1]."),
            ],
        ):
            eventos = list(harness.investigar("¿Dotación?", [], {"ver": ver}, lambda: None))
        self.assertEqual(sum(e["tipo"] == "correccion" for e in eventos), 1)
        hecho = eventos[-1]["pasos"][0]["hechos"][0]
        self.assertEqual(hecho["partida"], "EST")
        self.assertEqual(hecho["ruta"], "/filas/0/dotacion")
        self.assertEqual(hecho["corte"], "2030-04-15")
        self.assertEqual(hecho["unidad"], "personas")
        self.assertEqual(hecho["valor"], "8")

    def test_ultimo_intento_reduce_alcance_sin_aceptar_cifras_erroneas(self):
        ver = harness.Herramienta("Ver", {}, (), lambda: {"filas": [self.est, self.ele]}, "R04")
        respuestas = [llamadas(peticion("a", "ver"))] + [fin("EST 12 personas [E1].")] * 3
        with patch("gateway.turno", side_effect=respuestas) as modelo:
            with self.assertRaisesRegex(ValueError, "Sin respaldo individual"):
                list(harness.investigar("¿Dotación?", [], {"ver": ver}, lambda: None, rondas=2))
            self.assertIn("Último intento", modelo.call_args.args[1][-1]["content"])
