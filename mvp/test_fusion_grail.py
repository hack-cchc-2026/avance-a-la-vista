import os
import unittest
from threading import Event
from unittest.mock import patch

import fusion_grail as fusion


def fila(fuente, fragmento="a"):
    return {"fuente": fuente, "fragmento": fragmento, "texto": fuente, "puntaje": 1.0}


class Fusion(unittest.TestCase):
    def setUp(self):
        configuracion = patch.dict(
            os.environ, ODINIA_RERANKER="", ODINIA_RERANK_TOP="2", ODINIA_RERANK_MS="500"
        )
        configuracion.start()
        self.addCleanup(configuracion.stop)
        self.listas = {"bm25": [fila("A"), fila("B"), fila("C")], "semantica": [fila("B")]}

    def test_rrf_une_por_fragmento_y_conserva_rangos(self):
        self.listas["grafo"] = [fila("D"), fila("D"), fila("D", "b")]
        orden = fusion.fusionar("pregunta", self.listas)
        self.assertEqual([c["fuente"] for c in orden], ["B", "A", "C", "D", "D"])
        registro = orden[0]["procedencia"]
        self.assertEqual(registro["rangos"], {"bm25": 2, "semantica": 1})
        self.assertAlmostEqual(registro["rrf"], 1 / 7 + 1 / 6)
        self.assertEqual(orden[3]["procedencia"]["rangos"], {"grafo": 1})
        self.assertNotIn("procedencia", self.listas["bm25"][0])

    def test_modelo_no_agrega_ni_sustituye_fuentes(self):
        os.environ["ODINIA_RERANKER"] = "local"
        with patch.object(fusion, "_puntuar", return_value=[-3, 1]) as modelo:
            orden = fusion.fusionar("¿Dotación?", self.listas)
            self.assertEqual([c["fuente"] for c in modelo.call_args.args[-1]], ["B", "A"])
            self.assertEqual([c["fuente"] for c in orden], ["A", "B", "C"])
            self.assertEqual(orden[0]["procedencia"]["logit"], 1)
            self.assertNotIn("logit", orden[-1]["procedencia"])
            self.assertEqual(fusion.fusionar("igual, otra obra", {}), [])
            self.assertEqual(modelo.call_count, 1)

    def test_fallo_o_presupuesto_mantiene_rrf(self):
        esperado = fusion.fusionar("pregunta", self.listas)
        os.environ["ODINIA_RERANKER"] = "local"
        with patch.object(fusion, "_puntuar", side_effect=[RuntimeError(), [float("nan"), 2], [1]]):
            with self.assertLogs("fusion_grail", level="WARNING"):
                self.assertEqual(fusion.fusionar("pregunta", self.listas), esperado)
            for _ in range(2):
                self.assertEqual(fusion.fusionar("pregunta", self.listas), esperado)
        fin = Event()
        os.environ["ODINIA_RERANK_MS"] = "10"
        with patch.object(fusion, "_puntuar", side_effect=lambda *_: fin.wait(2)):
            try:
                self.assertEqual(fusion.fusionar("pregunta", self.listas), esperado)
                self.assertTrue(fusion._turno.locked())
            finally:
                fin.set()
                fusion._cpu.submit(lambda: None).result(timeout=3)
        with patch.object(fusion, "_puntuar") as modelo:
            with fusion._turno:
                self.assertEqual(fusion.fusionar("pregunta", self.listas), esperado)
            os.environ["ODINIA_RERANK_TOP"] = "0"
            self.assertEqual(fusion.fusionar("pregunta", self.listas), esperado)
            modelo.assert_not_called()

    def test_acceso_y_vigencia_antes_del_modelo(self):
        import indice_grail
        from test_indice_grail import doc

        docs = [
            doc(4, "P165 dotación nueva", "P165", sustituye=1),
            doc(3, "P165 dotación ajena", "P165"),
            doc(2, "P165 dotación semana anterior", "P165"),
            doc(1, "P165 dotación obsoleta", "P165"),
        ]
        docs[1][0]["_elegible"] = False
        for ruta in ("", "local"):
            os.environ["ODINIA_RERANKER"] = ruta
            with patch.object(fusion, "_puntuar", return_value=[0, 1]) as modelo:
                r = indice_grail.recuperar("proyecto", docs, "dotación P165", "global", 4)
                permitidas = {"memoria_obra:2", "memoria_obra:4"}
                self.assertEqual({e["fuente"] for e in r["evidencias"]}, permitidas)
                if ruta:
                    self.assertEqual({f["fuente"] for f in modelo.call_args.args[-1]}, permitidas)
                else:
                    modelo.assert_not_called()

    def test_rango_y_puntaje_no_respaldan_cifras_de_obra(self):
        import harness

        datos = {"procedencia": {"rangos": {"bm25": 8}, "rrf": 0.3, "logit": 12}}
        for cifra in ("8", "0.3", "12"):
            with self.subTest(cifra=cifra), self.assertRaisesRegex(ValueError, "Sin respaldo individual"):
                harness.verificar(f"Se anotó {cifra} [E1].", {"1": {"datos": datos}})
