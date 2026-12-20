"""AG4. Desde el índice hasta la selección que recibe el agente."""
import json
import os
from unittest import TestCase
from unittest.mock import patch

import herramienta_grail
import indice_grail as indice
import observabilidad
from test_indice_grail import doc


def acta(n, folio, codigo, entidad="P165"):
    extractos = [
        dict(ref="F3", origen="línea 3", texto="Apertura de faena.", folio=folio, asunto="Obra"),
        dict(ref="F4", origen="línea 4", texto=f"{codigo} personal en terreno.", folio=folio, asunto="Obra"),
    ]
    return doc(n, "{}", entidad, corte="2026-06-16", _extractos=extractos)


class Recuperacion(TestCase):
    def setUp(self):
        entorno = patch.dict(os.environ, ODINIA_RERANKER="")
        entorno.start()
        self.addCleanup(entorno.stop)

    def test_codigos_de_obra(self):
        for prefijo in ("P", "MAT", "OC", "OT", "ENTREGA", "CUADRILLA", "ACTA", "DECISIÓN", "PROMESA"):
            with self.subTest(prefijo=prefijo):
                docs = [doc(n, f"{prefijo}-{n} personal", "sector") for n in (12, 123)]
                for modo in indice.MODOS:
                    r = indice.recuperar("a", docs, f"{prefijo.lower()}_12 gente", modo, 8)
                    self.assertEqual([e["fuente"] for e in r["evidencias"]], ["memoria_obra:12"])
                    self.assertEqual(r["evidencias"][0]["contenido"], f"{prefijo}-12 personal")
        self.assertTrue(indice.filtro_codigos("entrega 12 toneladas")(indice.conceptos("entrega de material")))

    def test_folio_y_codigo_en_la_misma_linea(self):
        docs = [acta(1, "D04", "OC-12"), acta(2, "D05", "OC-12"), acta(3, "E02", "OC-13")]
        for modo in indice.MODOS:
            with self.subTest(modo=modo):
                r = indice.recuperar("a", docs, "d-04 OC12", modo, 8)
                self.assertEqual([e["recuperar_con"] for e in r["evidencias"]], ["1#F4"])
                self.assertEqual(r["evidencias"][0]["ubicacion"]["origen"], "línea 4")
                self.assertEqual(indice.recuperar("a", docs, "E02 OC12", modo, 8)["fragmentos"], 0)

    def test_parafrasis_con_fuente(self):
        docs = [doc(1, "Se entregaron 50 sacos de cemento en la bodega.", "A"),
                doc(2, "Asistieron doce trabajadores al turno nocturno.", "B"),
                doc(3, "Se constató una filtración de agua en la cubierta.", "C")]
        for pregunta, esperado in (("¿Qué llegó al almacén?", "1#b0"),
                                   ("¿Qué problemas de humedad hubo en el techo?", "3#b0")):
            r = indice.recuperar("a", docs, pregunta, "local", 1)
            self.assertEqual(r["evidencias"][0]["recuperar_con"], esperado)

        if os.getenv("ODINIA_E5"):
            r = indice.recuperar("a", docs, "¿Cuántos obreros vinieron anoche?", "local", 1)
            self.assertEqual(r["semantica"], "multilingual-e5-small")
            self.assertEqual(r["evidencias"][0]["recuperar_con"], "2#b0")
            self.assertEqual(r["evidencias"][0]["coincidencias"], [])

    def test_seleccion_por_modo(self):
        docs = [acta(1, "D04", "OC-12"), acta(2, "D05", "OC-13"),
                doc(3, "despacho", "P165"), doc(4, "otros", "P040")]
        docs[2][0]["tipo"] = "evento"
        def leer(consulta, modo, limite):
            return indice.recuperar("a", docs, consulta, modo, limite)
        buscar = herramienta_grail.herramienta(leer, lambda: None)
        turno = observabilidad._Turno()
        token = observabilidad._ACTIVA.set(turno)
        self.addCleanup(observabilidad._ACTIVA.reset, token)
        for modo, total in (("local", 2), ("document", 2), ("cascade", 3), ("global", 3)):
            with self.subTest(modo=modo):
                r = buscar.ejecutar(consulta="¿Cuánta gente trabajó en terreno?", modo=modo, limite=8)
                traza = turno.consultas[-1]
                self.assertEqual(r["fragmentos"], total)
                self.assertEqual({e["recuperar_con"] for e in r["evidencias"]},
                                 {"1#F4", "2#F4"} | ({"3#b0"} if total == 3 else set()))
                self.assertEqual(len({e["fragmento"] for e in traza["seleccion"]}), total)
                for e in traza["seleccion"]:
                    self.assertTrue(any(all(c[k] == v for k, v in e.items()) for c in traza["candidatos"]))
                if modo == "global":
                    self.assertTrue(all(e["comunidades"] == ["P165"] for e in r["evidencias"]))
        self.assertNotIn("personal", json.dumps(turno.consultas))
