"""E250-09. Presupuesto de investigación por objetivo, sin red."""
import unittest
from unittest.mock import Mock, patch

import harness
import herramienta_grail
import progreso
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import memoria, meta, plan


def buscar(id_, texto, **kw):
    return llamadas(peticion(id_, "buscar_grail", consulta=texto, **kw))


class Progreso(unittest.TestCase):
    def setUp(self):
        self.vacia = memoria(estado="sin_resultados")
        self.leer = Mock(return_value=self.vacia)
        self.catalogo = {
            "buscar_grail": herramienta_grail.herramienta(self.leer, lambda: None),
            "cierre": harness.Herramienta("Cierre", {}, (), lambda: {"personas": 8}, "C01"),
        }

    def ejecutar(self, objetivo, *turnos):
        with patch("gateway.turno", side_effect=[plan(objetivo), conforme(), *turnos]) as self.modelo:
            return list(harness.investigar("¿Qué dotación hay en P165?", [], self.catalogo, lambda: None))[-1]

    def test_busqueda_equivalente_no_gasta_otra_lectura_y_cambia_de_fuente(self):
        objetivo = meta(herramientas=["buscar_grail", "cierre"], indicador="personas")
        r = self.ejecutar(
            objetivo, buscar("a", "¿Dotación?", limite=1), buscar("b", "dotacion", limite=8),
            buscar("c", "personal confirmado"), llamadas(peticion("d", "cierre")),
            fin("Hay 8 personas [E3]."),
        )
        self.assertEqual(self.leer.call_count, 2)
        self.assertEqual(r["recuperacion"]["duplicadas_evitadas"], 1)
        self.assertEqual([t["function"]["name"] for t in self.modelo.call_args_list[5].args[2]], ["cierre"])
        self.assertEqual(r["suficiencia"][0]["estado"], "confirmada")

    def test_sin_alternativa_solicita_folio_y_no_confirma(self):
        r = self.ejecutar(meta(), buscar("a", "dotación"), buscar("b", "cuadrilla"))
        self.assertEqual(self.modelo.call_count, 4)
        self.assertEqual(r["parcial"], "fuentes")
        self.assertIn("Dotación en terreno", r["texto"])
        self.assertEqual(r["suficiencia"][0]["estado"], "sin_resultados")

    def test_otra_pagina_obra_revision_o_folio_no_son_duplicados(self):
        b = progreso.Busquedas()
        args = dict(consulta="Entrega E03", fuente="A", pagina=1)
        b.observar(args, self.vacia, [])
        self.assertTrue(b.equivalente(dict(args, consulta="¿Entrega E03?")))
        for cambios in (dict(pagina=2), dict(fuente="B"), dict(consulta="Entrega E02"),
                        dict(observacion="evento#b2"), dict(modo="document")):
            self.assertFalse(b.equivalente(dict(args, **cambios)))
        self.assertFalse(progreso.Busquedas().equivalente(args))
        self.assertFalse(b.fallos)

    def test_continuacion_no_agota_la_meta_y_desde_cero_equivale_a_la_primera(self):
        b = progreso.Busquedas()
        objetivos = [meta(id="O1")]
        b.observar(dict(consulta="Entrega"), self.vacia, objetivos)
        self.assertTrue(b.equivalente(dict(consulta="Entrega", desde=0)))
        siguiente = dict(consulta="Entrega", desde=5)
        self.assertFalse(b.equivalente(siguiente))
        b.observar(siguiente, self.vacia, objetivos)
        self.assertTrue(b.equivalente(siguiente))
        self.assertEqual(b.fallos, {"O1": 1})

    def test_no_agotar_otra_meta_ni_limitar_una_pagina_truncada(self):
        b = progreso.Busquedas()
        objetivos = [meta(id="O1"), meta(id="O2", partida="P166")]
        for texto in ("personal", "asistencia"):
            b.observar(dict(entidad="P165", consulta=texto), self.vacia, objetivos)
        self.assertEqual(b.fallos, {"O1": 2})
        self.assertIsNone(b.alternativas(objetivos, [{"estado":"sin_resultados"}]*2, []))
        b.observar(dict(entidad="P165"), dict(self.vacia, parcial=True), objetivos)
        self.assertFalse(b.equivalente(dict(entidad="P165", limite=8)))

    def test_insistencia_no_agota_rondas(self):
        r = self.ejecutar(meta(), buscar("a", "personal"), buscar("b", "personal"),
                          buscar("c", "Personal."))
        self.assertEqual(self.leer.call_count, 1)
        self.assertEqual(r["parcial"], "fuentes")
        self.assertEqual(r["recuperacion"]["duplicadas_evitadas"], 2)

    def test_no_confundir_decimal_con_miles(self):
        self.assertNotEqual(progreso.clave(dict(consulta="1,500 m²")),
                            progreso.clave(dict(consulta="1.500 m²")))
