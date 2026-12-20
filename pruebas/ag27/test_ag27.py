"""AG27: pruebas locales, sin credenciales. Incluye controles negativos del oráculo."""

import io
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import ExitStack, closing, nullcontext, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mvp"))

import ciclo
import consistencia
import evaluar
import gateway
import juicio
import tareas


def intento(tarea, bien=True, proveedor=False, **extra):
    fases = dict.fromkeys(consistencia.FASES, True)
    fases.update(respuesta=bien, recuperacion=None, abstencion=None)
    return {
        "tarea": tarea,
        "ms": 5,
        "tokens": 90,
        "usd": 0.01,
        "proveedor": proveedor,
        "fases": fases,
        **extra,
    }


class Informe(unittest.TestCase):
    def resumen(self, *intentos):
        lote = consistencia.lote("real", "modelo", "normal", intentos)
        return consistencia.informe(lote)

    def test_cuatro_de_cinco_y_coste_de_los_fallos(self):
        filas = [intento("alza")] * 4 + [intento("alza", False)] + [intento("seguimiento")] * 5
        informe = self.resumen(*filas)
        a, b = informe["tareas"]
        self.assertEqual((a["tasa"], a["pass5"], a["usd_por_exito"]), (80, 0, 0.0125))
        self.assertEqual((b["pass5"], b["tokens"]), (100, 450))
        self.assertEqual((informe["total"]["pass5"], informe["categorias"][0]["tasa"]), (50, 90))
        self.assertIsNone(a["fases"]["abstencion"])
        self.assertEqual(a["fases"]["respuesta"], 80)

    def test_ausencia_de_mediciones_no_equivale_a_cero(self):
        fila = self.resumen(intento("doble", proveedor=True), intento("doble", False, usd=None, tokens=None))
        r = fila["total"]
        self.assertEqual((r["fallos_agente"], r["fallos_proveedor"], r["exitos"]), (1, 1, 0))
        self.assertEqual((r["pass5"], r["tokens"], r["usd_por_exito"]), (None, None, None))
        self.assertIsNone(self.resumen(intento("alza", usd=None))["total"]["usd_por_exito"])
        self.assertEqual(ciclo._uso([{"total_tokens": 83}], 1, (2, 5)), (83, None))
        self.assertEqual(ciclo._uso([{"prompt_tokens": 30, "completion_tokens": 8}], 1, (2, 5)), (38, 0.0001))
        self.assertEqual(ciclo._uso([{"total_tokens": 83}], 2, (2, 5)), (None, None))

    def test_rechazar_texto_libre_y_lotes_incompletos(self):
        for dato in (intento("alza", texto="privado"), intento("privado"), intento("alza", usd=float("nan"))):
            with self.assertRaises(ValueError):
                self.resumen(dato)
        with self.assertRaises(ValueError):
            self.resumen(intento("alza"), intento("alza"), intento("doble"))
        with self.assertRaises(ValueError):
            self.resumen(*[intento("doble")] * 6)

    def test_retencion_y_lectura_defensiva(self):
        with tempfile.TemporaryDirectory() as carpeta, patch.dict(os.environ, OBRA_DB=carpeta + "/obra.db"):
            self.assertEqual(consistencia.leer(), {"informes": []})
            self.assertEqual(list(Path(carpeta).iterdir()), [])
            for i in range(13):
                consistencia.guardar([consistencia.lote("real", f"m{i}", "normal", [intento("doble")])])
            archivo = consistencia._ruta()
            self.assertEqual(len(consistencia.leer()["informes"]), 12)
            self.assertEqual(consistencia.leer()["informes"][0]["modelo"], "m12")
            with closing(sqlite3.connect(archivo)) as con, con:
                con.execute("INSERT INTO lotes(datos) VALUES(?)", ('{"pregunta":"privado"}',))
            self.assertNotIn("privado", str(consistencia.leer()))
            self.assertFalse((Path(carpeta) / "obra.db").exists())

    def test_cli_y_panel_integrado_comparten_la_ubicacion_de_resultados(self):
        ubicaciones = []

        def medir(args):
            ubicaciones.append(Path(os.environ["OBRA_DB"]))
            return {"informes": []}

        with patch.dict(os.environ), patch.object(evaluar, "comparar", medir), redirect_stdout(io.StringIO()):
            os.environ.pop("OBRA_DB", None)
            self.assertEqual(evaluar.main(["--guardar"]), 0)
            self.assertNotIn("OBRA_DB", os.environ)
            otra = Path(__file__).resolve().parent / "obra.sqlite3"
            os.environ["OBRA_DB"] = str(otra)
            self.assertEqual(evaluar.main(["--guardar"]), 0)
        self.assertEqual(
            ubicaciones, [Path(__file__).resolve().parents[2] / ".local" / "ensayos.sqlite3", otra]
        )

    def test_proveedor_real_requiere_opcion_explicita_y_tope(self):
        for opciones in (
            ["--proveedor-real"],
            ["--modelo", "m"],
            ["--proveedor-real", "--max-llamadas", "0"],
            ["--proveedor", "--max-llamadas", "8"],
        ):
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                evaluar.argumentos(opciones)


