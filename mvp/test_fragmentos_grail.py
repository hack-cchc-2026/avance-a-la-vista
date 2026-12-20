"""Contexto, referencia estable y aislamiento de la lectura ampliada."""
import asyncio
from contextlib import closing
import importlib.util
import json
from pathlib import Path
from unittest import TestCase, skipUnless

import consulta_grail
import gestion
import grail_obras
import indice_grail
import test_agentes_obra
import test_consulta_grail


class Contexto(TestCase):
    def test_tabla_y_acta_extensa(self):
        filas = [dict(partida="P040", campo="personal", valor=8, ref=f"F{i}") for i in range(120)]
        filas.insert(79, dict(partida="P165", campo="personal", valor=17, ref="F80", pagina=2))
        for tipo in ("acta", "planilla"):
            datos = dict(obra="DEMO-01", documento=dict(tipo=tipo, corte="2026-04-15", hechos=filas))
            e = dict(observacion="abc", tipo=tipo, version=5, fuente="eventos:5",
                     contenido=json.dumps(datos))
            def buscar():
                return indice_grail.recuperar("demo", [(e,datos,{"P165","P040"},5)],
                                               "P165 dotación", "document", 5)["evidencias"][0]
            r = buscar()
            self.assertEqual(r["ubicacion"]["corte"], "2026-04-15")
            self.assertEqual(r["ubicacion"]["pagina"], 2)
            self.assertEqual(r["ubicacion"]["ref"], "F80")
            self.assertEqual(json.loads(r["contenido"]), filas[79])
            indice_grail.reconstruir()
            self.assertEqual(buscar(), r)

    def test_cambio_pagina_en_hecho(self):
        texto = "inicio. " * 400 + "P040 con entrega pendiente\f para el 2026-04-15 OC-777."
        e = dict(observacion="abc", tipo="acta", fuente="evento", contenido=texto)
        r = indice_grail.recuperar("a", [(e,{},set(),1)],"OC-777","document",1)["evidencias"][0]
        self.assertIn("pendiente\f para el 2026-04-15", r["contenido"])
        self.assertEqual(texto[r["inicio"]:], r["contenido"])

    @skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_bloque_demo(self):
        app = test_consulta_grail.Lectura()
        app.setUp()
        self.addCleanup(app.doCleanups)
        app.app.aplicar("04_ruta.xlsx")
        app.proyectar()
        e = app.buscar(consulta="P165",modo="local")["evidencias"][0]
        referencia = e["recuperar_con"]
        indice_grail.reconstruir()
        bloque = app.buscar(observacion=referencia)["evidencias"][0]
        self.assertEqual(bloque["ubicacion"], e["ubicacion"])
        self.assertEqual(bloque["contenido"], e["contenido"])
        self.assertTrue(bloque["vecinos"])
        self.assertFalse(app.buscar(observacion=e["observacion"]+"#b99999")["evidencias"])
        app.app.reiniciar()
        self.assertEqual(app.buscar(observacion=referencia)["estado"],"desactualizada")

    @skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_aislamiento_y_rectificacion(self):
        app = test_agentes_obra.Agentes()
        app.setUp()
        self.addCleanup(app.doCleanups)
        app.acta(8)
        sid = gestion.sesion(app.app.cookie)
        def proyectar():
            with closing(gestion.conectar()) as con:
                raiz = test_consulta_grail.raiz(Path(gestion.ruta_gestion()))
                for oid in (1,2):
                    asyncio.run(grail_obras.proyectar(con, raiz, oid))
        def leer(obra=1, **kw):
            return consulta_grail.buscar_obra(sid=sid, obra=obra, revision=1, **kw)["evidencias"]
        proyectar()
        e = leer(consulta="dotación", modo="document")[0]
        self.assertEqual(e["obra"], 1)
        self.assertEqual(e["partida"], "A")
        self.assertEqual(e["ubicacion"]["corte"], "2026-01-10")
        ref = e["recuperar_con"]
        self.assertFalse(leer(obra=2, observacion=ref))
        bloque = leer(observacion=ref)[0]
        self.assertNotIn("reservado",str(bloque))
        self.assertIn('"valor": 8',bloque["contenido"])
        import test_mvp
        app.escribir("acta", archivo=test_mvp.file("acta.txt",b"A. Terreno confirma 12 personas."),
                     corte="2026-01-10", sustituye=int(e["fuente"].split(":")[1]))
        proyectar()
        self.assertFalse(leer(observacion=ref))
        self.assertFalse(leer(observacion=e["observacion"]))
        self.assertIn('"valor": 12',leer(consulta="personal",modo="document")[0]["contenido"])
        app.api("salir",{})
        with self.assertRaises(gestion.Acceso):
            leer(observacion=ref)
