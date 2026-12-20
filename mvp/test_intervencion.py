from contextlib import closing
import unittest
from unittest.mock import patch

import gestion
import test_gestion
from test_semanal import CORTES


class Intervencion(unittest.TestCase):
    def setUp(self):
        t = test_gestion.Gestion()
        t.setUp()
        self.addCleanup(t.doCleanups)
        self.api = t.api

    def ficha(self):
        return self.api("ejecutivo",{})["obras"][0]

    def solicitud(self):
        o = self.ficha()
        a = o["principal"]
        return dict(id=o["id"],revision=o["revision"],partida=a["partida"],fuente=a["fuente"],
                    caso=a["caso"],reducir=7,pendiente=8019000)

    def ensayo(self,escenario="ruta",n=2):
        oid = self.api("semanal",dict(accion="crear",escenario=escenario))["id"]
        for i in range(1,n+1):
            self.api("semanal",dict(id=oid,revision=i,semana=i,accion="cargar",
                     csv=(CORTES/f"{escenario}-{i:02}.example.csv").read_text()))
        return self.solicitud()

    def test_intervencion_sin_escrituras(self):
        b = self.ensayo()
        self.assertEqual(b["partida"],"ELE")
        self.assertIsNotNone(b["caso"])
        x = self.ficha()["impacto"]
        self.assertEqual((x["utilidad"],x["dias"],x["venta"]),(-500000,1,0))
        with closing(gestion.conectar()) as con, patch("gateway.solicitar") as flash:
            antes = list(con.iterdump())
            r = self.api("simular",b)
            self.assertEqual(r,self.api("simular",b))
            self.assertEqual(antes,list(con.iterdump()))
            flash.assert_not_called()
        self.assertEqual((r["dias"],r["utilidad"],r["nuevas"]),(-5,-300000,["EST"]))
        self.assertEqual((r["entrega"],r["atraso"],r["proyeccion"]),("2026-02-07",0,5750000))

    def test_empate_y_sin_cortes(self):
        obra = test_gestion.proyecto()
        obra["partidas"][0]["pendiente"] = 110
        self.api("obra",dict(accion="guardar",obra=obra))
        self.assertIsNone(self.ficha()["impacto"])
        r = self.api("simular",dict(self.solicitud(),reducir=1,pendiente=120))
        self.assertEqual((r["dias"],r["utilidad"]),(0,-10))

    def test_limites_y_obsolescencia(self):
        b = self.ensayo()
        for cambio in (dict(reducir=19),dict(reducir=True),dict(pendiente=-1),
                       dict(reducir=0,pendiente=7719000),dict(partida="ZZ")):
            self.api("simular",dict(b,**cambio),422)
        for k in ("revision","caso","fuente"):
            self.api("simular",dict(b,**{k:999}),409)
        self.api("agentes",dict(id=b["id"],revision=b["revision"],partida="ELE",
                 accion="cerrar",cursor=b["fuente"],caso=b["caso"],evidencia="Revisión de terreno"))
        self.api("simular",b,409)

    def test_lectura_y_aislamiento(self):
        b = self.ensayo()
        u = dict(nombre="Visita",usuario="visita",clave="pruebas lector",rol="lector",activa=True,obras=[b["id"]])
        self.api("usuario",u)
        self.api("entrar",u)
        self.assertEqual(self.api("simular",b)["dias"],-5)
        self.api("simular",dict(b,id=2),403)
        self.api("salir",{})
        self.api("simular",b,401)

    def test_terminada(self):
        b = self.ensayo("margen",4)
        self.assertFalse(self.ficha()["principal"]["alternativa"]["saldo"])
        self.api("simular",b,422)
        self.assertEqual(self.ficha()["impacto"]["utilidad"],-2700000)

    def test_cambio_de_meta_y_edicion_posterior(self):
        obra = dict(test_gestion.proyecto(),termino="2026-01-12")
        self.api("obra",dict(accion="guardar",obra=obra,corte="2026-01-10"))
        self.assertIsNone(self.ficha()["impacto"])
        self.api("obra",dict(accion="guardar",id=1,revision=1,corte="2026-01-11",
                 obra=dict(obra,termino="2026-01-20",contrato=600)))
        self.api("obra",dict(accion="guardar",id=1,revision=2,obra=obra))
        o = self.ficha()
        x = o["impacto"]
        self.assertEqual((o["revision"],o["tendencia"]["revision"]),(3,2))
        self.assertEqual((x["antes"]["atraso"],x["despues"]["atraso"],x["dias"]),(3,0,0))
        self.assertEqual((x["venta"],x["utilidad"],x["costo"]),(200,200,0))
