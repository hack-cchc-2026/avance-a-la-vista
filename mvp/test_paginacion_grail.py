"""E250-08. El fin de una página no dice nada sobre la cola de GRAIL."""
import importlib.util
from unittest import TestCase, skipUnless
from unittest.mock import patch

import afirmaciones
import agente_obra_nativo
import bloqueos
import gestion
import memoria_temporal
import paginacion_grail as paginas
import resguardo
import test_actas_grail
import test_consulta_grail
from test_actas_grail import CORTE, D05

GRAIL = skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")


class Paginacion(TestCase):
    def test_limite_de_caracteres_y_fila_indivisible(self):
        fila = dict(contenido="x" * 40)
        def leer(inicio, espacio):
            return paginas.pagina(dict(estado="verificada", evidencias=[fila, fila]), 5, inicio, espacio)
        primera = leer(0, 70)
        self.assertEqual((primera["truncamiento"], primera["siguiente"]), ("caracteres", 1))
        self.assertNotIn("siguiente", leer(1, 70))
        self.assertNotIn("siguiente", leer(0, 5))
        self.assertEqual(bloqueos.clasificar("buscar_grail", leer(0, 5)), "truncamiento")
        self.assertEqual(list(afirmaciones.extraer({"siguiente": 12})), [])

    def test_pagina_historica_recalcula_el_cursor_segun_los_hechos(self):
        actas = [dict(evento=n, fuente=str(n), hechos=[{"texto": "a"*7000}]) for n in range(3)]
        vista = dict(actas=actas, contradicciones=[], fecha_hecho=CORTE, al_emitir=None,
                     hasta_evento=None, conocido_hasta=None)
        datos = dict(estado="verificada", evidencias=[dict(fuente=str(n), observacion="o") for n in range(3)],
                     parcial=True, truncamiento="filas", siguiente=7)
        with patch("memoria_temporal.reconstruir", return_value=vista), \
                patch("consulta_grail.buscar_obra", return_value=datos):
            r = memoria_temporal.consultar_grail("s", 1, 1, "A", [], desde=4, fecha_hecho=CORTE)
        self.assertEqual((r["estado"], r["truncamiento"], r["siguiente"]), ("verificada", "caracteres", 6))
        self.assertIsNone(bloqueos.clasificar("reconstruir_actas", r))

    def test_filtro_no_divulga_el_dato_ni_enciende_la_cola(self):
        r = resguardo.grail(dict(estado="verificada", evidencias=[dict(contenido="Contraseña: NO-PUBLICAR")]))
        self.assertNotIn("NO-PUBLICAR", str(r))
        self.assertEqual(bloqueos.clasificar("buscar_grail", r), "filtrado")
        self.assertFalse(bloqueos.sincronizando(r))
        self.assertEqual(bloqueos.clasificar("buscar_grail", dict(estado="sin_resultados")), "sin_resultados")

    @GRAIL
    def test_cinco_filas_con_y_sin_cola_y_sin_hechos(self):
        caso = test_actas_grail.Citas()
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        with patch("agentes_obra.hechos", return_value=[]):
            caso.acta(D05.replace("D05", "A01"))
        caso.proyectar()

        def herramientas():
            return agente_obra_nativo.capacidades(caso.sid, 1, 1)[0]
        def leer(**kw):
            return herramientas()["reconstruir_actas"].ejecutar(partida="INST", fecha_hecho=CORTE, limite=5, **kw)
        vacia = leer()
        self.assertTrue(vacia["sin_hechos"])
        self.assertEqual(bloqueos.clasificar("reconstruir_actas", vacia), "sin_hechos")
        self.assertNotIn("pendientes", vacia)
        ids = [caso.acta(D05.replace("D05", f"F{n}"))["id"] for n in range(11, 17)]
        caso.proyectar()
        r = leer()
        self.assertEqual((r["estado"], r["truncamiento"], r["siguiente"]), ("verificada", "filas", 5))
        self.assertIsNone(bloqueos.clasificar("reconstruir_actas", r))
        otra = leer(desde=r["siguiente"])
        self.assertNotIn("siguiente", otra)
        self.assertEqual([f["evento"] for f in r["evidencias"] + otra["evidencias"]], ids[::-1])
        self.assertTrue(otra["sin_hechos"])
        t = herramientas()["reconstruir_actas"]
        with self.assertRaises(ValueError):
            t.ejecutar(partida="INST", desde=5)
        for n in (-1, True, 1.5, 10**10):
            self.assertFalse(t.validar(dict(partida="INST", fecha_hecho=CORTE, desde=n)))
        buscar = agente_obra_nativo.capacidades(caso.sid, 1, 1, texto_partida="INST")[0]["buscar_grail"].ejecutar
        filtros = dict(entidad="INST", consulta="puntos", modo="document")
        a = buscar(**filtros, limite=2)
        self.assertEqual(a.get("siguiente"), 2, a)
        b = buscar(**filtros, desde=a["siguiente"])
        self.assertEqual([e["evento"] for e in a["evidencias"] + b["evidencias"]],
                         [e["evento"] for e in buscar(**filtros)["evidencias"]])
        caso.acta(D05.replace("D05", "F20"))
        with self.assertRaises(gestion.Acceso):
            buscar(**filtros, desde=a["siguiente"])
        mixta = leer()
        self.assertEqual((mixta["estado"], mixta["pendientes"], mixta["siguiente"]), ("parcial", 1, 5))
        self.assertEqual((mixta["version_consultada"], mixta["ultima_version_verificada"]), (1, 1))
        self.assertEqual(mixta["vigencia"], "historica")
        self.assertEqual(bloqueos.clasificar("reconstruir_actas", mixta), "sincronizacion")
        self.assertEqual(len(leer(desde=mixta["siguiente"])["evidencias"]), 1)

    @GRAIL
    def test_explorador_mezcla_originales_y_eventos_sin_repetir(self):
        caso = test_consulta_grail.Lectura()
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        caso.proyectar()
        ruta = "archivo/grail?ensayo=1&version=1&entidad=P040"
        for filtro in ["desde=-1", "desde=1&desde=2", "desde=1.1", "limite=0", "limite=9"]:
            caso.app.req(ruta+"&"+filtro, 422)
        uno = caso.app.req(ruta+"&limite=1")["resultado"]
        dos = caso.app.req(ruta+"&desde="+str(uno["siguiente"]))["resultado"]
        total = caso.app.req(ruta)["resultado"]
        self.assertEqual(uno["evidencias"] + dos["evidencias"], total["evidencias"])
        self.assertNotIn("siguiente", dos)
        caso.app.accion("dotacion", personas=12)
        caso.app.req(ruta+"&desde=1", 409)
