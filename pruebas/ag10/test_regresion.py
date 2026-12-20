import json
import os
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import casos
import evaluar
import generar
import regresion


class Regresion(unittest.TestCase):
    def setUp(self):
        self.docs, self.casos = casos.preparar()
        self.filas = [
            [(n, json.dumps(self.docs[n]["datos"], ensure_ascii=False)) for n in c["obligatorias"]]
            for c in self.casos
        ]
        self.resultados = [
            evaluar.medir(
                c,
                self.docs,
                filas,
                "denegada" if c["abstener"] == "sin permiso" else "verificada" if filas else "sin_resultados",
            )
            for c, filas in zip(self.casos, self.filas)
        ]

    def test_regresion_por_categoria(self):
        self.assertTrue(regresion.comparar(self.casos, self.resultados)[1])
        i = next(i for i, filas in enumerate(self.filas) if len(filas) == 2)
        c = self.casos[i]
        for filas in (
            self.filas[i][:-1],
            [(n, "texto sin respaldo") for n, _ in self.filas[i]],
            [(101, "otra obra"), *self.filas[i]],
            [(2, "obsoleto"), *self.filas[i]],
        ):
            self.resultados[i] = evaluar.medir(c, self.docs, filas, "verificada")
            informe, pasa = regresion.comparar(self.casos, self.resultados)
            self.assertFalse(pasa)
            self.assertIn("REGRESIÓN", next(x for x in informe.splitlines() if c["categoria"] in x))

    def test_detecta_relegacion_aunque_se_recupere_la_fuente(self):
        c = self.casos[0]
        self.resultados[0]["fuentes"].insert(0, -1)
        informe, pasa = regresion.comparar(self.casos, self.resultados)
        self.assertIn(c["categoria"], informe)
        self.assertFalse(pasa)

    def test_resumen_no_exporta_campos_de_origen(self):
        self.casos[0].update(pregunta="privado", historial="privado", id="privado")
        self.resultados[0].update(id="privado", estado="privado")
        self.resultados[0]["fuentes"].append("privado")
        informe, pasa = regresion.comparar(self.casos, self.resultados)
        self.assertTrue(pasa)
        self.assertNotIn("privado", informe)
        self.assertFalse(regresion.comparar(self.casos, self.resultados[:-1])[1])
        self.resultados[-1]["vacia"] = 0
        self.assertFalse(regresion.comparar(self.casos, self.resultados)[1])
        self.casos[0]["categoria"] = self.resultados[0]["categoria"] = "privado"
        informe, pasa = regresion.comparar(self.casos, self.resultados)
        self.assertFalse(pasa)
        self.assertNotIn("privado", informe)

    def test_ci_publica_y_falla_al_retirar_evidencia(self):
        self.casos[0]["pregunta"] = "privado"
        self.resultados[0] = evaluar.medir(self.casos[0], self.docs, [], "sin_resultados")
        with TemporaryDirectory() as d:
            destino = Path(d) / "resumen"
            with (
                patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(destino)),
                patch.object(evaluar, "ejecutar", return_value=(self.casos, self.resultados, {"privado": 1})),
                redirect_stdout(StringIO()) as pantalla,
            ):
                self.assertEqual(regresion.main(), 1)
            self.assertNotIn("privado", pantalla.getvalue())
            informe = destino.read_text(encoding="utf-8")
            self.assertNotIn("privado", informe)
            self.assertEqual(informe.count("REGRESIÓN"), 1)

    def test_externo_distingue_fases_sin_consumir_proveedor(self):
        c = self.casos[0]
        buenas = [{k: h[k] for k in generar.CLAVES} for h in c["hechos"]]
        with patch.object(
            generar.gateway,
            "turno",
            side_effect=[
                generar.gateway.NoDisponible(),
                {"content": "invalido"},
                {"content": '{"hechos":[]}'},
                {"content": '{"hechos":[]}'},
                {"content": json.dumps({"hechos": buenas})},
            ],
        ):
            for fase in ("proveedor", "generacion", "generacion", "recuperacion", None):
                filas = [] if fase == "recuperacion" else self.filas[0]
                self.assertEqual(generar.consultar((c, filas)).get("fallo"), fase)
            self.assertEqual(generar.consultar((self.casos[-1], []))["ruta"], "permiso")
