import base64
from contextlib import closing
import unittest
from unittest.mock import patch

import agentes_obra
import gateway
import gestion
import indice_obra
import seguimiento
from test_harness import fin, llamadas, peticion
import test_agentes_obra


class Seguimiento(unittest.TestCase):
    def setUp(self):
        self.t = test_agentes_obra.Agentes()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.ver = self.t.ver
        self.api = self.t.api
        self.escribir = self.t.escribir

    def documento(self):
        texto = "En A trabajaron doce operarios.\nEn B trabajaron dos personas.\nA y B tienen cinco operarios."
        return dict(corte="2030-01-10",archivo=dict(nombre="control.txt",
            base64=base64.b64encode(texto.encode()).decode()))

    def test_extraccion(self):
        self.t.acta(8)
        h = dict(ref="F1",partida="A",campo="personal",valor=12)
        candidatos=[h,dict(h,valor=14),dict(h,ref="F3",valor=5),dict(h,partida="B")]
        doc=self.documento()
        with patch("gateway.solicitar",return_value=dict(hechos=candidatos)) as flash:
            self.escribir("extraer",422,**doc)
            flash.assert_not_called()
            r=self.escribir("extraer",consentimiento=True,**doc)
            self.assertNotIn("En B",flash.call_args.args[2])
            self.assertNotIn("control.txt",flash.call_args.args[2])
        self.assertEqual(r["descartados"],3)
        self.assertEqual(len(r["propuestas"]),1)
        self.assertFalse(self.ver()["alertas"])
        doc.update(token=r["token"],seleccion=[0])
        self.escribir("acta",422,**dict(doc,corte="2030-01-11"))
        self.escribir("acta",422,**dict(doc,seleccion=[True]))
        vista=self.ver(id=2)
        self.api("agentes",dict(self.t.base,id=2,accion="acta",cursor=vista["cursor"],**doc),422)
        v=self.escribir("acta",**doc)
        self.assertIn("indica 12",v["alertas"][0]["detalle"])
        self.assertFalse(self.ver(id=2)["alertas"])

    def test_caducidad_y_error(self):
        doc=self.documento()
        with patch("gateway.solicitar",side_effect=gateway.NoDisponible()):
            self.escribir("extraer",422,consentimiento=True,**doc)
        with patch("gateway.solicitar",return_value=dict(hechos=[])):
            r=self.escribir("extraer",consentimiento=True,**doc)
        with closing(gestion.conectar()) as con,con:
            con.execute("UPDATE propuestas_acta SET vence=0")
        self.escribir("acta",422,token=r["token"],**doc)
        self.escribir("acta",**doc)

    def promesa(self):
        return self.escribir("promesa",meta="2030-01-11",responsable="Equipo terreno",evidencia="Acta uno")

    def test_ciclo_local(self):
        v=self.promesa()
        with patch("gateway.solicitar") as modelo:
            seguimiento.ciclo(1,"2030-01-10")
            seguimiento.ciclo(1,"2030-01-10")
            modelo.assert_not_called()
        r=self.ver()
        self.assertEqual(r["cursor"],v["cursor"])
        casos=r["seguimiento"]["casos"]
        self.assertEqual(len(casos),1)
        self.assertGreaterEqual(len(casos[0]["detalle"]["fuentes"]),2)
        self.assertEqual(self.api()["obras"][-1]["abiertos"],["A"])
        self.assertFalse(self.ver(id=2)["seguimiento"]["casos"])
        self.escribir("cerrar",caso=casos[0]["id"],evidencia="Acta de revisión")
        self.escribir("cerrar",409,caso=casos[0]["id"],evidencia="Acta repetida")
        seguimiento.ciclo(1,"2030-01-11")
        self.assertEqual(self.ver()["seguimiento"]["casos"][0]["estado"],"revisado")
        seguimiento.ciclo(1,"2030-01-12")
        nuevos=self.ver()["seguimiento"]["casos"]
        self.assertEqual(len(nuevos),2)
        self.assertIn("vencida",nuevos[0]["detalle"]["alertas"][0]["detalle"])
        self.assertEqual(nuevos[1]["estado"],"superado")
        self.api("obra",dict(id=1,revision=1,accion="archivar"))
        seguimiento.ciclo(1,"2030-01-13")
        with closing(gestion.conectar()) as con:
            self.assertEqual(con.execute("SELECT dia FROM vigilancia WHERE obra=1").fetchone()[0],"2030-01-12")

    @patch("gateway.opciones",return_value=[dict(id="deepseek")])
    def test_prioridad_limitada(self,_):
        self.promesa()
        self.escribir("seguimiento",422,flash=True)
        self.escribir("seguimiento",flash=True,consentimiento=True,ciclo_agente=True)
        with patch("gateway.turno",side_effect=[llamadas(peticion("a","consultar_evidencia",clave="alerta_1")),fin("Verificar [E1].")]) as modelo:
            seguimiento.ciclo(1,"2030-01-10")
            self.assertNotIn("Equipo terreno",str(modelo.call_args))
            self.assertEqual(self.ver()["seguimiento"]["casos"][0]["detalle"]["planificador"],"Servicio externo")
            self.t.acta(8)
            seguimiento.ciclo(1,"2030-01-10")
            self.assertEqual(modelo.call_count,2)
            self.escribir("seguimiento",flash=False)
            seguimiento.ciclo(1,"2030-01-11")
            self.assertEqual(modelo.call_count,2)

    @patch("gateway.opciones",return_value=[dict(id="deepseek")])
    def test_fallo_y_revocacion(self,_):
        self.promesa()
        self.escribir("seguimiento",flash=True,consentimiento=True,ciclo_agente=True)
        with patch("gateway.turno",side_effect=gateway.NoDisponible()) as modelo:
            seguimiento.ciclo(1,"2030-01-10")
            caso=self.ver()["seguimiento"]["casos"][0]
            self.assertEqual(caso["detalle"]["planificador"],"local")
            with closing(gestion.conectar()) as con,con:
                con.execute("UPDATE cuentas SET activa=0")
            seguimiento.ciclo(1,"2030-01-11")
            self.assertEqual(modelo.call_count,1)

    @patch("gateway.opciones",return_value=[dict(id="deepseek")])
    def test_revocacion_en_vuelo(self,_):
        self.promesa()
        self.escribir("seguimiento",422,flash=True,consentimiento=True)
        self.escribir("seguimiento",flash=True,consentimiento=True,ciclo_agente=True)
        def revocar(*args,**kw):
            self.escribir("seguimiento",flash=False)
            return llamadas(peticion("a","consultar_evidencia",clave="alerta_1"))
        with patch("gateway.turno",side_effect=revocar) as proveedor:
            seguimiento.ciclo(1,"2030-01-10")
            self.assertEqual(proveedor.call_count,1)
            self.assertFalse(self.ver()["seguimiento"]["casos"])

    def test_indice_aislado(self):
        self.assertIsNone(self.promesa()["indice"]["emision"]["indice"])
        self.escribir("resultado",promesa=self.ver()["abierta"]["id"],estado="incumplida",
                     fecha="2030-01-12",evidencia="Fuera de plazo")
        self.assertEqual(self.ver()["indice"]["historico"],0)
        self.assertIsNone(self.ver(id=2)["indice"]["historico"])
        with closing(gestion.conectar()) as con,con:
            for i in range(50):
                agentes_obra.registrar(con,1,1,"B","Prueba","promesa",
                    dict(sintetico=False,variables=[i%2,1,0,0],meta="2030-01-12",inicio="2030-01-10",fin="2030-01-12"))
                pid=con.execute("SELECT last_insert_rowid()").fetchone()[0]
                agentes_obra.registrar(con,1,1,"B","Prueba","resultado",
                    dict(promesa=pid,estado="incumplida" if i%2 else "cumplida",fecha="2030-01-12"))
        i=self.promesa()["indice"]
        self.assertEqual(i["verificadas"],51)
        self.assertLess(i["emision"]["indice"],50)
        self.assertLess(i["brier"],i["referencia"])
        self.assertIsNone(self.ver(id=2)["indice"]["historico"])


class Modelo(unittest.TestCase):
    def test_bloqueos(self):
        def casos(n,variables,demora=1):
            return [(2*i,2*i+demora,variables(i),i%2) for i in range(n)]
        for filas in [casos(39,lambda i:[i%2]),casos(40,lambda i:[0]),
                      casos(40,lambda i:[i%2],40),[(1,2,None,1)]*100]:
            self.assertIsNone(indice_obra.evaluar(filas,[1])["indice"])
