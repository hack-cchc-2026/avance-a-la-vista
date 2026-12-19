from pathlib import Path
import unittest

import test_gestion
import seguimiento


CORTES = Path(__file__).resolve().parents[1]/"pruebas"/"cortes-semanales"


class Semanal(unittest.TestCase):
    def setUp(self):
        t = test_gestion.Gestion()
        t.setUp()
        self.addCleanup(t.doCleanups)
        self.api = t.api

    def crear(self,caso):
        return self.api("semanal",dict(accion="crear",escenario=caso))["id"]

    def historial(self,i):
        return self.api("semanal",dict(accion="ver",id=i))["historial"]

    def test_alternativas(self):
        for caso,atrasos,utilidad in [("recuperacion",[4,2,0,0],6200000),
                                      ("ruta",[4,5,10,10],4900000),
                                      ("margen",[4,0,0,0],-1200000)]:
            i = self.crear(caso)
            for n in range(1,5):
                texto = (CORTES/f"{caso}-{n:02}.example.csv").read_text(encoding="utf-8")
                self.api("semanal",dict(accion="cargar",id=i,revision=n,semana=n,csv=texto))
                h = self.historial(i)[-1]
                self.assertEqual(h["atraso"],atrasos[n-1])
                self.assertGreaterEqual(len({a["partida"] for a in h["alertas"]}),2)
                if n==1:
                    self.assertEqual({a["rol"] for a in h["alertas"]},
                                     {"direccion","administracion","terreno","bodega"})
                seguimiento.ciclo(i)
                self.assertEqual(set(self.api()["obras"][0]["abiertos"]),{a["partida"] for a in h["alertas"]})
            self.assertEqual(h["utilidad"],utilidad)
            if caso=="ruta":
                self.assertEqual(h["criticas"],["ELE"])
                self.assertFalse(any(a["rol"]=="bodega" for a in h["alertas"]))
            v=self.api("agentes",dict(accion="ver",id=i,revision=5,partida="EST"))
            self.assertEqual(sum(r["tipo"]=="acta" for r in v["registros"]),4)
            self.api("semanal",dict(accion="cargar",id=i,revision=5,semana=5),422)
        self.assertEqual(len(self.api()["obras"]),3)

    def test_archivo_y_rechazos(self):
        i = self.crear("ruta")
        b = dict(accion="cargar",id=i,revision=1,semana=1)
        self.api("semanal",b,422)
        self.assertEqual(self.historial(i),[])
        self.assertFalse(self.api()["demo"])
        texto = (CORTES/"ruta-01.example.csv").read_text(encoding="utf-8")
        for t in ("",texto.replace("ruta","margen"),texto.replace("01-13","01-20"),
                  texto.replace("SAN","EST"),texto.replace("SAN;33","SAN;110")):
            self.api("semanal",dict(b,csv=t),422)
            self.assertEqual(self.historial(i),[])
        self.api("semanal",dict(b,csv=texto.replace("pendiente\n","confirmado\n")))
        self.assertFalse(any(a["rol"]=="bodega" for a in self.historial(i)[0]["alertas"]))
        self.api("semanal",b,409)
        self.assertEqual(len(self.historial(i)),1)
        normal=self.api("obra",dict(accion="guardar",obra=test_gestion.proyecto()))["id"]
        self.api("semanal",dict(b,id=normal),409)
