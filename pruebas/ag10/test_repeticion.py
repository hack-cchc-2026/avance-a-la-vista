"""Controles negativos del ciclo de corrección de AG19 sobre el evaluador de AG10."""

import json
import os
import unittest
from contextlib import closing, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import evaluar
import generar
import gestion
import regresion
import repetir_correcciones as repetir
import test_agentes_obra


class Repeticion(unittest.TestCase):
    def setUp(self):
        self.patrones = repetir.catalogo()
        self.docs, self.casos = repetir.preparar(self.patrones)

    def test_confundir_fuente_estado_o_cifra_falla(self):
        self.assertEqual(len(self.patrones), 18)
        self.assertEqual(len(self.casos), len(self.patrones))
        for c in self.casos:
            (h,) = c["hechos"]
            n = h["fuente"]

            def fila(fuente):
                return fuente, json.dumps(
                    self.docs[fuente]["datos"], ensure_ascii=False
                )

            filas = [fila(n)]
            medicion = evaluar.medir(c, self.docs, filas, "verificada")
            self.assertTrue(repetir.comprobar(c, medicion, filas))
            incorrecta = self.docs[n - 1]["datos"]
            for adversa in [
                [],
                [fila(n - 1)],
                [fila(n + 1)],
                [fila(n), fila(n + 1)],
                [fila(n - 1), fila(n)],
                [(n, json.dumps(incorrecta, ensure_ascii=False))],
                [(n, "sin dato")],
            ]:
                r = evaluar.medir(c, self.docs, adversa, "verificada")
                self.assertFalse(repetir.comprobar(c, r, adversa))
                # La proyección también detecta el intercambio si solo subsiste la métrica anterior.
                if len(adversa) == 1:
                    self.assertFalse(repetir.comprobar(c, medicion, adversa))
            propuesta = {k: h[k] for k in generar.CLAVES}
            mal = generar.calificar(
                c, filas, [dict(propuesta, valor=incorrecta["valor"])]
            )
            self.assertEqual((mal["citas"], mal["error_critico"]), (0, 1))

    def test_conversion_desde_propuesta_real_en_base_temporal(self):
        t = test_agentes_obra.Agentes()
        t.setUp()
        self.addCleanup(t.doCleanups)
        acta = t.acta(470061)["cursor"]
        turno = t.preguntar("¿Qué hay en mi documento confidencial?")["chat"][-1]
        v = t.escribir(
            "corregir",
            turno=turno["id"],
            afirmacion="Acta revisada",
            acta=acta,
            ref="F1",
            campo="personal",
            motivo="interpretacion",
        )
        claves = {"correccion": v["correcciones"][0]["id"]}
        self.assertEqual(repetir.locales(), set())
        t.escribir("enviar_correccion", **claves)
        self.assertEqual(repetir.locales(), set())
        t.escribir("validar_correccion", **claves)
        self.assertEqual(repetir.locales(), {("personal", "interpretacion", None)})
        docs, casos = repetir.preparar(repetir.locales())
        self.assertEqual(len(casos), 1)
        for valor in (
            "confidencial",
            "Acta revisada",
            "470061",
            "2030-01-10",
            "reservado.txt",
            "admin",
        ):
            self.assertNotIn(valor, str((docs, casos)))
        # Una validación comprometida o la retirada del revisor no generan patrones.
        with closing(gestion.conectar()) as con, con:
            con.execute("UPDATE cuentas SET activa=0")
        self.assertEqual(repetir.locales(), set())

    def test_regresion_adicional_hace_fallar_ag18(self):
        c = self.casos[0]
        r = evaluar.medir(c, self.docs, [], "sin_resultados")
        with (
            patch.object(evaluar, "ejecutar", return_value=([], [], {})),
            patch.object(regresion, "comparar", return_value=("Base OK", True)),
            patch.object(
                evaluar, "ejecutar_juego", return_value=([c], [r], {c["id"]: []})
            ),
            patch.dict(os.environ, GITHUB_STEP_SUMMARY=""),
            redirect_stdout(StringIO()) as pantalla,
        ):
            self.assertEqual(regresion.main(), 1)
            self.assertIn("REGRESIÓN", pantalla.getvalue())

    def test_local_sin_publicacion_y_sin_base_por_defecto(self):
        with patch.dict(os.environ, OBRA_DB=""), self.assertRaises(ValueError):
            repetir.locales()
        with (
            patch.object(evaluar, "ejecutar", return_value=([], [], {})),
            patch.object(regresion, "comparar", return_value=("Base OK", True)),
            patch.object(repetir, "locales", return_value=set()),
            patch.dict(
                os.environ,
                GITHUB_STEP_SUMMARY=str(Path("/directorio-inexistente") / "reporte"),
            ),
            redirect_stdout(StringIO()) as pantalla,
        ):
            self.assertEqual(regresion.main(local=True), 0)
            self.assertIn("Sin correcciones", pantalla.getvalue())
