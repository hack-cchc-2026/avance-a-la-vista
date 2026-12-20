"""Integración del lector estructural con el SDK real y bases descartables."""
import asyncio
from contextlib import closing
import importlib.util
from pathlib import Path
import sqlite3
from unittest import TestCase, skipUnless
from unittest.mock import patch

import consulta_grail
import gestion
import grail_obras
import proyector
import servicio
import test_agentes_obra
import test_mvp


def raiz(db):
    return db.parent / ".grail" / db.name


class Lectura(TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.db = Path(servicio.DB)
        self.con = sqlite3.connect(self.db)
        self.addCleanup(self.con.close)

    def buscar(self, **opciones):
        return consulta_grail.buscar(self.db, ensayo=1, version=self.app.v, **opciones)

    def proyectar(self):
        asyncio.run(proyector.procesar(self.con, raiz(self.db)))

    def test_pendiente_y_limites(self):
        self.assertEqual(self.buscar()["estado"], "pendiente")
        for datos in [dict(limite=True),dict(limite=21),dict(entidad=" "),dict(categoria=7)]:
            with self.assertRaises(ValueError):
                self.buscar(**datos)
        self.assertEqual(consulta_grail.buscar(self.db, ensayo=2, version=1)["estado"], "desactualizada")
        self.assertEqual(consulta_grail.buscar(self.db.parent/"ausente", ensayo=1, version=1)["estado"],
                         "no_disponible")
        self.assertFalse((self.db.parent/"ausente").exists())

    @skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_recuperar_historia_sin_atribuir_vigencia(self):
        self.proyectar()
        self.app.accion("dotacion", personas=12)
        self.app.accion("dotacion", personas=8)
        parcial = self.buscar(entidad="P165")
        self.assertEqual(parcial["estado"], "parcial")
        self.assertEqual(parcial["vigencia"], "historica")
        self.assertEqual(parcial["pendientes"], 2)
        self.assertEqual(parcial["version_consultada"], 3)
        self.assertEqual(parcial["ultima_version_verificada"], 1)
        self.assertEqual([e["version"] for e in parcial["evidencias"]], [1])
        self.assertEqual(self.buscar(entidad="P000")["estado"], "pendiente")
        clave = self.con.execute("SELECT proyecto FROM memoria").fetchone()[0]
        marca = raiz(self.db)/clave/".escribiendo"
        marca.touch()
        self.assertEqual(self.buscar()["evidencias"], [])
        marca.unlink()
        self.proyectar()
        self.assertEqual(self.buscar()["estado"], "verificada")
        self.assertEqual(self.buscar(entidad="P000")["estado"], "sin_resultados")
        with self.con:
            self.con.execute("UPDATE memoria SET observacion=NULL WHERE version=2")
        self.assertEqual(self.buscar()["estado"], "inconsistente")

    @skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_antecedente_antiguo_y_ensayo(self):
        self.app.aplicar("04_ruta.xlsx")
        for n in [12,8]*15:
            self.app.accion("dotacion", personas=n)
        self.proyectar()
        r = self.buscar(entidad="p165")
        self.assertEqual(r["estado"], "verificada")
        self.assertEqual([e["version"] for e in r["evidencias"]], [1])
        e = r["evidencias"][0]
        self.assertEqual(e["fuente"], "eventos:1")
        self.assertEqual(e["vigencia"], "historica")
        self.assertIn("Cierre original", e["contenido"])
        self.assertTrue(e["relaciones"])
        self.assertEqual(self.buscar(categoria=e["categoria"])["evidencias"][0]["observacion"], e["observacion"])
        self.assertEqual(self.buscar(observacion=e["observacion"])["evidencias"][0]["id"], e["id"])
        self.assertEqual(self.buscar(entidad="P040",categoria=e["categoria"])["estado"], "sin_resultados")
        self.assertEqual(self.buscar(entidad="P000")["evidencias"], [])
        reciente = self.buscar(limite=2)
        self.assertTrue(reciente["parcial"])
        self.assertEqual([d["version"] for d in reciente["evidencias"]],[32,31])
        self.assertEqual([d["vigencia"] for d in reciente["evidencias"]], ["revision_actual", "historica"])
        self.app.reiniciar()
        self.proyectar()
        self.assertEqual(self.buscar()["estado"], "desactualizada")
        otro = consulta_grail.buscar(self.db,ensayo=2,version=self.app.v,entidad="P165")
        self.assertEqual([d["version"] for d in otro["evidencias"]],[33])
        self.assertNotEqual(e["id"],otro["evidencias"][0]["id"])

    @skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_identificador_ambiguo_no_se_puede_citar(self):
        self.app.accion("dotacion", personas=12)
        self.app.accion("dotacion", personas=8)
        self.proyectar()
        actual = self.buscar(limite=1)["evidencias"][0]
        # La primera fila coincide con el índice. Un filtro o el límite ocultaría
        # que otro evento de SQLite apunta a la misma observación del proyecto.
        with self.con:
            self.con.execute("UPDATE memoria SET observacion=? WHERE version=1",
                             (actual["observacion"],))
        for filtros in (dict(limite=1), dict(categoria=actual["categoria"]),
                        dict(observacion=actual["observacion"])):
            with self.subTest(filtros=filtros):
                self.assertEqual(self.buscar(**filtros), dict(estado="inconsistente", evidencias=[]))

    @skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_fallo_cambio_y_discrepancia(self):
        self.proyectar()
        with patch("grail.MemoryProject.recall",side_effect=RuntimeError("privado")):
            self.assertEqual(self.buscar(),dict(estado="no_disponible",evidencias=[]))
        clave = self.con.execute("SELECT proyecto FROM memoria").fetchone()[0]
        marca = raiz(self.db)/clave/".escribiendo"
        marca.touch()
        self.assertEqual(self.buscar()["estado"],"pendiente")
        marca.unlink()
        with self.con:
            self.con.execute("UPDATE memoria SET observacion='otro'")
        self.assertEqual(self.buscar()["estado"],"inconsistente")
        def cambiar(*args):
            self.app.accion("dotacion", personas=12)
            return dict(estado="verificada",evidencias=[{}])
        with patch.object(consulta_grail,"_recuperar",side_effect=cambiar):
            self.assertEqual(self.buscar(),dict(estado="desactualizada",evidencias=[]))


@skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
class Cartera(TestCase):
    def test_aislamiento_y_permisos(self):
        app = test_agentes_obra.Agentes()
        app.setUp()
        self.addCleanup(app.doCleanups)
        app.acta(8)
        app.base["id"] = 2
        app.acta(12)
        with closing(gestion.conectar()) as con:
            for oid in (1,2):
                asyncio.run(grail_obras.proyectar(con,raiz(Path(gestion.ruta_gestion())),oid))
        def leer(oid):
            return consulta_grail.buscar_obra(sid=gestion.sesion(app.app.cookie), obra=oid,
                                             revision=1, entidad="A")
        for oid, n in [(1,8),(2,12)]:
            r = leer(oid)
            self.assertEqual(r["estado"],"verificada")
            self.assertEqual(len(r["evidencias"]),1)
            e = r["evidencias"][0]
            self.assertIn(f'"valor": {n}', e["contenido"])
            self.assertNotIn("reservado",str(r))
            self.assertTrue(e["categoria"].startswith(f"obra-{oid}/"))
        # En una misma revisión pueden coexistir actas verificadas y pendientes.
        app.acta(9)
        parcial = leer(2)
        self.assertEqual(parcial["estado"], "parcial")
        self.assertEqual(parcial["pendientes"], 1)
        self.assertEqual(parcial["vigencia"], "historica")
        self.assertEqual(len(parcial["evidencias"]), 1)
        self.assertEqual(leer(1)["estado"], "verificada")
        u = dict(usuario="visita",nombre="Visita",rol="lector",clave="prueba privada",activa=True,obras=[1])
        app.api("usuario",u)
        app.api("entrar",u)
        self.assertTrue(leer(1)["evidencias"])
        with self.assertRaises(gestion.Acceso) as error:
            leer(2)
        self.assertEqual(error.exception.codigo,403)
        app.api("salir",{})
        with self.assertRaises(gestion.Acceso) as error:
            leer(1)
        self.assertEqual(error.exception.codigo,401)
