"""Aislamiento de candidatos y semántica opcional de AG14."""
import json
import os
from unittest import TestCase
from unittest.mock import patch

import indice_grail as indice
from test_indice_grail import doc


class Hibrida(TestCase):
    def setUp(self):
        self.docs = [doc(3, "P165 personal OC-145", "P165"),
                     doc(2, "P165 placa OC-144", "P165"),
                     doc(1, "P040 personal OC-145", "P040")]

    def buscar(self, q, modo="cascade"):
        return indice.recuperar("obra", self.docs, q, modo, 10)["evidencias"]

    def test_codigos_antes_de_expandir(self):
        for modo in indice.MODOS:
            self.assertEqual(self.buscar("P165 OC-777", modo), [])
            self.assertEqual(self.buscar("OC-14 P165", modo), [])
            self.assertEqual(self.buscar("P165 y P040", modo), [])
            self.assertEqual([r["observacion"] for r in self.buscar("P-165 OC 145", modo)], ["3"])

    def test_comparaciones(self):
        for q in ("compara OC-144 y OC-145 en P165", "P165 OC144 vs OC145"):
            self.assertEqual({r["observacion"] for r in self.buscar(q)}, {"2", "3"})
        q = "Contrasta OC-144 P165 frente a OC-145 P040"
        self.assertEqual({r["observacion"] for r in self.buscar(q)}, {"1", "2"})

    def test_candidatos_elegibles_por_fila(self):
        filas = [{"partida": "P165", "orden": "OC-145"}, {"partida": "P040", "orden": "OC-777"}]
        nuevo = doc(4, json.dumps(filas), "P165", filas=filas, sustituye=3)
        self.docs[1][0]["_elegible"] = False
        self.docs.insert(0, nuevo)
        with patch("semantica_grail.similitudes", return_value=([], "desactivada")) as sim:
            self.assertEqual(self.buscar("P165 OC-777"), [])
            self.assertEqual(sim.call_args.args[2], [])
            self.buscar("P165")
            self.assertEqual(len(sim.call_args.args[2]), 1)
            self.assertNotIn("OC-777", sim.call_args.args[2][0])

    def test_degradacion_y_parafrasis(self):
        with patch.dict(os.environ, ODINIA_E5="/modelo/faltante"), \
                patch("semantica_grail._modelo", side_effect=OSError):
            resultado = indice.recuperar("obra", self.docs, "¿Cuánta gente vino a P165?", "local", 2)
        self.assertEqual(resultado["semantica"], "no_disponible")
        self.assertEqual(resultado["evidencias"][0]["observacion"], "3")

    def test_misma_clave_en_dos_obras(self):
        for obra, cantidad in (("a", 3), ("b", 8), ("a", 3)):
            docs = [doc(1, f"P165 personal {cantidad}", "P165")]
            r = indice.recuperar(obra, docs, "gente P165", "local", 1)
            self.assertEqual(r["evidencias"][0]["contenido"], f"P165 personal {cantidad}")

    def test_sin_coincidencia_lexica(self):
        docs = [doc(n, t, "P165") for n,t in enumerate((
            "P165 La entrega de cemento fue de 10 kg", "P165 Asistieron doce trabajadores a la obra",
            "P165 Se constató una filtración de agua"))]
        with patch("semantica_grail.similitudes", return_value=([.70,.87,.71], "simulada")):
            r = indice.recuperar("p", docs, "How many workers were on site?", "local", 1)
        self.assertEqual(r["evidencias"][0]["observacion"], "1")
        self.assertEqual(r["evidencias"][0]["coincidencias"], [])
        if os.getenv("ODINIA_E5"):
            real = indice.recuperar("p", docs, "How many workers were on site?", "local", 1)
            self.assertEqual(real["semantica"], "multilingual-e5-small")
            self.assertEqual(real["evidencias"][0]["observacion"], "1")
