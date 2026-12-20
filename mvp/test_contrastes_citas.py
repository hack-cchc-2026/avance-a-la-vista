"""#162. Cambiar los antecedentes debe cambiar los hechos que el chat puede verificar."""

import unittest
from unittest.mock import patch

import despachos
import estado_pago
import harness
import test_actas_grail
import test_despachos as ds
import test_estado_pago as ep
from test_harness import conforme, fin, llamadas, peticion
from test_relaciones_obra import folios, verificar
from test_respaldo_obra import acta
from test_suficiencia import plan


class Montaje(unittest.TestCase):
    def setUp(self):
        self.fila = acta("D04", version=4, contenido=test_actas_grail.D04.splitlines()[4])
        self.fila["ubicacion"].update(asunto="Terreno · medición", cantidad=100, unidad="punto")
        self.texto = ("Terreno explica la diferencia de 5 puntos, del 86 al 90 permanecen en taller "
                      "sin montaje confirmado. Folio D04, revisión 4 vigente al 2030-06-16 [E1].")

    def verificar(self, texto, **cambios):
        datos = dict(estado="verificada", evidencias=[dict(self.fila, **cambios)])
        return [h for h in verificar("GRAIL", datos, texto) if h["indicador"] == "en_taller"]

    def test_intervalo_inclusivo_y_folio(self):
        h, = self.verificar(self.texto)
        self.assertEqual((h["valor"], h["folio"], h["relacion"]), ("5", "D04", "en_taller"))
        nuevo = self.fila["contenido"].replace("90", "92")
        with self.assertRaises(ValueError):
            self.verificar(self.texto, contenido=nuevo)
        h, = self.verificar(self.texto.replace("5 puntos", "7 puntos").replace("90", "92"), contenido=nuevo)
        self.assertEqual(h["valor"], "7")

    def test_una_ubicacion_distinta_no_se_respalda_como_texto_libre(self):
        for tramo in ("5 puntos del 86 al 90", "del 86 al 90", "5 puntos"):
            for lugar in ("en obra", "en bodega", "en taller y en obra"):
                frase = f"Terreno explica que {tramo} permanecen {lugar}, sin montaje confirmado, folio D04 [E1]."
                with self.subTest(tramo=tramo, lugar=lugar), self.assertRaises(ValueError):
                    self.verificar(frase)
        self.assertFalse(self.verificar("Terreno confirma 85 puntos instalados en obra, folio D04 [E1]."))

    def test_no_completar_el_tramo_por_diferencia_ni_usar_un_folio_ajeno(self):
        for a, b in (("86", "85"), ("90", "89"), ("5 puntos", "4 puntos"), ("Terreno", "Contratista"),
                     ("D04", "D03"), ("permanecen", "no permanecen"), ("sin montaje", "con montaje"),
                     ("revisión 4", "revisión 3"), ("06-16", "06-15")):
            with self.subTest(cambio=b), self.assertRaises(ValueError):
                self.verificar(self.texto.replace(a, b))
        for cambio in (dict(truncado=True), dict(vigencia="sustituida"), dict(estado="anulada"),
                       dict(ubicacion=dict(self.fila["ubicacion"], restringida=True)),
                       dict(ubicacion=dict(self.fila["ubicacion"], asunto="Contratista")),
                       dict(contenido="Se contabilizan 85 puntos instalados. Quedan 5 por revisar."),
                       dict(contenido=self.fila["contenido"].replace("85", "82"))):
            with self.subTest(cambio=cambio), self.assertRaises(ValueError):
                self.verificar(self.texto, **cambio)


class Pagos(unittest.TestCase):
    def setUp(self):
        self.filas = [*ep.BASE, ep.ACTA, ep.CONFIRMACION]
        self.d = ep.calcular(self.filas)
        self.giro = "Tesorería indica que no se ha transferido el nuevo importe según E03 [E1]."

    def test_pago_y_aceptacion_exigen_operandos_distintos(self):
        for texto, origenes in (
            ("Acumulado pagado 336000000 CLP", {"E03"}),
            ("Valor aceptado 384000000 CLP", {"E02", "D01"}),
            ("Saldo aceptado pendiente de pago 48000000 CLP", {"D01", "E02", "D07", "E03"}),
            ("Saldo pendiente de lo aceptado 48000000 CLP", {"D01", "E02", "D07", "E03"}),
            ("No se ha pagado todo lo aceptado", {"D01", "E02", "E03"}),
        ):
            hechos = verificar("EP", self.d, texto + " [E1].")
            self.assertEqual(folios(estado_pago, self.d, hechos), origenes)
        for frase in ("Pagado 384000000 CLP", "Pagados 80 puntos", "Pagado 336000000 CLP según E02",
                      "Se pagó todo", "Se ha transferido el nuevo importe", "Lo aceptado ya está pagado",
                      "No se ha transferido el monto según E02", "Se transfirió el saldo de 48000000 CLP"):
            with self.subTest(frase=frase), self.assertRaises(ValueError):
                verificar("EP", self.d, frase + " [E1].")

    def test_saldo_no_prueba_el_estado_del_giro(self):
        h, = verificar("EP", self.d, self.giro)
        self.assertEqual((h["indicador"], h["folio"]), ("sin_transferencia", "E03"))
        for cambio in (dict(restringida=True), dict(truncado=True), dict(vigencia="sustituida"),
                       dict(texto="Acumulado pagado 336.000.000 CLP."),
                       dict(texto=ep.CONFIRMACION["texto"].replace("336", "384"))):
            datos = ep.calcular([*self.filas[:-1], dict(ep.CONFIRMACION, **cambio)])
            self.assertFalse(datos["sin_transferencia"])
            with self.assertRaises(ValueError):
                verificar("EP", datos, self.giro)
        siguiente = ep.fila("E04", "Tesorería · cierre", "Acumulado pagado 384.000.000 CLP.", 20)
        datos = ep.calcular([*self.filas, siguiente])
        self.assertEqual(datos["saldo_clp"], 0)
        with self.assertRaises(ValueError):
            verificar("EP", datos, self.giro)
        with self.assertRaises(ValueError):
            verificar("EP", datos, "Lo aceptado se ha pagado parcialmente [E1].")


