from contextlib import closing
from datetime import date,timedelta
import json
import unittest
from unittest.mock import patch

import gestion
import seguimiento
import test_ejecutivo


class MemoriaEjecutiva(unittest.TestCase):
    def setUp(self):
        self.base = test_ejecutivo.Ejecutivo()
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)
        self.api = self.base.api
        self.hoy = date.today()
        self.consulta = dict(pregunta="¿Qué obras tienen sobrecostos?")

    def test_seguimiento_y_limite(self):
        r = self.api("ejecutivo",self.consulta)
        turno = r["historial"][0]
        self.assertEqual(turno["obra"],2)
        self.assertEqual(self.api("ejecutivo",{})["historial"],[turno])
        self.api("ejecutivo",dict(continuar=True,**self.consulta),422)
        r = self.api("ejecutivo",dict(pregunta="¿Y sus plazos?",continuar=turno["id"]))
        self.assertEqual([o["id"] for o in r["obras"]],[2])
        self.assertEqual(r["foco"],"Plazos y promesas")
        self.assertIsNone(r["prioridad"])
        self.assertEqual(r["historial"][0]["origen"],turno["id"])
        for i in range(20):
            r=self.api("ejecutivo",self.consulta)
        self.assertEqual(len(r["historial"]),20)
        self.api("ejecutivo",dict(continuar=turno["id"],**self.consulta),409)
        self.api("ejecutivo",dict(borrar=1),422)
        self.assertEqual(self.api("ejecutivo",dict(borrar=True))["historial"],[])

    def test_privacidad(self):
        admin=self.api("ejecutivo",self.consulta)["historial"][0]
        u=dict(nombre="Visita",usuario="visita",clave="pruebas lector",rol="lector",activa=True,obras=[2])
        self.api("usuario",u)
        self.api("entrar",u)
        self.assertFalse(self.api("ejecutivo",{})["historial"])
        self.api("ejecutivo",dict(continuar=admin["id"],**self.consulta),409)
        turno=self.api("ejecutivo",dict(pregunta="¿Costos de la clínica?"))["historial"][0]
        self.api("entrar",self.base.t.alta)
        self.assertEqual(self.api("ejecutivo",{})["historial"],[admin])
        self.api("usuario",dict(u,id=2,revision=1,obras=[1]))
        self.api("entrar",u)
        r=self.api("ejecutivo",{})
        self.assertNotIn("Clínica",json.dumps(r,ensure_ascii=False))
        self.assertFalse(r["historial"])
        self.api("ejecutivo",dict(continuar=turno["id"],**self.consulta),409)

    def test_cortes(self):
        ayer = str(self.hoy-timedelta(days=1))
        with patch("gateway.solicitar") as flash:
            for oid in (1,2):
                seguimiento.ciclo(oid,ayer)
                seguimiento.ciclo(oid)
                seguimiento.ciclo(oid)
            flash.assert_not_called()
        informe=self.api("ejecutivo",{})
        self.assertEqual(len(informe["diarios"]),2)
        self.assertEqual(informe["diarios"][0]["pendientes"],2)
        a=informe["obras"][0]["principal"]
        self.api("agentes",dict(self.base.ctx,accion="cerrar",cursor=a["fuente"],
                                caso=a["caso"],evidencia="Acta de revisión de la obra"))
        seguimiento.ciclo(1)
        dias=self.api("ejecutivo",{})["diarios"]
        self.assertEqual([d["pendientes"] for d in dias],[1,2])
        fila=next(o for o in dias[0]["obras"] if o["id"]==1)
        self.assertEqual(fila["cambio"]["alertas"],-1)
        self.api("obra",dict(accion="archivar",id=2,revision=1))
        self.assertTrue(all([o["id"] for o in d["obras"]]==[1] for d in self.api("ejecutivo",{})["diarios"]))

    def test_ventana(self):
        for edad in (31,30,29,0):
            seguimiento.ciclo(1,str(self.hoy-timedelta(days=edad)))
        with closing(gestion.conectar()) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM cortes_ejecutivos").fetchone()[0],2)
        self.assertEqual(len(self.api("ejecutivo",{})["diarios"]),2)
