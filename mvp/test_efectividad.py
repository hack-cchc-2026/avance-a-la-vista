import unittest

from efectividad import comparar

PARTIDA = dict(codigo="A",cantidad=100,unidad="m2")


def muestra(i,**kw):
    datos = dict(obra=1,partida="A",sintetico=True,promesa=i,resultado=i+100,
                 revision=2,corte="2026-01-10",fecha="2026-01-14",cantidad=100,unidad="m2",
                 costo_real=130,ejecutada=True,cumplida=True,evidencia="Acta 1",
                 decision=dict(tipo="refuerzo",recomendacion="Ampliar equipo",fin_base="2026-01-19",
                               fin_previsto="2026-01-15",costo_base=100,costo_previsto=120))
    return dict(datos,**kw)


def informe(*filas):
    return comparar(dict(obra=1,sintetico=True,muestras=filas),PARTIDA)


class Efectividad(unittest.TestCase):
    def test_desvios(self):
        grupo=informe(muestra(1))["grupos"][0]
        x=grupo["casos"][0]
        self.assertEqual((x["dias_vs_base"],x["dias_vs_prevision"]),(-5,-1))
        self.assertEqual((x["costo_vs_base"],x["costo_vs_prevision"]),(30,10))
        self.assertIsNone(grupo["tasa"])
        self.assertIsNone(grupo["mediana_desvio"])

    def test_aislamiento(self):
        r=informe(muestra(1,obra=2),muestra(1,sintetico=False),muestra(1,partida="B"),
                  muestra(1),muestra(2,ejecutada=False),muestra(3,cantidad=120),
                  muestra(4,unidad="un"),muestra(5,evidencia=""),muestra(6,decision=None))
        self.assertEqual(r["cierres"],6)
        self.assertEqual(r["grupos"][0]["n"],1)
        self.assertEqual(sum(r["excluidas"].values()),5)

    def test_verificacion_sin_aceptacion(self):
        r=informe(*(muestra(i) for i in range(4)),muestra(5,cumplida=False,costo_real=None))
        g=r["grupos"][0]
        self.assertEqual(g["tasa"],80)
        self.assertIsNone(g["mediana_desvio"])
        self.assertIsNone(g["casos"][0]["dias_vs_base"])
        self.assertIsNone(g["casos"][0]["costo_vs_prevision"])
        self.assertEqual(informe(*(muestra(i) for i in range(5)))["grupos"][0]["mediana_desvio"],10)

    def test_conflicto_de_identidad(self):
        for duplicado in (muestra(1,resultado=200),muestra(2,resultado=101)):
            self.assertFalse(informe(muestra(1),duplicado)["grupos"])
        self.assertFalse(informe()["grupos"])


class CicloSemanal(unittest.TestCase):
    def test_refuerzo_con_acta(self):
        from pathlib import Path
        import test_gestion
        t=test_gestion.Gestion()
        t.setUp()
        self.addCleanup(t.doCleanups)
        api=t.api
        oid=api("semanal",dict(accion="crear",escenario="recuperacion"))["id"]
        def cargar(n):
            archivo=Path(__file__).resolve().parents[1]/"pruebas"/"cortes-semanales"/f"recuperacion-{n:02}.example.csv"
            api("semanal",dict(id=oid,accion="cargar",semana=n,revision=n,csv=archivo.read_text(encoding="utf-8")))
        cargar(1)
        b=dict(id=oid,partida="EST",revision=2,accion="ver")
        decision=dict(tipo="refuerzo",aprobada=True,recomendacion="Reforzar la cuadrilla",costo_previsto=20600000)
        abierta=api("agentes",dict(b,accion="promesa",cursor=api("agentes",b)["cursor"],
            responsable="Jefatura",meta="2026-02-03",evidencia="Acta inicial",decision=decision))
        self.assertFalse(abierta["intervenciones"]["grupos"])
        for n in (2,3,4):
            cargar(n)
        b["revision"]=5
        v=api("agentes",b)
        self.assertFalse(v["intervenciones"]["grupos"])
        cierre=api("agentes",dict(b,accion="resultado",promesa=abierta["abierta"]["id"],
            cursor=v["cursor"],ejecutada=True,estado="cumplida",fecha="2026-02-03",evidencia="Acta final"))
        h=cierre["intervenciones"]
        self.assertTrue(h["sintetico"])
        x=h["grupos"][0]["casos"][0]
        self.assertEqual((x["dias_vs_base"],x["dias_vs_prevision"]),(-4,0))
        self.assertEqual((x["costo_vs_base"],x["costo_vs_prevision"]),(650000,50000))
        self.assertFalse(api("agentes",dict(b,partida="ELE"))["intervenciones"]["grupos"])
