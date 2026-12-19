from contextlib import closing
import unittest

import agentes_obra
import gestion
import grail_obras
import muestras_obra
import test_gestion
import seguimiento
from test_semanal import CORTES


class Muestras(unittest.TestCase):
    def setUp(self):
        t = test_gestion.Gestion()
        t.setUp()
        self.addCleanup(t.doCleanups)
        self.api=t.api
        self.oid=self.api("semanal",dict(accion="crear",escenario="recuperacion"))["id"]
        self.base=dict(id=self.oid,partida="EST",revision=1)
        self.medida=dict(tipo="refuerzo",aprobada=True,costo_previsto=21000000,
                         recomendacion="Reforzar equipo reservado")
        self.promesa=dict(meta="2030-02-03",responsable="Jefatura",evidencia="Solicitud 41",
                          decision=self.medida)

    def cargar(self,n):
        datos=dict(accion="cargar",id=self.oid,revision=n,semana=n,
                   csv=(CORTES/f"recuperacion-{n:02}.example.csv").read_text())
        self.api("semanal",datos)
        self.api("semanal",datos,409 if n<4 else 422)
        self.base["revision"]=n+1

    def ver(self):
        return self.api("agentes",dict(self.base,accion="ver"))

    def escribir(self,accion,code=200,**datos):
        return self.api("agentes",dict(self.base,accion=accion,cursor=self.ver()["cursor"],**datos),code)

    def test_cierre_verificado_y_aislado(self):
        self.escribir("promesa",422,**self.promesa)
        self.cargar(1)
        self.escribir("promesa",422,**dict(self.promesa,decision=dict(self.medida,aprobada=False)))
        v=self.escribir("promesa",**self.promesa)
        pid=v["abierta"]["id"]
        self.escribir("promesa",422,**self.promesa)
        cierre=dict(promesa=pid,fecha="2030-02-03",ejecutada=True,estado="cumplida",evidencia="Acta 42")
        self.escribir("resultado",422,**dict(cierre,estado="incumplida"))
        for i in range(2,5):
            self.cargar(i)
            self.assertEqual(self.ver()["muestras"]["exclusiones"],{"pendiente_de_acta":1})
        self.escribir("resultado",422,**dict(cierre,ejecutada=None))
        self.escribir("resultado",422,**dict(cierre,fecha="2030-01-13"))
        final=self.escribir("resultado",**cierre)["muestras"]
        self.escribir("resultado",422,**cierre)
        self.assertTrue(final["sintetico"])
        self.assertEqual(len(final["muestras"]),1)
        m=final["muestras"][0]
        self.assertEqual(m["variables"],v["abierta"]["datos"]["variables"])
        self.assertEqual((m["corte"],m["corte_cierre"]),("2030-01-13","2030-02-03"))
        self.assertEqual((m["costo_real"],m["decision"]["costo_base"]),(20650000,20000000))
        self.assertEqual(m["decision"]["recomendacion"],self.medida["recomendacion"])
        self.assertTrue(m["ejecutada"] and m["cumplida"])
        self.assertEqual(m["evidencia"],"Acta 42")
        self.assertIsNone(self.ver()["indice"]["indice"])
        oid=self.api("obra",dict(accion="guardar",obra=test_gestion.proyecto()))["id"]
        with closing(gestion.conectar()) as con,con:
            self.assertFalse(muestras_obra.resumen(con,oid)["sintetico"])
            self.assertFalse(muestras_obra.resumen(con,oid)["muestras"])
            for key in ("promesa","resultado"):
                evento=con.execute("SELECT * FROM memoria_obra WHERE id=?",(m[key],)).fetchone()
                obs=grail_obras.observacion(evento)
                self.assertNotIn("reservado",obs["content"])
                self.assertNotIn("Acta 42",obs["content"])
            self.assertTrue(any(e["relationship_type"]=="VERIFICA" for e in obs["relationships"]))
            agentes_obra.registrar(con,self.oid,5,"EST","Prueba","resultado",dict(promesa=pid))
            duplicado=muestras_obra.resumen(con,self.oid)
            self.assertEqual(duplicado["muestras"],final["muestras"])
            self.assertEqual(duplicado["exclusiones"],{"duplicado_o_sin_promesa":1})

    def test_incumplimiento_y_sin_costo_final(self):
        self.cargar(1)
        v=self.escribir("promesa",**dict(self.promesa,meta="2030-01-19"))
        self.cargar(2)
        seguimiento.ciclo(self.oid,"2026-12-19")
        self.assertIn("vencida",self.ver()["seguimiento"]["casos"][0]["detalle"]["alertas"][0]["detalle"])
        cierre=dict(promesa=v["abierta"]["id"],fecha="2030-01-20",ejecutada=False,
                    estado="incumplida",evidencia="Inspección 43")
        self.escribir("resultado",422,**dict(cierre,fecha="2030-01-18"))
        m=self.escribir("resultado",**cierre)["muestras"]["muestras"][0]
        self.assertFalse(m["cumplida"] or m["ejecutada"])
        self.assertIsNone(m["costo_real"])

    def test_aprobacion_restringida_y_corte_operativo(self):
        obra=test_gestion.proyecto()
        oid=self.api("obra",dict(accion="guardar",obra=obra,corte="2030-01-10"))["id"]
        self.base=dict(id=oid,revision=1,partida="A")
        self.api("usuario",dict(usuario="editor",nombre="Editor",rol="editor",obras=[oid],
                                clave="una clave temporal",activa=True))
        self.api("entrar",dict(usuario="editor",clave="una clave temporal"))
        self.escribir("promesa",403,**self.promesa)
        v=self.escribir("promesa",meta="2030-01-12",responsable="Equipo",evidencia="Registro E1")
        obra["partidas"][0].update(avance=10,real=100,pendiente=0)
        self.api("obra",dict(id=oid,revision=1,accion="guardar",obra=obra,corte="2030-01-13"))
        self.base["revision"]=2
        fin=self.escribir("resultado",promesa=v["abierta"]["id"],estado="cumplida",
                         fecha="2030-01-12",evidencia="Acta E1")
        m=fin["muestras"]["muestras"][0]
        self.assertFalse(m["sintetico"])
        self.assertIsNone(m["decision"])
        self.assertIsNone(m["ejecutada"])
