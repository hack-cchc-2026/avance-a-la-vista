from contextlib import closing
from datetime import date,timedelta
import unittest
from unittest.mock import patch

import gestion
import grail_obras
import indice_costo
import test_gestion
import test_muestras_obra


def casos(n=40):
    base = date(2025,1,1)
    return [dict(promesa=2*i+1,evento=2*i+2,desde=str(base+timedelta(days=2*i)),
                 hasta=str(base+timedelta(days=2*i+1)),variables=[i%2],cumple=i%2) for i in range(n)]


class Costo(unittest.TestCase):
    def test_temporal(self):
        self.assertIsNone(indice_costo.evaluar(casos(39))["indice"])
        filas = casos()
        r = indice_costo.evaluar(filas)
        self.assertTrue(r["habilitado"])
        self.assertLess(r["brier"],r["referencia"])
        self.assertEqual((r["entrenamiento"],r["prueba"]),(30,10))
        filas[0]["hasta"] = filas[30]["desde"]
        self.assertEqual(indice_costo.evaluar(filas)["entrenamiento"],29)
        filas = casos()
        filas[0]["evento"] = 65
        self.assertFalse(indice_costo.evaluar(filas).get("habilitado"))
        for filas in ([dict(c,cumple=1) for c in casos()],[dict(c,variables=[0]) for c in casos()]):
            self.assertFalse(indice_costo.evaluar(filas).get("habilitado"))

    def test_pronostico_emitido(self):
        p=test_gestion.proyecto()["partidas"][0]
        d=dict(corte="2026-01-01",variables=[0,0,0,0])
        filas=casos()
        for c in filas:
            c["variables"] += [0]*4
        with patch("indice_costo.historial",return_value=filas):
            indice_costo.emitir(None,1,p,d)
            self.assertLess(d["costo"]["indice"],50)
            self.assertEqual(d["costo"]["historico"],50)
            filas[-1]["hasta"]=d["corte"]
            indice_costo.emitir(None,1,p,d)
            self.assertIsNone(d["costo"]["indice"])
            self.assertEqual(d["costo"]["verificadas"],39)

    def test_mala_calibracion(self):
        filas = casos(80)
        for f in filas[-20:-14:2]:
            f["cumple"] = 1-f["cumple"]
        r = indice_costo.evaluar(filas)
        self.assertLess(r["brier"],r["referencia"])
        self.assertIn("calibración",r["aviso"])
        self.assertFalse(r.get("habilitado"))

    def test_cierre_separado(self):
        t = test_muestras_obra.Muestras()
        t.setUp()
        self.addCleanup(t.doCleanups)
        t.cargar(1)
        v = t.escribir("promesa",**t.promesa)
        p = v["abierta"]
        c = p["datos"]["costo"]
        self.assertEqual((c["presupuesto"],c["previsto"]),(20000000,21000000))
        self.assertIsNone(c["indice"])
        b = dict(promesa=p["id"],real=20650000,evidencia="Folio reservado")
        t.escribir("costo_final",422,**b)
        t.cargar(2)
        t.escribir("costo_final",422,**b)
        t.cargar(3)
        t.cargar(4)
        t.escribir("resultado",promesa=p["id"],estado="cumplida",ejecutada=True,
                   fecha="2026-02-03",evidencia="Acta de plazo")
        self.assertEqual(t.ver()["indice"]["costo"]["verificadas"],0)
        for cambio in (dict(real=42),dict(evidencia=""),dict(promesa=999)):
            t.escribir("costo_final",422,**dict(b,**cambio))
        v = t.escribir("costo_final",**b)
        self.assertEqual(v["registros"][0]["datos"]["desvio"],650000)
        self.assertEqual(v["indice"]["costo"]["historico"],0)
        self.assertEqual(v["indice"]["historico"],100)
        self.assertIsNone(v["costo_pendiente"])
        t.escribir("costo_final",422,**b)
        gestion.preparar()
        self.assertEqual(t.ver()["indice"]["costo"]["verificadas"],1)
        with closing(gestion.conectar()) as con:
            self.assertEqual(indice_costo.historial(con,2),[])
            fila=con.execute("SELECT * FROM memoria_obra WHERE tipo='costo_final'").fetchone()
            nodo=grail_obras.observacion(fila)
            self.assertIn("VERIFICA",str(nodo))
            self.assertNotIn("reservado",str(nodo))

    def test_presupuesto_original_y_permisos(self):
        t = test_gestion.Gestion()
        t.setUp()
        self.addCleanup(t.doCleanups)
        obra = test_gestion.proyecto()
        t.api("obra",dict(accion="guardar",obra=obra,corte="2026-01-10"))
        ctx = dict(id=1,revision=1,partida="A")
        v=t.api("agentes",dict(ctx,accion="ver"))
        p=t.api("agentes",dict(ctx,accion="promesa",cursor=v["cursor"],meta="2026-01-12",
                 responsable="Equipo",evidencia="Solicitud"))["abierta"]
        obra["partidas"][0].update(precio=8,real=100,pendiente=0,avance=10)
        t.api("obra",dict(accion="guardar",id=1,revision=1,obra=obra,corte="2026-01-13"))
        ctx["revision"]=2
        cursor=t.api("agentes",dict(ctx,accion="ver"))["cursor"]
        b=dict(ctx,accion="costo_final",cursor=cursor,real=100,promesa=p["id"],evidencia="Folio")
        lector=dict(nombre="Visita",usuario="lector",clave="clave de prueba",activa=True,rol="lector",obras=[1])
        t.api("usuario",lector)
        t.api("entrar",lector)
        t.api("agentes",b,403)
        t.api("entrar",t.alta)
        v=t.api("agentes",b)
        self.assertEqual(v["indice"]["costo"]["historico"],100)
        self.assertEqual(v["registros"][0]["datos"]["desvio"],0)
        self.assertEqual(v["abierta"]["datos"]["costo"],p["datos"]["costo"])