class Ofertas(unittest.TestCase):
    def setUp(self):
        self.filas = list(ds.fuentes())
        self.d = ds.calcular(self.filas[:10])

    def test_comparar_el_costo_total_y_recalcular_al_cambiar_los_precios(self):
        texto = "La sustitución tiene el menor costo incremental [E1]."
        hechos = verificar("DS", self.d, texto)
        self.assertEqual(folios(despachos, self.d, hechos), {"D01", "D02", "D03", "D05", "D07", "D08", "D09"})
        self.assertEqual(hechos[0]["valor"], "sustitucion")
        tarifa = self.filas[2]
        tarifa["texto"] = tarifa["texto"].replace("2.000.000", "500.000")
        otro = ds.calcular(self.filas[:10])
        with self.assertRaises(ValueError):
            verificar("DS", otro, texto)
        verificar("DS", otro, "Esperar tiene el menor costo [E1].")

    def test_no_declarar_un_ganador_si_falta_respaldo_hay_empate_o_cambia_la_oferta(self):
        texto = "La sustitución tiene el menor costo incremental [E1]."
        for filas in (self.filas[:11], self.filas[:12], self.filas[:8],
                      [dict(f, restringida=True) if f["folio"] == "D07" else f for f in self.filas[:10]],
                      [dict(f, texto=f["texto"].replace("15.000.000", "16.000.000")) for f in self.filas[:10]]):
            with self.subTest(n=len(filas)), self.assertRaises(ValueError):
                verificar("DS", ds.calcular(filas), texto)

    def test_atraso_del_expreso_no_es_holgura_ni_atraso_del_despacho_unico(self):
        texto = "El expreso proyecta 4 días de atraso sujeto a disponibilidad de fábrica según D07 [E1]."
        h, = verificar("DS", self.d, texto)
        self.assertEqual((h["indicador"], h["folio"]), ("atraso_expreso_dias", "D07"))
        for a, b in (("4 días", "12 días"), ("4 días", "2 días"), ("atraso", "holgura"),
                     ("D07", "D02"), ("expreso", "parcial"), ("proyecta", "garantiza")):
            with self.subTest(cambio=b), self.assertRaises(ValueError):
                verificar("DS", self.d, texto.replace(a, b))

    def test_conservar_el_catalogo_y_solo_incluir_las_guias_pertinentes(self):
        catalogo = {nombre: harness.Herramienta(nombre, {}, (), lambda: {}, codigo) for nombre, codigo in [
            ("buscar_grail", "GRAIL"), ("cierre", "C01"), ("simular_programa", "S05"), ("conciliar_estado_pago", "EP"),
            ("conciliar_inventario", "INV"), ("conciliar_cambios", "CC")]}
        catalogo["comparar_despachos"] = harness.Herramienta("Costos", {}, (), lambda: self.d, "DS")
        meta = dict(objetivo="Costo del despacho expreso", herramientas=["comparar_despachos"],
                    partida="TAB", indicador="expreso_clp", unidad="CLP")
        respuestas = [plan(meta), conforme(), llamadas(peticion("ds", "comparar_despachos")),
                      fin("Expreso 16000000 CLP [E1].")]
        with patch("gateway.turno", side_effect=respuestas) as modelo:
            eventos = list(harness.investigar("¿Cuánto cuesta el expreso?", [], catalogo, lambda: None))
        self.assertFalse(eventos[-1].get("parcial"))
        _, mensajes, herramientas = modelo.call_args_list[2].args
        self.assertEqual({h["function"]["name"] for h in herramientas}, set(catalogo))
        guia = mensajes[0]["content"]
        self.assertIn("atraso_expreso_dias", guia)
        for campo in ("regularizar_clp", "control_baja", "sin_transferencia"):
            self.assertNotIn(campo, guia)
