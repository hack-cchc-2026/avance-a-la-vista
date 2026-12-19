from contextlib import closing
import json
import unittest

import gestion
import seguimiento
import test_gestion
from test_semanal import CORTES


class Evolucion(unittest.TestCase):
    def setUp(self):
        self.t = test_gestion.Gestion()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.api = self.t.api

    def serie(self,oid,revision):
        return self.api("evolucion",dict(id=oid,revision=revision))["cortes"]

    def test_doce_cortes_en_un_dia(self):
        fuentes = set()
        for caso,final in (("recuperacion",11.70),("ruta",9.25),("margen",-2.26)):
            oid = self.api("semanal",dict(accion="crear",escenario=caso))["id"]
            for n in range(1,5):
                datos = dict(accion="cargar",id=oid,revision=n,semana=n,
                             csv=(CORTES/f"{caso}-{n:02}.example.csv").read_text())
                self.api("semanal",datos)
                self.api("semanal",datos,409 if n<4 else 422)
                seguimiento.ciclo(oid)
            cortes = self.serie(oid,5)
            self.assertEqual([x["revision"] for x in cortes],[2,3,4,5])
            self.assertEqual([x["fecha"] for x in cortes],["2030-01-13","2030-01-20","2030-01-27","2030-02-03"])
            self.assertNotIn("cambio",cortes[0])
            self.assertEqual(cortes[-1]["margen"],final)
            for c in cortes:
                self.assertNotIn("csv",c)
                self.assertEqual({f["partida"] for f in c["fuentes"]},{"","EST","ELE","SAN"})
                fuentes.update(f["id"] for f in c["fuentes"])
            if caso=="ruta":
                self.assertEqual(cortes[1]["cambio"]["entran"],["ELE"])
                self.assertEqual(cortes[1]["cambio"]["salen"],["EST"])
                self.assertEqual(cortes[1]["cambio"]["dias"],1)
            if caso=="margen":
                self.assertEqual(cortes[-1]["cambio"],dict(avance=14.48,costo=2700000,utilidad=-2700000,
                                                           margen=-5.09,dias=0,entran=["ELE"],salen=[]))
        self.assertEqual(len(fuentes),48)
        diarios = self.api("ejecutivo",{})["diarios"]
        self.assertEqual(len(diarios),1)
        self.assertEqual(len(diarios[0]["obras"]),3)

    def test_compatibilidad(self):
        oid = self.api("semanal",dict(accion="crear",escenario="ruta"))["id"]
        self.api("semanal",dict(accion="cargar",id=oid,revision=1,semana=1,
                                 csv=(CORTES/"ruta-01.example.csv").read_text()))
        actual = self.serie(oid,2)
        with closing(gestion.conectar()) as con,con:
            h = json.loads(con.execute("SELECT historial FROM ensayos_semana").fetchone()[0])
            del h[0]["revision"]
            con.execute("UPDATE ensayos_semana SET historial=?",(json.dumps(h),))
        gestion.preparar()
        self.assertEqual(actual,self.serie(oid,2))
        self.api("obra",dict(id=oid,revision=2,accion="guardar",obra=self.api()["obras"][0],corte="2030-03-01"),422)
        self.assertEqual(actual,self.serie(oid,2))

    def test_ficha_y_aislamiento(self):
        base = dict(accion="guardar",obra=test_gestion.proyecto())
        oid = self.api("obra",base)["id"]
        self.assertEqual(self.serie(oid,1),[])
        b = dict(base,id=oid,revision=1,corte="2030-01-15")
        self.api("obra",b)
        for fecha in ("2030-01-15","2030-01-14","2030-01-01","sin fecha","2030-02-31"):
            self.api("obra",dict(b,revision=2,corte=fecha),422)
        self.api("obra",dict(b,revision=2,corte="2030-01-16",obra=dict(base["obra"],contrato=0)))
        self.assertIsNone(self.serie(oid,3)[1]["cambio"]["margen"])
        self.api("evolucion",dict(id=oid,revision=2),409)
        otro=self.api("obra",base)["id"]
        u=dict(nombre="Visita",usuario="visita",clave="pruebas lector",rol="lector",activa=True,obras=[oid])
        self.api("usuario",u)
        self.api("entrar",u)
        self.assertEqual(len(self.serie(oid,3)),2)
        self.api("evolucion",dict(id=otro,revision=1),403)
        self.api("obra",dict(b,revision=3,corte="2030-01-17"),403)
        self.api("entrar",self.t.alta)
        self.api("obra",dict(id=oid,revision=3,accion="archivar"))
        self.api("evolucion",dict(id=oid,revision=4),409)
        self.api("salir",{})
        self.api("evolucion",dict(id=oid,revision=4),401)
