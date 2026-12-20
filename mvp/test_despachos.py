"""Comprobar OC, ventanas de suministro y alternativas sin consultar respuestas esperadas."""

import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

import agente_obra_nativo
import despachos
import harness
import test_actas_grail
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan
from test_fidelidad import dictamen

TAB = dict(codigo="TAB", holgura=104)
ARCHIVO = Path(__file__).resolve().parents[1] / "pruebas/e250/sinteticas/casos.txt"


def casos_demo():
    """Alinear la fecha explícita de OC-T con los cortes del MVP sin modificar E250."""
    return ARCHIVO.read_text(encoding="utf8").replace(
        "30 de junio de 2030", f"30 de junio de {test_actas_grail.CORTE[:4]}"
    )


def fuentes():
    filas = (
        casos_demo()
        .split("@5|")[1]
        .split("@6|")[0]
        .splitlines()[1:14]
    )
    for i, fila in enumerate(filas, 1):
        asunto, texto = fila.lstrip("+").split("|")[:2]
        yield dict(
            asunto=asunto,
            texto=texto,
            evento=i,
            ref="F3",
            restringida=False,
            corte=f"2026-06-{16 + max(0, i - 10)}",
            folio=f"D{i:02}" if i <= 10 else f"E{i - 10:02}",
        )


def calcular(filas):
    return despachos.comparar(TAB, dict(estado="verificada", evidencias=filas))


