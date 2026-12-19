from contextlib import closing
import unittest

import evolucion
import gestion
import seguimiento
import test_gestion
from test_semanal import CORTES


class Tendencias(unittest.TestCase):
    def setUp(self):
        self.t = test_gestion.Gestion()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.api = self.t.api

    def serie(self,oid,revision):
        cortes = self.api("evolucion",dict(id=oid,revision=revision))["cortes"]
        return [c["analisis"] for c in cortes]

    def cargar(self,caso):
        oid = self.api("semanal",dict(accion="crear",escenario=caso))["id"]
        for n in range(1,5):
            b = dict(accion="cargar",id=oid,revision=n,semana=n,
                     csv=(CORTES/f"{caso}-{n:02}.example.csv").read_text())
            self.api("semanal",b)
        return oid

    def alerta(self,analisis,tipo):
        return next(a for a in analisis["alertas"] if a["tipo"]==tipo)

    def test_margen(self):
        oid = self.cargar("margen")
        serie = self.serie(oid,5)
        self.assertFalse(serie[0]["alertas"])
        self.assertTrue(serie[0]["faltantes"])
        a = self.alerta(serie[3],"margen")
        self.assertEqual((a["base"],a["antes"],a["despues"]),(12.36,2.83,-2.26))
        self.assertEqual(a["seguidos"],3)
        self.assertEqual(a["estado"],"deterioro")
        self.assertIn("negativa",a["motivo"])
        self.assertEqual((a["inicio"],serie[3]["desde"],serie[3]["fecha"]),
                         ("2030-01-13","2030-01-27","2030-02-03"))
        self.assertEqual(self.api("ejecutivo",{})["obras"][0]["tendencia"],serie[-1])

    def test_plazo_y_ruta(self):
        recuperacion = self.serie(self.cargar("recuperacion"),5)
        ruta = self.serie(self.cargar("ruta"),5)
        p = self.alerta(recuperacion[1],"plazo")
        self.assertEqual((p["antes"],p["despues"],p["estado"]),(4,2,"mejora"))
        p = self.alerta(recuperacion[2],"plazo")
        self.assertEqual((p["titulo"],p["despues"],p["seguidos"]),("Plazo recuperado",0,2))
        self.assertFalse(any(a["tipo"]=="plazo" for a in recuperacion[3]["alertas"]))
        self.assertEqual(self.alerta(recuperacion[3],"margen")["seguidos"],1)
        self.assertEqual(self.alerta(ruta[2],"plazo")["estado"],"deterioro")
        cambio = self.alerta(ruta[1],"ruta")
        self.assertEqual((cambio["antes"],cambio["despues"]),(["EST"],["ELE"]))

    def test_prorroga_y_margen_sin_base(self):
        obra = dict(test_gestion.proyecto(),termino="2030-01-12")
        oid = self.api("obra",dict(accion="guardar",obra=obra,corte="2030-01-10"))["id"]
        b = dict(accion="guardar",id=oid,revision=1,corte="2030-01-11",
                 obra=dict(obra,termino="2030-01-20",contrato=0))
        self.api("obra",b)
        r = self.serie(oid,2)[-1]
        self.assertEqual([a["tipo"] for a in r["alertas"]],["contrato"])
        self.assertIn("venta neta",r["faltantes"][0])
        self.api("obra",dict(b,revision=2,corte="2030-01-12",obra=obra))
        self.api("obra",dict(b,revision=3,corte="2030-01-13",obra=obra))
        r = self.serie(oid,4)[-1]
        self.assertEqual((r["faltantes"],r["alertas"]),([],[]))

    def test_reinicio_reintento_y_reconstruccion(self):
        oid = self.cargar("ruta")
        def recuento():
            with closing(gestion.conectar()) as con:
                return tuple(con.execute("SELECT count(*) FROM "+t).fetchone()[0]
                             for t in ("analisis_cortes","casos","memoria_obra"))
        antes = recuento()
        self.assertEqual(antes[0],4)
        original = self.serie(oid,5)
        for _ in range(2):
            gestion.preparar()
            seguimiento.ciclo(oid)
            with closing(gestion.conectar()) as con,con:
                evolucion.analizar(con,oid)
            self.assertEqual(original,self.serie(oid,5))
            self.assertEqual(antes,recuento())
        with closing(gestion.conectar()) as con,con:
            con.execute("DROP TABLE analisis_cortes")
        gestion.preparar()
        self.assertEqual(original,self.serie(oid,5))
        self.assertEqual(antes,recuento())

    def test_alcance(self):
        primero = self.cargar("margen")
        segundo = self.cargar("ruta")
        cuenta = dict(nombre="Lector",usuario="visita",clave="solo para prueba",rol="lector",
                      activa=True,obras=[primero])
        self.api("usuario",cuenta)
        self.api("entrar",cuenta)
        obras = self.api("ejecutivo",{})["obras"]
        self.assertEqual([o["id"] for o in obras],[primero])
        self.assertEqual(obras[0]["tendencia"],self.serie(primero,5)[-1])
        self.api("evolucion",dict(id=segundo,revision=5),403)
