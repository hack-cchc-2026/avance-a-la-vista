import asyncio
import base64
from contextlib import closing
import importlib.util
import unittest

import gestion
import grail_obras
import seguimiento
import test_intervencion
from test_semanal import CORTES


class Decisiones(unittest.TestCase):
    def setUp(self):
        self.t = test_intervencion.Intervencion()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.api = self.t.api
        self.b = dict(self.t.ensayo(),responsable="Jefatura privada",meta=45,fecha="2030-01-27",aprobar=True)
        self.ctx = dict(id=1,revision=3,partida="ELE")

    def aprobar(self):
        self.id = self.api("decision",self.b)["tarea"]
        return self.id

    def ver(self,**kw):
        return self.api("agentes",dict(self.ctx,accion="ver",**kw))

    def acta(self,n=46,costo=5888000,fecha="2030-01-27",**kw):
        texto = f"ELE. Avance validado {n} un.\nELE. Costo real {costo} CLP."
        archivo = dict(nombre="control.txt",base64=base64.b64encode(texto.encode()).decode())
        return self.api("agentes",dict(self.ctx,accion="acta",cursor=self.ver()["cursor"],
                        corte=fecha,archivo=archivo,**kw))["cursor"]

    def cerrar(self,acta,code=200):
        return self.api("agentes",dict(self.ctx,accion="control",decision=self.id,acta=acta,
                        cursor=self.ver()["cursor"],estado="cumplida"),code)

    def test_aprobacion_unica(self):
        for cambio in (dict(meta=38),dict(meta=101),dict(aprobar=False),dict(fecha="2030-01-19")):
            self.api("decision",dict(self.b,**cambio),422)
        self.api("decision",dict(self.b,fuente=999),409)
        antes = self.api()["obras"][0]
        self.assertEqual(self.aprobar(),self.aprobar())
        self.api("decision",dict(self.b,pendiente=4000),409)
        self.api("decision",dict(self.b,fuente=self.id),409)
        self.assertEqual(self.api()["obras"][0],antes)
        seguimiento.ciclo(1)
        gestion.preparar()
        tareas = self.t.ficha()["tareas"]
        self.assertEqual(len(tareas),1)
        self.assertEqual(tareas[0]["decision"]["datos"]["costo"],300000)
        self.assertIn("Acta pendiente",str(self.ver()["alertas"]))
        self.assertFalse(self.ver(partida="EST")["tareas"])
        self.cerrar(self.b["fuente"],422)
        self.cerrar(self.acta(fecha="2030-01-19"),422)

    def test_acta_semanal(self):
        self.aprobar()
        self.api("semanal",dict(id=1,revision=3,semana=3,accion="cargar",
                 csv=(CORTES/"ruta-03.example.csv").read_text()))
        self.ctx["revision"] = 4
        acta = self.ver()["tareas"][0]["actas"][0]["acta"]
        v = self.cerrar(acta)
        self.assertNotIn("Tarea #",str(v["alertas"]))
        cierre = self.t.ficha()["tareas"][0]["cierre"]
        self.assertEqual(cierre["autor"],"admin")
        self.assertEqual(cierre["datos"]["estado"],"cumplida")
        self.assertEqual(cierre["datos"]["avance"],46)
        self.cerrar(acta,422)

    def test_rectificacion(self):
        self.aprobar()
        a = self.acta()
        self.cerrar(a)
        for kw in (dict(n=41),dict(costo=12750001)):
            a = self.acta(sustituye=a,**kw)
            self.assertTrue(self.ver()["tareas"][0]["corregida"])
            cierre = self.cerrar(a)["tareas"][0]["cierre"]
            self.assertEqual(cierre["datos"]["estado"],"incumplida")
        self.assertEqual(len(self.t.ficha()["tareas"]),1)

    def test_conflicto_y_plazo(self):
        self.aprobar()
        a = self.acta()
        b = self.acta(42)
        self.cerrar(a,422)
        self.cerrar(b,422)
        cierre = self.cerrar(self.acta(fecha="2030-01-28"))["tareas"][0]["cierre"]
        self.assertEqual(cierre["datos"]["estado"],"incumplida")
        self.assertEqual(cierre["datos"]["dias"],1)

    def test_permisos(self):
        self.aprobar()
        a = self.acta()
        for rol in ("editor","lector"):
            u = dict(nombre="Visita",usuario=rol,clave="pruebas de roles",rol=rol,activa=True,obras=[1])
            self.api("usuario",u)
        self.api("entrar",u)
        self.api("decision",self.b,403)
        self.cerrar(a,403)
        self.api("agentes",dict(self.ctx,id=2,accion="ver"),403)
        self.api("entrar",dict(u,usuario="editor"))
        self.api("decision",self.b,403)
        self.assertEqual(self.cerrar(a)["tareas"][0]["cierre"]["autor"],"editor")

    @unittest.skipUnless(importlib.util.find_spec("grail"),"Requiere graphgrail")
    def test_grail(self):
        self.aprobar()
        self.cerrar(self.acta())
        with closing(gestion.conectar()) as con:
            filas = con.execute("SELECT * FROM memoria_obra WHERE tipo IN ('decision','control') ORDER BY id")
            grafo = [grail_obras.observacion(r) for r in filas]
            self.assertNotIn("privada",str(grafo))
            self.assertIn("APRUEBA_INTERVENCION",str(grafo[0]))
            self.assertIn("VERIFICA",str(grafo[1]))
            self.assertIn("CITA",str(grafo[1]))
            raiz = self.api.__self__.db.parent
            asyncio.run(grail_obras.proyectar(con,raiz,1))
        tarea = self.t.ficha()["tareas"][0]
        self.assertTrue(tarea["decision"]["verificada"] and tarea["cierre"]["verificada"])
