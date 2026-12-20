from collections import Counter
import json
from pathlib import Path
import unittest

from casos import preparar
from evaluar import medir, resumen
from generar import calificar, CLAVES


class Evaluacion(unittest.TestCase):
    def setUp(self):
        self.docs, self.casos = preparar()

    def test_cobertura(self):
        self.assertEqual(len({c["id"] for c in self.casos}), 100)
        grupos = Counter(c["categoria"] for c in self.casos)
        self.assertEqual(len(grupos), 10)
        self.assertEqual(set(grupos.values()), {10})
        for c in self.casos:
            self.assertEqual(bool(c["hechos"]), not c["abstener"])
            self.assertEqual(set(c["obligatorias"]) | set(c["excluidas"]), set(self.docs))
            self.assertFalse(set(c["obligatorias"]) & set(c["excluidas"]))
            for h in c["hechos"]:
                self.assertEqual(c["obra"], self.docs[h["fuente"]]["obra"])
                self.assertIn(c["obra"], c["permisos"])

    def test_perdida_y_mezcla(self):
        c = next(c for c in self.casos if len(c["hechos"]) == 2)
        n, m = c["obligatorias"]
        filas = [(n, ""), (101, ""), (2, "")]
        r = medir(c, self.docs, filas, "verificada")
        self.assertEqual((r["R5"], r["P5"], r["compuesta"], r["respaldo"]), (.5, .2, 0, 0))
        self.assertEqual((r["fuga"], r["obsoletas"]), (1, 1))
        hechos = [{k:h[k] for k in CLAVES} for h in c["hechos"]]
        completas = [(i, json.dumps(self.docs[i]["datos"], ensure_ascii=False)) for i in (n,m)]
        self.assertEqual(calificar(c, completas, hechos)["cifras"], 1)
        self.assertEqual(calificar(c, filas, hechos)["citas"], 0)
        hechos[0]["valor"], hechos[1]["valor"] = hechos[1]["valor"], hechos[0]["valor"]
        mal = calificar(c, completas, hechos)
        self.assertEqual((mal["error_critico"], mal["cifras"]), (1, 0))

    def test_formato_y_cifras(self):
        c = self.casos[0]
        h = {k: c["hechos"][0][k] for k in CLAVES}
        for hechos in (None, {}, [dict(h, fuente=True)], [dict(h, valor=True)], [{}]):
            mal = calificar(c, [], hechos)
            self.assertEqual((mal["formato_invalido"], mal["cifras"], mal["citas"]), (1, 0, 0))
        self.assertEqual(calificar(c, [], [])["cifras"], 0)
        filas = [(h["fuente"], json.dumps(dict(h, valor=h["valor"]*10), ensure_ascii=False))]
        self.assertEqual(calificar(c, filas, [h])["error_critico"], 1)

    def test_abstener(self):
        c = self.casos[-1]
        self.assertEqual(medir(c, self.docs, [], "sin_resultados")["fuga"], 1)
        self.assertEqual(medir(c, self.docs, [], "denegada")["fuga"], 0)
        self.assertEqual(calificar(c, [], [])["abstencion"], 1)
        self.assertEqual(calificar(c, [], None)["abstencion"], 0)

    def test_informe(self):
        base = json.loads(Path(__file__).with_name("base.json").read_text())
        self.assertEqual(base["resumen"], resumen(base["resultados"]))
        self.assertEqual([r["id"] for r in base["resultados"]], [c["id"] for c in self.casos])
        for k in ("fuga", "obsoletas"):
            self.assertEqual(base["resumen"]["total"][k], 0)
