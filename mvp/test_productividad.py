from contextlib import closing
from datetime import date, timedelta
import unittest
from unittest.mock import patch

import gestion
import grail_obras
import productividad as prod
import test_gestion
import test_muestras_obra


class Productividad(unittest.TestCase):
    def setUp(self):
        t = test_muestras_obra.Muestras()
        t.setUp()
        self.addCleanup(t.doCleanups)
        self.t = t
        self.meta = dict(tipo="Estructuras",previo="0,45",meta="0.50")
        self.b = dict(meta="2026-02-03",responsable="Terreno",evidencia="Plan de trabajo",
                      productividad=self.meta)

    def iniciar(self):
        self.t.cargar(1)
        r = self.t.escribir("promesa",**self.b)
        self.pid = r["abierta"]["id"]
        self.medicion = dict(promesa=self.pid,horas="60",produccion=25,evidencia="Parte privado 02")
        return r

    def test_ciclo(self):
        t = self.t
        r = self.iniciar()
        original = r["abierta"]["datos"]["productividad"]
        self.assertIsNone(original["indice"])
        t.escribir("productividad",422,**self.medicion)
        t.cargar(2)
        for cambio in (dict(horas=0),dict(horas=True),dict(horas="NaN"),dict(produccion=41),
                       dict(promesa=999),dict(evidencia=""),dict(horas=-1)):
            t.escribir("productividad",422,**dict(self.medicion,**cambio))
        v = t.escribir("productividad",**self.medicion)
        self.assertEqual(v["abierta"]["datos"]["productividad"],original)
        m = v["registros"][0]["datos"]
        self.assertAlmostEqual(m["real"],25/60)
        self.assertFalse(m["cumple"])
        self.assertIn("0.4167",v["gemelos"]["terreno"])
        t.escribir("productividad",422,**self.medicion)
        gestion.preparar()
        i = t.ver()["indice"]["productividad"]
        self.assertIsNone(i["pendiente"])
        self.assertEqual(i["grupos"][0]["error"],0.0833)
        with closing(gestion.conectar()) as con:
            self.assertEqual(prod.grupos(con,2),{})
            fila = con.execute("SELECT * FROM memoria_obra WHERE tipo='productividad'").fetchone()
            obs = grail_obras.observacion(fila)
            self.assertNotIn("privado",str(obs))
            self.assertIn("VERIFICA",str(obs))

    def test_sin_corte_o_especialidad(self):
        self.t.escribir("promesa",422,**self.b)
        self.t.cargar(1)
        for cambio in (dict(tipo=""),dict(previo=0),dict(meta="1e10"),dict(meta=-1)):
            self.t.escribir("promesa",422,**dict(self.b,productividad=dict(self.meta,**cambio)))

    def test_igualdad_y_permisos(self):
        self.iniciar()
        self.t.cargar(2)
        b = dict(self.medicion,horas="50.0")
        r = self.t.escribir("productividad",**b)
        self.assertTrue(r["registros"][0]["datos"]["cumple"])
        u = dict(nombre="Visita",usuario="lector",clave="clave de prueba",activa=True,rol="lector",obras=[1])
        self.t.api("usuario",u)
        self.t.api("entrar",u)
        self.t.escribir("productividad",403,**b)

    def test_separacion_y_unidades(self):
        t = self.t
        obra = test_gestion.proyecto()
        for p,unidad in zip(obra["partidas"],("m2","m³","m²")):
            p["unidad"] = unidad
        oid=t.api("obra",dict(accion="guardar",obra=obra,corte="2026-01-10"))["id"]
        for k,tipo in zip("ABC",("Terminaciones","Terminaciones","Estructuras")):
            t.base=dict(id=oid,revision=1,partida=k)
            t.escribir("promesa",**dict(self.b,productividad=dict(self.meta,tipo=tipo)))
        grupos=t.ver()["indice"]["productividad"]["grupos"]
        self.assertEqual([(g["tipo"],g["unidad"]) for g in grupos],
                         [("Estructuras","m²"),("Terminaciones","m²"),("Terminaciones","m³")])
        self.assertTrue(all(g["indice"] is None and g["error"] is None for g in grupos))
        t.base=dict(id=oid,revision=1,partida="A")
        pid=t.ver()["abierta"]["id"]
        obra["partidas"][0]["cantidad"]+=1
        t.api("obra",dict(id=oid,revision=1,accion="guardar",obra=obra,corte="2026-01-13"))
        t.base["revision"]=2
        t.escribir("productividad",422,promesa=pid,horas=5,produccion=0,evidencia="Parte A")

    def test_temporal_y_abstencion(self):
        filas=[]
        for i in range(40):
            inicio=date(2025,1,1)+timedelta(days=i*2)
            filas.append(dict(id=i*2+1,evento=i*2+2,desde=str(inicio),
                emision=dict(variables=[i%2,0,1,0]),medicion=dict(corte=str(inicio+timedelta(days=1)),
                cumple=bool(i%2),error=0.1)))
        self.assertTrue(prod.evaluar(filas)["habilitado"])
        self.assertFalse(prod.evaluar(filas[:-1]).get("habilitado"))
        p = test_gestion.proyecto()["partidas"][0]
        d = dict(corte="2026-01-01",variables=[0,0,0,0])
        with patch("productividad.grupos",return_value={("Estructuras","un"):filas}):
            prod.emitir(None,dict(id=1,**self.b),p,d)
            self.assertLess(d["productividad"]["indice"],50)
            filas[-1]["medicion"]["corte"]=d["corte"]
            prod.emitir(None,dict(id=1,**self.b),p,d)
            self.assertIsNone(d["productividad"]["indice"])
        for f in filas[-10:]:
            f["emision"].update(indice=100*int(f["medicion"]["cumple"]),frecuencia=50)
        self.assertEqual(prod.evaluar(filas)["emitidos"],dict(modelo=0,frecuencia=0.25))
        filas[0]["evento"]=80
        self.assertEqual(prod.evaluar(filas)["entrenamiento"],29)
        filas[0]["evento"]=2
        filas[0]["medicion"]["corte"]=filas[30]["desde"]
        self.assertEqual(prod.evaluar(filas)["entrenamiento"],29)
        for f in filas:
            f["medicion"]["cumple"]=True
        self.assertFalse(prod.evaluar(filas).get("habilitado"))
