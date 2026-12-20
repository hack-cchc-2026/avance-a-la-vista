import asyncio
from contextlib import closing
import importlib.util
import os
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

import gestion
import grail_obras
import test_decisiones
import test_gestion

CIFRADO = importlib.util.find_spec("cryptography")
if CIFRADO:
    import respaldo


@unittest.skipUnless(CIFRADO, "Requiere requisitos-respaldo.txt")
class Respaldo(unittest.TestCase):
    def setUp(self):
        self.t = test_gestion.Gestion()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.base = self.t.db
        self.raiz = self.base.parent
        self.clave = self.raiz / "secreto.key"
        self.copias = self.raiz / "copias"
        self.destino = self.raiz / "recuperado"
        respaldo.inicializar(self.clave)
        self.t.api("obra", dict(accion="guardar", obra=test_gestion.proyecto()))

    def copiar(self, cantidad=7):
        return respaldo.crear(self.base, self.copias, self.clave, cantidad)

    def test_sin_demo_ni_grail_con_wal(self):
        with closing(gestion.conectar()) as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("PRAGMA wal_autocheckpoint=0")
            self.t.api("obra", dict(accion="guardar", obra=dict(test_gestion.proyecto(), nombre="Segunda")))
            copia, original = self.copiar()
            self.assertEqual(original["obras"], 2)
            self.assertEqual(original["cartera"]["verificadas"], 0)
            self.assertGreater(original["cartera"]["pendientes"], 0)
            self.assertFalse(self.base.exists())
            self.assertEqual(copia.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(b"Segunda", copia.read_bytes())
            nueva, informe = respaldo.restaurar(copia, self.destino, self.clave)
            self.assertFalse(nueva.exists())
            self.assertEqual(informe, original)
            self.assertTrue(con.execute("SELECT 1 FROM sesiones").fetchone())
        with patch.dict(os.environ, OBRA_DB=str(nueva)):
            self.assertNotIn("yo", self.t.api())
            self.t.api("entrar", self.t.alta)
            self.assertEqual([o["nombre"] for o in self.t.api()["obras"]], ["Segunda", "Escuela"])
            self.assertFalse(self.t.api()["demo"])

    def test_origen_de_las_obras_restauradas(self):
        self.t.api("obra", dict(accion="guardar", obra=test_gestion.proyecto(), sintetico=True))
        copia, _ = self.copiar()
        nueva, _ = respaldo.restaurar(copia, self.destino, self.clave)
        with patch.dict(os.environ, OBRA_DB=str(nueva)):
            gestion.preparar()
            self.t.api("entrar", self.t.alta)
            self.assertEqual({o["id"]: o["sintetico"] for o in self.t.api()["obras"]},
                             {1: False, 2: True})
            self.assertEqual([o["id"] for o in self.t.api("ejecutivo", {})["obras"]], [1])

    def test_clave_permisos_y_destino(self):
        with self.assertRaises(FileExistsError):
            respaldo.inicializar(self.clave)
        self.clave.chmod(0o644)
        with self.assertRaises(ValueError):
            self.copiar()
        self.clave.chmod(0o600)
        copia, _ = self.copiar()
        otra = self.raiz / "otra.key"
        respaldo.inicializar(otra)
        with self.assertRaises(ValueError):
            respaldo.restaurar(copia, self.destino, otra)
        copia.write_bytes(copia.read_bytes()[:-20])
        with self.assertRaises(ValueError):
            respaldo.restaurar(copia, self.destino, self.clave)
        self.assertFalse(self.destino.exists())
        self.destino.mkdir()
        with self.assertRaisesRegex(ValueError, "nuevo"):
            respaldo.restaurar(copia, self.destino, self.clave)

    def test_retencion_y_fallo(self):
        a, _ = self.copiar()
        ajena = self.copias / "ajena.odin"
        ajena.write_text("ignorar")
        otra = self.raiz / "otra.key"
        respaldo.inicializar(otra)
        serie, _ = respaldo.crear(self.base, self.copias, otra)
        b, _ = self.copiar()
        c, _ = self.copiar(2)
        self.assertFalse(a.exists())
        with patch.object(respaldo, "conciliar", side_effect=ValueError("prueba")):
            with self.assertRaises(ValueError):
                self.copiar(1)
        self.assertEqual(set(self.copias.iterdir()), {b, c, ajena, serie})
        with self.assertRaises(ValueError):
            self.copiar(0)

    def test_demo_activada_sin_base(self):
        with closing(gestion.conectar()) as con, con:
            con.execute("INSERT INTO proyectos VALUES(0,1,0,'{}')")
        with self.assertRaisesRegex(ValueError, "demo activada"):
            self.copiar()
        self.assertFalse(self.base.exists())
        self.assertFalse(list(self.copias.iterdir()))

    def test_ref_grail_incompleta_no_rota(self):
        copia, _ = self.copiar()
        with closing(gestion.conectar()) as con, con:
            con.execute("UPDATE memoria_obra SET observacion='sin-grafo'")
        with self.assertRaisesRegex(ValueError, "proyecto GRAIL"):
            self.copiar(1)
        self.assertEqual(list(self.copias.iterdir()), [copia])

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_restauracion_grail(self):
        import proyector
        import servicio
        t = test_decisiones.Decisiones()
        t.setUp()
        self.addCleanup(t.doCleanups)
        self.base = t.api.__self__.db
        t.aprobar()
        t.cerrar(t.acta())
        with patch.object(servicio, "DB", str(self.base)):
            t.api("demo", {})
            raiz = self.base.parent / ".grail"
            with closing(sqlite3.connect(self.base)) as con:
                asyncio.run(proyector.procesar(con, raiz / self.base.name))
            with closing(gestion.conectar()) as con:
                carpeta = raiz / Path(gestion.ruta_gestion()).name
                asyncio.run(grail_obras.proyectar(con, carpeta, 1))
                consulta = "SELECT id,obra,tipo,resumen,contenido,observacion FROM memoria_obra ORDER BY id"
                antes = [tuple(r) for r in con.execute(consulta)]
                obra = con.execute("SELECT contenido FROM proyectos WHERE id=1").fetchone()[0]
                proyecto = carpeta / con.execute("SELECT proyecto FROM memoria_obra LIMIT 1").fetchone()[0]
            (proyecto / ".env").write_text("prueba")  # Archivo ajeno al proyecto.
            copia, inventario = self.copiar()
            self.assertEqual(inventario["obras"], 1)
            self.assertEqual(inventario["decision"], 1)
            self.assertEqual(inventario["control"], 1)
            self.assertGreater(inventario["acta"], 0)
            self.assertEqual(inventario["cartera"]["verificadas"], len(antes))
            self.assertEqual(inventario["demo"]["verificadas"], 1)
            (proyecto / ".escribiendo").touch()
            with self.assertRaisesRegex(ValueError, "escribiendo"):
                self.copiar()
            # El origen deja de estar disponible antes de restaurar.
            for ruta in (self.base, Path(gestion.ruta_gestion()), raiz):
                ruta.rename(ruta.with_name(ruta.name + ".apartada"))
            nueva, despues = respaldo.restaurar(copia, self.destino, self.clave)
            self.assertEqual(despues, inventario)
            self.assertFalse(list(self.destino.rglob(".env")))
            self.assertEqual(respaldo.conciliar(self.destino), inventario)
            with patch.dict(os.environ, OBRA_DB=str(nueva)), closing(gestion.conectar()) as con:
                self.assertEqual(con.execute("SELECT contenido FROM proyectos WHERE id=1").fetchone()[0], obra)
                self.assertEqual([tuple(r) for r in con.execute(consulta)], antes)
                t.api("entrar", t.api.__self__.alta)
                self.assertTrue(t.ver()["tareas"][0]["cierre"]["verificada"])
            print("C2 · Recuperación comprobada", despues)
