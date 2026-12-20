from contextlib import closing
import unittest

import gestion
import grail_obras
import test_muestras_obra
import validacion_plazo as vp


class Validacion(unittest.TestCase):
    def test_pronostico_inmutable(self):
        t = test_muestras_obra.Muestras()
        t.setUp()
        self.addCleanup(t.doCleanups)
        t.escribir("promesa",422,**t.promesa,humano_plazo=50)
        t.cargar(1)
        for invalido in (-1,101,False,"80",0.4):
            t.escribir("promesa",422,**t.promesa,humano_plazo=invalido)
        v = t.escribir("promesa",**t.promesa,humano_plazo=0)
        pid = v["abierta"]["id"]
        self.assertEqual(v["abierta"]["humano_plazo"],0)
        self.assertEqual(v["indice"]["validacion"]["cierres"],0)
        with closing(gestion.conectar()) as con:
            fila = con.execute("SELECT * FROM memoria_obra WHERE id=?",(pid,)).fetchone()
            self.assertNotIn("humano_plazo",grail_obras.observacion(fila)["content"])
        for n in (2,3,4):
            t.cargar(n)
        cierre = dict(promesa=pid,fecha="2026-02-03",estado="cumplida",ejecutada=True,evidencia="Acta 42")
        t.escribir("resultado",422,**cierre,humano_plazo=100)
        t.escribir("resultado",**cierre)
        gestion.preparar()
        v = t.ver()
        self.assertEqual(v["muestras"]["muestras"][0]["humano"],0)
        r = v["indice"]["validacion"]
        self.assertEqual(r["origen"],"Simulación")
        self.assertEqual(r["cobertura"],dict(modelo=0,frecuencia=0,humano=1))
        self.assertIsNone(r["comparacion"])

    def test_pares_y_calibracion(self):
        filas = [dict(obra=1,sintetico=False,version_modelo=vp.VERSION,modelo=100*(i%2),humano=25,frecuencia=50,
                      cumplida=bool(i%2)) for i in range(10)]
        def evaluar(casos):
            return vp.evaluar(dict(obra=1,muestras=casos,sintetico=False))
        self.assertIsNone(evaluar(filas[:9])["comparacion"])
        self.assertIsNone(evaluar(filas[::2]*2)["comparacion"])
        r = evaluar(filas+[dict(filas[0],humano=None),dict(filas[1],version_modelo="anterior")])
        self.assertEqual(r["comunes"],10)
        self.assertEqual(r["cobertura"],dict(modelo=11,frecuencia=12,humano=11))
        self.assertTrue(r["experimental"])
        c = r["comparacion"]
        self.assertEqual(c["modelo"]["brier"],0)
        self.assertEqual(c["humano"]["brier"],.3125)
        self.assertEqual(c["frecuencia"]["brier"],.25)
        self.assertEqual([x["desde"] for x in c["modelo"]["bandas"]],[0,80])
        self.assertEqual(c["humano"]["bandas"][0]["observada"],50)
