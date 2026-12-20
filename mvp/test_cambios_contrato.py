"""Conciliación de adicionales en la cartera. Los datos proceden solo del expediente."""

import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

import agente_obra_nativo
import cambios_contrato
import harness
import test_actas_grail
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan


def expediente():
    archivo = Path(__file__).resolve().parents[1] / "pruebas/e250/sinteticas/casos.txt"
    lineas = archivo.read_text(encoding="utf8").split("@4|")[1].splitlines()[1:14]
    filas = []
    for i, linea in enumerate(lineas, 1):
        asunto, texto = linea.lstrip("+").split("|")[:2]
        dia = 16 + max(i - 10, 0)
        filas.append(
            dict(
                asunto=asunto,
                texto=texto,
                corte=f"2030-06-{dia}",
                evento=i,
                folio=f"D{i:02}" if i <= 10 else f"E{i - 10:02}",
                ref="F3",
                restringida=False,
            )
        )
    return filas


def calcular(filas):
    return cambios_contrato.conciliar({"codigo": "CAM"}, dict(estado="verificada", evidencias=filas))


class Cambios(unittest.TestCase):
    def test_cierre_por_fase(self):
        for n, reconocido, expuesto, utilidad in [
            (10, 38, 137, 311),
            (11, 38, 137, 311),
            (12, 78, 97, 351),
            (13, 78, 97, 351),
        ]:
            filas = expediente()[:n]
            r = calcular(filas[::-1] + filas)
            self.assertEqual(r["adicionales_clp"], 175_000_000)
            self.assertEqual(r["reconocido_clp"], reconocido * 10**6)
            self.assertEqual(r["descubierto_clp"], expuesto * 10**6)
            self.assertEqual(r["utilidad_proyectada_clp"], utilidad * 10**6)
            self.assertIsNone(r["cobrado_clp"])
            self.assertEqual(r["fuentes"]["revision:cc-2"]["folio"], "D08")
            self.assertNotIn("D07", {f["folio"] for f in r["fuentes"].values()})
            self.assertEqual(r["minuta_sin_firma"], n > 10)

    def test_otro_importe_elimina_pendiente_y_cambia_utilidad(self):
        filas = expediente()
        filas[11]["texto"] = filas[11]["texto"].replace("40.000.000", "62.000.000")
        r = calcular(filas)
        self.assertEqual(r["utilidad_proyectada_clp"], 373_000_000)
        self.assertNotIn("cc-2", r["recomendacion"]["cambios"])
        self.assertIn("cc-2", calcular(expediente())["recomendacion"]["cambios"])
        self.assertEqual(r["regularizar_clp"], {"cc-3": 47_000_000, "cc-4": 28_000_000})
        self.assertEqual(calcular(filas + expediente())["estado"], "contradiccion")

    def test_no_sumar_orden_sin_firma_ni_deducir_costos_ausentes(self):
        filas = expediente()
        filas[11]["texto"] = filas[11]["texto"].replace("Orden firmada", "Orden sin firma")
        self.assertEqual(calcular(filas)["descubierto_clp"], 137_000_000)
        filas[3]["restringida"] = True
        self.assertNotIn("descubierto_clp", calcular(filas))

    def test_citas(self):
        e = {"1": dict(codigo="CC", datos=calcular(expediente()))}
        self.assertEqual(harness.verificar("Sin cobertura 97000000 CLP [E1].", e), ["1"])
        for frase in (
            "Utilidad proyectada 97000000 CLP",
            "Ingreso cobrado 78000000 CLP",
            "Sin cobertura 137000000 CLP",
        ):
            with self.assertRaises(ValueError):
                harness.verificar(frase + " [E1].", e)

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    @patch("gateway.opciones", return_value=[dict(id="deepseek")])
    def test_chat(self, _):
        caso = test_actas_grail.Citas()
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        for f in expediente()[:10]:
            caso.acta(f"{f['folio']} | {f['corte']} | {f['asunto']}\nPartida vinculada: INST\n{f['texto']}")
        herramienta = "conciliar_cambios"
        catalogo, _ = agente_obra_nativo.capacidades(caso.sid, 1, 1)
        self.assertEqual(catalogo[herramienta].ejecutar(partida="INST")["estado"], "pendiente")
        caso.proyectar()
        self.assertNotIn("descubierto_clp", catalogo[herramienta].ejecutar(partida="BOM"))
        self.assertEqual(catalogo[herramienta].ejecutar(partida="INST")["descubierto_clp"], 137000000)
        meta = dict(
            objetivo="Cuánto queda sin cobertura",
            herramientas=[herramienta],
            partida="INST",
            indicador="descubierto_clp",
            unidad="CLP",
        )
        turnos = [
            plan(meta),
            conforme(),
            llamadas(peticion("c", herramienta, partida="INST")),
            fin("Sin cobertura 137000000 CLP [E1]."),
        ]
        with patch("gateway.turno", side_effect=turnos) as modelo:
            chat = caso.escribir(
                "chat",
                pregunta="¿Cuánto queda sin cobertura?",
                proveedor="deepseek",
                consentimiento=True,
                compartir_texto=False,
            )["chat"][-1]
        self.assertFalse(chat["parcial"])
        self.assertNotIn("Solicitamos ampliar", str(modelo.call_args_list))
        self.assertIn("D08", {c["folio"] for c in chat["citas_actas"]})