class Ciclo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.db = stack.enter_context(ciclo.obra())

    def setUp(self):
        parche = patch.object(ciclo, "obra", return_value=nullcontext(self.db))
        parche.start()
        self.addCleanup(parche.stop)

    def test_cinco_repeticiones_reales_del_motor_sin_red(self):
        with patch.object(gateway, "_perfil") as perfil, patch.object(gateway, "_enviar") as red:
            r = evaluar.comparar(evaluar.argumentos(["--estrategia", "normal", "--estrategia", "compacta"]))
            red.assert_not_called()
            perfil.assert_not_called()
        self.assertEqual(len(r["informes"]), 2)
        for informe in r["informes"]:
            total = informe["total"]
            self.assertEqual((total["intentos"], total["exitos"], total["pass5"]), (30, 30, 100))
            self.assertEqual(set(total["fases"].values()), {100})
            self.assertIsNone(total["tokens"])
            self.assertIsNone(total["usd_por_exito"])
            self.assertEqual(informe["modo"], "simulado")
        self.assertNotIn("P040", str(r))

    def test_no_saltar_el_auditor_la_correccion_ni_el_seguimiento(self):
        revisar = juicio.evaluar_turno
        registrados = []

        def capturar(t, eventos, traza):
            registrados.append((t, eventos, traza))
            return revisar(t, eventos, traza)

        with patch.object(ciclo, "evaluar_turno", capturar):
            evaluar.comparar(evaluar.argumentos(["--repeticiones", "1"]))
        self.assertEqual(len(registrados), 7)
        for t, ev, traza in registrados:
            r = ev[-1]
            if t.objetivos == ("faltante", "entrega"):
                self.assertTrue(any(e.get("fase") == "replanificacion" for e in ev))
                quitada = [e for e in ev if e.get("fase") != "auditoria_plan"]
                self.assertFalse(revisar(t, quitada, traza)["planificacion"])
                r["texto"] = "Falta placa [E1]."
                self.assertFalse(revisar(t, ev, traza)["respuesta"])
            elif t.objetivos == ("faltante",):
                self.assertEqual(traza["correcciones"], 1)
                r["texto"] = "Hay suficiente placa [E1]."
                self.assertFalse(revisar(t, ev, traza)["respuesta"])
            elif t.objetivos == ("entrega",):
                self.assertGreater(max(s["pares_omitidos"] for s in traza["presupuestos"]), 0)
                next(e for e in ev if e["tipo"] == "herramienta")["datos"]["alza_materiales_pct"] = 0
                self.assertFalse(revisar(t, ev, traza)["ejecucion"])
            elif t.objetivos == ("entrega", "utilidad"):
                r["suficiencia"][-1]["estado"] = "confirmada"
                self.assertFalse(revisar(t, ev, traza)["abstencion"])
            elif t.objetivos == ("personas",):
                traza["consultas"][0]["filas_vinculadas"] = []
                self.assertFalse(revisar(t, ev, traza)["respaldo"])
                traza["consultas"][0]["seleccion"] = []
                self.assertFalse(revisar(t, ev, traza)["recuperacion"])

    def test_tope_global_no_persiste_un_resultado_incompleto(self):
        args = evaluar.argumentos(["--proveedor-real", "--max-llamadas", "1", "--guardar"])
        p = {"base": "http://localhost/v1", "modelo": "prueba"}
        mensaje = next(tareas.guion(tareas.ALZA))
        with (
            patch.object(gateway, "_perfil", return_value=(p, "")),
            patch.object(gateway, "_enviar", return_value={"choices": [{"message": mensaje}]}) as red,
            patch.object(consistencia, "guardar") as guardar,
            self.assertRaises(ciclo.SinPresupuesto),
        ):
            evaluar.comparar(args)
        self.assertEqual(red.call_count, 1)
        guardar.assert_not_called()

    def test_comparacion_no_modifica_el_perfil_y_cuenta_las_llamadas_fallidas(self):
        args = evaluar.argumentos(
            [
                "--proveedor-real",
                "--max-llamadas",
                "10",
                "--tarea",
                "alza",
                "--repeticiones",
                "1",
                "--modelo",
                "m1",
                "--modelo",
                "m2",
                "--tarifa",
                "m1",
                "2",
                "5",
            ]
        )
        p = {"base": "http://localhost/v1", "modelo": "original"}
        guion = tareas.guion(tareas.ALZA)

        def enviar(url, headers, body, timeout):
            if json.loads(body)["model"] == "m2":
                raise gateway.InterrupcionProveedor("detalle privado")
            return {
                "choices": [{"message": next(guion)}],
                "usage": {"prompt_tokens": 30, "completion_tokens": 8},
            }

        with (
            patch.object(gateway, "_perfil", return_value=(p, "")),
            patch.object(gateway, "_enviar", enviar),
            patch("perfil_ia.guardar") as guardar,
        ):
            r = evaluar.comparar(args)
        guardar.assert_not_called()
        self.assertEqual(p, {"base": "http://localhost/v1", "modelo": "original"})
        a, b = [i["total"] for i in r["informes"]]
        self.assertEqual((a["exitos"], a["tokens"], a["usd_por_exito"]), (1, 152, 0.0004))
        self.assertEqual((b["fallos_proveedor"], b["fallos_agente"], r["llamadas"]), (1, 0, 5))
        self.assertNotIn("detalle privado", str(r))