class Despachos(unittest.TestCase):
    def test_p02_p15_a_p18_y_p33(self):
        filas = list(fuentes())
        for n in (10, 11, 12, 13):
            d = calcular(filas[:n])
            self.assertEqual(
                (d["orden"], d["holgura_suministro_dias"], d["holgura_programa_dias"]),
                ("OC-T", 2, 104),
            )
            self.assertEqual(
                (d["compromiso"], d["limite_sin_atraso"], d["salida_probable"]),
                ("2026-06-30", "2026-07-02", "2026-07-14"),
            )
            self.assertEqual(d["fuentes"]["ventana"]["folio"], "D02")
            self.assertEqual(
                [
                    d[k + "_clp"]
                    for k in ("espera", "expreso", "sustitucion", "ahorro_sustitucion")
                ],
                [24000000, 16000000, 15000000, 9000000],
            )
            self.assertIn("homologación", d["supuestos"]["sustitucion"])
            self.assertFalse(d["autorizacion"])
            if n < 12:
                self.assertNotIn("parcial_clp", d)
            else:
                self.assertEqual(
                    (d["parcial_clp"], d["ahorro_parcial_clp"]), (7000000, 8000000)
                )
                self.assertIn("segunda entrega", d["supuestos"]["parcial"])
            self.assertEqual("pendiente" in d, n == 13)
        self.assertEqual(d["fuentes"]["vigencia"]["folio"], "E03")
        self.assertIn("segunda entrega", d["pendiente"])

    def test_precio_otras_ordenes_y_restricciones(self):
        filas = list(fuentes())
        filas[2]["texto"] = filas[2]["texto"].replace("2.000.000", "500.000")
        self.assertEqual(calcular(filas)["espera_clp"], 6000000)
        self.assertEqual(calcular(filas)["ahorro_sustitucion_clp"], -9000000)
        self.assertEqual(calcular(filas)["parcial_clp"], 4000000)
        filas[2]["restringida"] = True
        self.assertNotIn("espera_clp", calcular(filas))
        filas[1]["texto"] = filas[1]["texto"].replace("OC-T", "OC-BA")
        self.assertEqual(calcular(filas)["estado"], "contradiccion")
        for estado in ("pendiente", "desactualizada", "no_disponible"):
            self.assertNotIn(
                "expreso_clp",
                despachos.comparar(TAB, dict(estado=estado, evidencias=filas)),
            )

    def test_ventana_inconsistente_y_visita_ausente(self):
        filas = list(fuentes())
        filas[4]["texto"] = filas[4]["texto"].replace("14 de julio", "18 de julio")
        self.assertEqual(calcular(filas)["estado"], "contradiccion")
        filas[4]["restringida"] = True
        self.assertNotIn("espera_clp", calcular(filas))

    def test_p02_ambigua_pide_aclaracion_sin_consultar(self):
        catalogo = {
            nombre: harness.Herramienta("Obra", {}, (), self.fail, codigo)
            for nombre, codigo in (
                ("cierre", "C01"),
                ("buscar_grail", "GRAIL"),
                ("simular_programa", "S"),
                ("comparar_despachos", "DS"),
            )
        }
        meta = dict(
            objetivo="Holgura de suministro",
            partida="TAB",
            herramientas=["comparar_despachos"],
            indicador="holgura_suministro_dias",
        )
        pregunta = (
            "¿Te refieres al programa de TAB o a la ventana de suministro de OC-T?"
        )
        with patch(
            "gateway.turno",
            side_effect=[plan(meta), dictamen("aclarar", aclaracion=pregunta)],
        ):
            r = list(
                harness.investigar("¿Qué holgura queda?", [], catalogo, lambda: None)
            )[-1]
        self.assertTrue(r["aclaracion"])
        self.assertEqual(r["texto"], pregunta)
        self.assertFalse(r["pasos"])

    def test_citas(self):
        ev = {"1": dict(codigo="DS", datos=calcular(list(fuentes())))}
        hechos = {}
        harness.verificar(
            "Espera 24000000 CLP [E1]. Expreso 16000000 CLP [E1]. "
            "Parcial 7000000 CLP si se cumple la segunda entrega [E1]. "
            "Holgura del suministro OC-T 2 días [E1].",
            ev,
            hechos,
        )
        self.assertEqual(
            [x["indicador"] for x in hechos["1"]],
            ["espera_clp", "expreso_clp", "parcial_clp", "holgura_suministro_dias"],
        )
        for frase in (
            "Expreso 24000000 CLP",
            "Holgura de suministro 104 días",
            "Holgura 2 días",
            "Parcial 7000000 CLP",
            "Segunda entrega confirmada",
        ):
            with self.assertRaises(ValueError):
                harness.verificar(frase + " [E1].", ev)

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    @patch("gateway.opciones", return_value=[dict(id="deepseek")])
    def test_obra_aislada_hasta_el_chat(self, _):
        caso = test_actas_grail.Citas()
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        for f in fuentes():
            texto = (
                f"{f['folio']} | {f['corte']} | {f['asunto']}\nPartida vinculada: INST\n{f['texto']}"
            )
            caso.escribir("acta", corte=f["corte"], archivo=test_actas_grail.file("acta.txt", texto.encode()))

        def herramienta(codigo):
            return agente_obra_nativo.capacidades(caso.sid, 1, 1)[0][
                "comparar_despachos"
            ].ejecutar(partida=codigo)

        self.assertEqual(herramienta("INST")["estado"], "pendiente")
        caso.proyectar()
        self.assertNotIn("espera_clp", herramienta("BOM"))
        self.assertEqual(herramienta("INST")["espera_clp"], 24000000)
        meta = dict(
            objetivo="Costo de esperar el despacho",
            herramientas=["comparar_despachos"],
            partida="INST",
            indicador="espera_clp",
            unidad="CLP",
        )
        with patch(
            "gateway.turno",
            side_effect=[
                plan(meta),
                conforme(),
                llamadas(peticion("p", "comparar_despachos", partida="INST")),
                fin("Espera 24000000 CLP [E1]. Queda pendiente la confirmación escrita de la segunda entrega [E1]."),
            ],
        ):
            chat = caso.escribir(
                "chat",
                pregunta="¿Cuánto cuesta esperar y qué falta confirmar de la segunda entrega?",
                proveedor="deepseek",
                consentimiento=True,
                compartir_texto=False,
            )["chat"][-1]
        self.assertFalse(chat["parcial"])
        self.assertEqual(chat["suficiencia"][0]["estado"], "confirmada")
        self.assertIn("E03", {c["folio"] for c in chat["citas_actas"]})
