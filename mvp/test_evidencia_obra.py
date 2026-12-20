import asyncio
import base64
from contextlib import closing
import importlib.util
import json
import unittest

import gestion
import grail_obras
import seguimiento
import test_agentes_obra


class Evidencia(unittest.TestCase):
    def setUp(self):
        self.t = test_agentes_obra.Agentes()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.escribir = self.t.escribir
        self.t.acta(8)
        self.v = self.t.acta(12)
        self.caso = self.v["conflictos"][0]
        self.pedir = dict(clave=self.caso["clave"],destinatario="Terreno",motivo="Adjuntar lista privada")
        self.resolver = dict(clave=self.caso["clave"],respaldo="Folio privado 34",motivo="Ocho firmas de ingreso")

    def corregir(self,n,code=200,**kw):
        texto = f"A. Terreno confirma {n} personas."
        archivo = dict(nombre="correccion.txt",base64=base64.b64encode(texto.encode()).decode())
        datos = dict(archivo=archivo,corte="2026-01-10",sustituye=self.caso["actual"])
        return self.escribir("acta",code,**dict(datos,**kw))

    def test_ciclo(self):
        seguimiento.ciclo(1)
        self.escribir("resolucion",422,**self.resolver)
        v = self.escribir("solicitud",**self.pedir)
        self.escribir("solicitud",422,**self.pedir)
        self.assertEqual(v["conflictos"][0]["estado"],"solicitada")
        self.assertEqual(len(v["alertas"]),1)
        self.escribir("resolucion",422,**dict(self.resolver,respaldo=""))
        v = self.escribir("resolucion",**self.resolver)
        self.assertFalse(v["alertas"])
        self.escribir("resolucion",422,**self.resolver)
        seguimiento.ciclo(1)
        gestion.preparar()
        v = self.t.ver()
        self.assertEqual(v["seguimiento"]["casos"][0]["estado"],"superado")
        historial = v["conflictos"][0]["historial"]
        self.assertEqual([h["tipo"] for h in historial],["solicitud","resolucion"])
        self.assertTrue(all(h["autor"]=="admin" and h["fecha"] for h in historial))
        self.assertEqual(historial[-1]["datos"]["solicitud"],historial[0]["id"])
        self.assertEqual(historial[-1]["respaldo"],self.resolver["respaldo"])
        v = self.escribir("promesa",meta="2026-01-15",responsable="Equipo",evidencia="Control de asistencia")
        self.assertEqual(v["abierta"]["datos"]["variables"][-1],0)
        v = self.corregir(10)
        self.assertEqual([c["estado"] for c in v["conflictos"]],["pendiente","sustituida"])
        self.assertEqual(v["conflictos"][1]["historial"],historial)
        self.assertEqual(len(v["alertas"]),1)
        self.assertIn("indica 10",v["alertas"][0]["detalle"])
        self.assertEqual(v["abierta"]["datos"]["variables"][-1],0)
        self.assertFalse(self.corregir(8,sustituye=v["cursor"])["alertas"])

    def test_aislamiento(self):
        self.corregir(10,422,corte="2026-01-11")
        self.corregir(10,422,sustituye=True)
        for destino in (dict(id=2),dict(partida="B")):
            v = self.t.ver(**destino)
            self.assertFalse(v["conflictos"])
            self.t.api("agentes",dict(self.t.base,**destino,accion="solicitud",cursor=v["cursor"],**self.pedir),422)
        self.escribir("solicitud",**self.pedir)
        self.t.api("agentes",dict(self.t.base,accion="resolucion",cursor=self.v["cursor"],**self.resolver),409)
        v = self.corregir(8)
        self.assertFalse(v["alertas"])
        self.escribir("resolucion",422,**self.resolver)
        self.corregir(7,422)
        self.assertEqual(len(self.t.acta(9)["alertas"]),2)

    def test_lector(self):
        lector = dict(usuario="visita",nombre="Visita",rol="lector",clave="un texto de prueba",activa=True,obras=[1])
        self.t.api("usuario",lector)
        self.t.api("entrar",lector)
        self.assertTrue(self.t.ver()["conflictos"])
        self.escribir("solicitud",403,**self.pedir)
        self.escribir("resolucion",403,**self.resolver)

    @unittest.skipUnless(importlib.util.find_spec("grail"),"Requiere graphgrail")
    def test_grafo(self):
        self.escribir("solicitud",**self.pedir)
        self.escribir("resolucion",**self.resolver)
        self.corregir(10)
        with closing(gestion.conectar()) as con:
            filas = con.execute("SELECT * FROM memoria_obra WHERE obra=1 ORDER BY id").fetchall()
            nodos = [grail_obras.observacion(r) for r in filas]
            self.assertEqual(json.dumps(nodos[-2]).count('"CITA"'),2)
            self.assertIn("RESUELVE",str(nodos[-2]))
            self.assertIn("SUSTITUYE",str(nodos[-1]))
            self.assertNotIn("privad",str(nodos))
            self.assertEqual(asyncio.run(grail_obras.proyectar(con,self.t.app.db.parent,1)),6)
        self.assertEqual(self.t.ver()["pendientes"],0)
