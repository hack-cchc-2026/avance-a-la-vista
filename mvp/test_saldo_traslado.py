"""Regresión #156. El modelo propone la fase y el conciliador comprueba el saldo."""
import unittest
from unittest.mock import patch

import alcance_obra
import harness
import inventario
from test_harness import conforme, fin, llamadas, peticion
from test_inventario import ACUSE, BASE, HERRAMIENTA, SALIDA, calcular
from test_suficiencia import plan


P17 = "¿Cuánto sigue pendiente antes de recibir la guía?"
ANTERIORES = [
    "¿De dónde sale la versión de que se instaló todo?",
    "¿El vale prueba que todo quedó instalado?",
    "¿Cuánto admite la cubicación con merma?",
    "¿Sumo el acero de ambos planos?",
]
META = dict(objetivo="Saldo pendiente antes de recibir la guía", partida="ACERO",
            indicador="pendiente", herramientas=[HERRAMIENTA], condicion="antes de recibir la guía")


class SaldoTraslado(unittest.TestCase):
    def consultar(self, filas, meta, pregunta, texto, historial=()):
        def ejecutar(partida):
            self.assertEqual(partida, "ACERO")
            return calcular(filas)

        def prohibida():
            self.fail("No se necesita otra fuente ni una simulación")

        catalogo = {k: harness.Herramienta(k, {}, (), prohibida, k)
                    for k in ("buscar_grail", "cierre", "simular_programa")}
        catalogo[HERRAMIENTA] = harness.Herramienta("Balance", {"partida": {"type": "string"}},
                                                   ("partida",), ejecutar, "INV")
        respuestas = [plan(meta), conforme(), llamadas(peticion("i", HERRAMIENTA, partida="ACERO")), fin(texto)]
        with patch("gateway.turno", side_effect=respuestas) as proveedor:
            r = list(harness.investigar(pregunta, historial, catalogo, lambda: None))[-1]
        self.assertEqual(proveedor.call_count, 4)
        self.assertEqual(r["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual(r["referencias"], ["E1"])
        self.assertEqual(r["texto"], texto)
        return r["pasos"][0]["datos"]["INV"]

    def test_saldo_previo_y_posterior(self):
        historial = [dict(role="user", content=p) for p in ANTERIORES]
        texto = "Saldo pendiente de 11 t [E1]."
        datos = self.consultar(BASE, META, P17, texto, historial)
        self.assertEqual(datos["pendiente_clp"], 10450000)
        self.assertFalse(datos["guias"])
        actual = dict(META, objetivo="Saldo vigente")
        del actual["condicion"]
        for nuevas, saldo in (([SALIDA], 11), ([SALIDA, ACUSE], 3)):
            datos = self.consultar([*BASE, *nuevas], actual, "¿Cuánto sigue pendiente en ACERO?",
                                   f"Saldo pendiente de {saldo} t [E1].")
            self.assertEqual(datos["pendiente_clp"], saldo * 950000)

    def test_saldo_previo_exige_fase_y_partida(self):
        for indicador in ("pendiente", "pendiente_clp"):
            meta = dict(META, indicador=indicador, condicion="antes de recibir el acuse")
            self.assertEqual(alcance_obra.revisar(meta, "¿Saldo antes de recibir el acuse?"), "")
            self.assertTrue(inventario.corresponde(meta, calcular([*BASE, SALIDA])))
            self.assertFalse(inventario.corresponde(meta, calcular([*BASE, SALIDA, ACUSE])))
        for cambio in (dict(partida=""), dict(historica=True), dict(indicador="reserva"),
                       dict(herramientas=["cierre"]), dict(programa={"dias": 3}),
                       dict(objetivo="Cuánto quedaría si se trasladan 8 t")):
            with self.subTest(cambio=cambio):
                self.assertTrue(alcance_obra.revisar(dict(META, **cambio), P17))
        self.assertTrue(alcance_obra.revisar(META, "¿Cuánto sigue pendiente?"))
        self.assertTrue(alcance_obra.revisar(META, "¿Cuánto sigue pendiente antes de recibir la guíaX?"))

    def test_no_inventa_traslado_ni_agota_mas_rondas(self):
        meta = dict(META, condicion="si se reciben 8 t")
        pregunta = "¿Cuánto quedaría si se reciben 8 t?"
        catalogo = {k: harness.Herramienta(k, {}, (), self.fail, k)
                    for k in ("buscar_grail", "cierre", "simular_programa", HERRAMIENTA)}
        with patch("gateway.turno", side_effect=[plan(meta), conforme()] * 2) as proveedor:
            r = list(harness.investigar(pregunta, [], catalogo, lambda: None))[-1]
        self.assertEqual(proveedor.call_count, 4)
        self.assertEqual(r["parcial"], "plan_invalido")
        self.assertFalse(r["pasos"])

    def test_reserva_no_acredita_recepcion(self):
        meta = dict(objetivo="Comprobar traslado con acuse", herramientas=[HERRAMIENTA],
                    partida="ACERO", indicador="traslado_conciliado")
        datos = self.consultar(BASE, meta, "¿Basta la reserva del camión para cerrar el movimiento?",
                               "Traslado conciliado de 0 t [E1].")
        self.assertEqual(datos["reserva"], 8)
        self.assertEqual(datos["pendiente"], 11)
