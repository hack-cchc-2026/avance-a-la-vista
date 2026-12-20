"""AG21. El oráculo es el inventario de la demo. Solo se simula el proveedor."""

import unittest
from unittest.mock import patch

import chat_nativo
import gemelos
import harness
import test_mvp
from test_chat import flujo
from test_harness import fin, llamadas, peticion


class Bodega(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.panel = self.app.req("estado")
        self.datos = self.ficha()

    def ficha(self, partida="P165"):
        return chat_nativo.ficha_gemelo("B03", self.panel, {"version": -1}, partida)

    def verificar(self, texto, *fuentes):
        evidencias = {str(i): {"codigo": "B03", "datos": f} for i, f in enumerate(fuentes or [self.datos], 1)}
        hechos = {}
        harness.verificar(texto, evidencias, hechos)
        return hechos

    def rechazar(self, *frases):
        for frase in frases:
            with self.subTest(frase=frase), self.assertRaises(ValueError):
                self.verificar(frase + " [E1].")

    def test_opuestas_misma_cita(self):
        (hecho,) = self.verificar("Falta placa para completar P165 al corte [E1].")["1"]
        self.assertEqual(hecho["recurso"], "R165-02")
        self.assertEqual(hecho["partida"], "P165")
        self.assertEqual(hecho["corte"], "2026-04-15")
        self.assertEqual(hecho["unidad"], "m2")
        self.assertEqual(hecho["indicador"], "faltante")
        self.assertEqual(hecho["valor"], "4.686")
        self.assertEqual(hecho["relacion"], "mayor que cero")
        self.assertRegex(hecho["ruta"], r"^/recursos/\d+/faltante$")
        self.rechazar(
            "Hay suficiente placa para completar P165 al corte",
            "No falta placa",
            "La placa es suficiente",
            "Placa sin déficit",
            "El faltante de placa es cero",
            "La placa alcanza para completar la partida",
            "La placa cubre la demanda",
            "P165 tiene placa suficiente aunque falte madera",
            "Falta placa [E1]. La placa es suficiente",
            "No hay placa",
            "Sin stock de placa",
        )
        with self.assertRaises(ValueError):
            self.verificar("Falta placa [E1]. Hay suficiente placa.")

    def test_parafrasis_y_saldo_cero(self):
        for frase in [
            "No hay suficiente placa",
            "No hay placa suficiente",
            "No hay stock suficiente de placa",
            "Las placas no alcanzan",
            "La placa es insuficiente",
            "Hay un déficit de placa",
            "La placa no cubre la demanda",
            "No es suficiente la placa disponible",
            "El stock de placa no basta",
        ]:
            with self.subTest(frase=frase):
                self.assertEqual(self.verificar(frase + " [E1]")["1"][0]["valor"], "4.686")
        for frase in [
            "Madera suficiente",
            "No falta madera",
            "La madera alcanza",
            "Madera sin faltante",
            "No hay déficit de madera",
        ]:
            with self.subTest(frase=frase):
                (hecho,) = self.verificar(frase + " [E1].")["1"]
                self.assertEqual((hecho["relacion"], hecho["valor"]), ("igual a cero", "0"))
        self.rechazar("Madera insuficiente", "Falta pintura", "No hay suficiente madera")

    def test_campos_y_unidades(self):
        hechos = self.verificar(
            "Placa de P165 al corte 2026-04-15, disponibles 89,044 m² y faltan 4,686 m² [E1]."
        )
        self.assertEqual({h["indicador"] for h in hechos["1"]}, {"corte", "disponible", "faltante"})
        self.rechazar(
            "Faltan 89,044 m² de placa",
            "Faltan 4686 m² de placa",
            "Hay 4,686 m² de placa en cuarentena",
            "Placa disponible 4,686 m²",
            "Faltan 4,686 m de placa",
            "Faltan 4,686 m² de madera",
            "Hay 89,044 m² disponibles de madera",
            "Hay suficiente acero",
        )

    def test_multiples(self):
        hechos = self.verificar("Madera y pintura sin faltantes, pero falta placa [E1].")
        self.assertEqual({h["material"] for h in hechos["1"]}, {"madera", "pintura", "placa"})
        self.rechazar(
            "Hay suficientes materiales", "Hay suficiente placa y madera", "Falta madera y alcanza la placa"
        )
        self.verificar("Faltan materiales [E1].")
        otra = self.ficha("P013")
        self.verificar("Falta placa en P165 [E1]. En P013 no falta placa [E2].", self.datos, otra)
        for texto in [
            "Falta placa en P013 [E1].",
            "Falta placa [E1][E2].",
            "Hay placa suficiente en P165 [E1][E2].",
            "Falta placa en P013 [E1][E2].",
        ]:
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                self.verificar(texto, self.datos, otra)

    def test_cuarentena_y_falta_de_vale(self):
        leer = gemelos.motor.db.leer

        def inventario(tabla):
            return [
                dict(f, cuarentena="20") if f["recurso_id"] == "R165-02" and tabla == "inventario" else f
                for f in leer(tabla)
            ]

        with patch.object(gemelos.motor.db, "leer", side_effect=inventario):
            self.datos = self.ficha()
        self.verificar("Hay 20 m² de placa en cuarentena [E1]. Falta placa [E1].")
        self.rechazar("Hay suficiente placa", "Placa disponible 20 m²")

        def incompleto(tabla):
            return [f for f in leer(tabla) if tabla != "conciliaciones" or f["recurso_id"] != "R165-02"]

        with patch.object(gemelos.motor.db, "leer", side_effect=incompleto):
            self.datos = self.ficha()
        fila = next(r for r in self.datos["recursos"] if r["nombre"] == "Placa")
        self.assertFalse(fila["conciliado"])
        self.assertNotIn("faltante", fila)
        self.rechazar("Hay suficiente placa", "Falta placa", "Hay suficientes materiales")
        self.verificar("Hay suficiente madera [E1].")
        self.datos = dict(self.datos, recursos=[])
        self.rechazar("Falta placa", "Hay suficientes materiales")

    def test_cantidad_invalida_no_se_interpreta_como_cero(self):
        leer = gemelos.motor.db.leer
        for valor in ("", "NaN", "-1", None):
            with self.subTest(valor=valor):

                def incompleto(tabla):
                    return [
                        dict(f, disponible=valor)
                        if f["recurso_id"] == "R165-02" and tabla == "inventario"
                        else f
                        for f in leer(tabla)
                    ]

                with patch.object(gemelos.motor.db, "leer", side_effect=incompleto):
                    self.datos = self.ficha()
                self.rechazar("Falta placa", "Hay suficiente placa", "No hay placa")

    def test_corte_original(self):
        fila = next(f for f in self.panel["calculo"]["partidas"] if f["id"] == "P165")
        fila["avance"] += 1
        self.datos = self.ficha()
        self.rechazar("Hoy falta placa", "Hay un déficit de placa")
        self.verificar("Falta placa al corte original [E1].")

    def investigar(self, *respuestas, **extra):
        meta = dict(
            objetivo="Disponibilidad de placa en P165",
            partida="P165",
            herramientas=["consultar_bodega"],
            **extra,
        )
        turnos = iter(
            [
                llamadas(peticion("plan", "delimitar_escenarios", personas=[], metas=[meta])),
                llamadas(peticion("bodega", "consultar_bodega", partida="P165")),
                *(fin(t) for t in respuestas),
            ]
        )

        def modelo(proveedor, mensajes, herramientas, **kw):
            if any(h["function"]["name"] == "auditar_plan" for h in herramientas):
                return llamadas(peticion("audit", "auditar_plan", estado="completo", cubiertos=["O1"]))
            return next(turnos)

        with patch("gateway.turno", side_effect=modelo):
            return list(flujo(self.app, "¿Hay suficiente placa para P165 al corte?"))

    def test_corrige_sin_publicar_la_contradiccion(self):
        opuesta = "Hay suficiente placa para completar P165 al corte [E1]."
        correcta = "Falta placa para completar P165 al corte [E1]."
        eventos = self.investigar(opuesta, correcta)
        self.assertEqual(sum(e["tipo"] == "correccion" for e in eventos), 1)
        self.assertNotIn(opuesta, str(eventos))
        self.assertEqual(eventos[-1]["texto"], correcta)
        self.assertEqual(eventos[-1]["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual(eventos[-1]["pasos"][0]["hechos"][0]["recurso"], "R165-02")

    def test_cantidad_de_faltante_explicita_es_contrastable(self):
        texto = "Faltan 4,686 m² de placa [E1]."
        resultado = self.investigar(texto)[-1]
        self.assertEqual(resultado["suficiencia"][0]["estado"], "confirmada")

    def test_no_presta_hechos_de_otro_material(self):
        eventos = self.investigar(
            "No falta madera [E1].", "Falta placa [E1].", identificador="Placa", indicador="faltante"
        )
        self.assertEqual(eventos[-1]["texto"], "Falta placa [E1].")
        self.assertTrue(any(e["tipo"] == "correccion" for e in eventos))

    def test_cita_sola_y_fecha_no_acreditan_la_interpretacion(self):
        for texto in [
            "Suministro sin inconvenientes [E1].",
            "Placa sin inconvenientes, disponibles 89,044 m² [E1].",
            "La operación es viable al corte 2026-04-15 [E1].",
        ]:
            with self.subTest(texto=texto):
                resultado = self.investigar(texto)[-1]
                self.assertEqual(resultado["texto"], texto)
                self.assertEqual(resultado["suficiencia"][0]["estado"], "solo_cita")
