import asyncio
import base64
from contextlib import closing
import importlib.util
import json
import unittest
from unittest.mock import patch

from test_harness import alcance, conforme, fin, llamadas, peticion
import gateway
import gestion
import grail_obras
import test_gestion


class Agentes(unittest.TestCase):
    def setUp(self):
        self.app = test_gestion.Gestion()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.api = self.app.api
        for nombre in ("Norte","Sur"):
            self.api("obra",dict(accion="guardar",obra=dict(test_gestion.proyecto(),nombre=nombre)))
        self.base = dict(id=1,revision=1,partida="A",accion="ver")

    def ver(self,**kw):
        return self.api("agentes",dict(self.base,**kw))

    def escribir(self,accion,code=200,**kw):
        v = self.ver()
        return self.api("agentes",dict(self.base,accion=accion,cursor=v["cursor"],**kw),code)

    def acta(self,n,corte="2026-01-10",code=200):
        texto = f"A. Terreno confirma {n} personas.\nB. Terreno confirma 21 personas.\nTexto reservado"
        archivo = dict(nombre="reservado.txt",base64=base64.b64encode(texto.encode()).decode())
        return self.escribir("acta",code,archivo=archivo,corte=corte)

    def preguntar(self,pregunta):
        with patch("gateway.opciones",return_value=[dict(id="deepseek")]), patch(
            "gateway.turno",side_effect=[alcance(fuente="memoria_partida"), conforme(), llamadas(peticion("a","memoria_partida")),fin("Acta revisada [E1].")]):
            return self.escribir("chat",pregunta=pregunta,proveedor="deepseek",consentimiento=True)

    def test_aislamiento(self):
        self.acta(8)
        self.acta(8,code=422)
        self.assertFalse(self.acta(10,"2026-01-11")["alertas"])
        v = self.acta(12)
        self.assertEqual(len(v["alertas"]),1)
        self.assertEqual(len(v["registros"][0]["datos"]["hechos"]),1)
        self.preguntar("¿Qué indica el acta?")
        gestion.preparar()
        self.assertEqual(len(self.ver()["chat"]),1)
        for vista in (self.ver(id=2),self.ver(partida="B")):
            self.assertFalse(vista["alertas"] or vista["chat"])
            self.assertEqual([r["tipo"] for r in vista["registros"]],["programa"])
        self.assertFalse(self.app.db.exists())

    def test_permisos(self):
        self.acta(8)
        self.preguntar("consulta privada")
        lector = dict(usuario="visita",nombre="Visita",rol="lector",clave="un texto de prueba",activa=True,obras=[1])
        self.api("usuario",lector)
        self.api("entrar",lector)
        self.assertFalse(self.ver()["chat"])
        self.api("agentes",dict(self.base,id=2),403)
        self.api("agentes",dict(self.base,id=0),422)
        self.escribir("chat",403,pregunta="consulta sin permiso")
        self.acta(9,code=403)
        self.api("entrar",self.app.alta)
        self.api("obra",dict(id=1,revision=1,accion="archivar"))
        self.base["revision"]=2
        self.assertTrue(self.ver()["registros"])
        self.escribir("promesa",403)

    def test_promesa(self):
        argumentos = dict(meta="2026-01-11",responsable="Prueba",evidencia="Acta de arranque")
        v = self.escribir("promesa",**argumentos)
        sur, norte = self.api()["obras"]
        self.assertEqual(sur["partidas_con_promesas"], [])
        self.assertEqual(norte["partidas_con_promesas"], ["A"])
        self.assertEqual(norte["verificadas"], 0)
        self.assertIn("en riesgo",v["alertas"][0]["detalle"])
        self.escribir("promesa",422,**argumentos)
        self.assertIsNone(self.ver(id=2)["abierta"])
        cierre = dict(estado="cumplida",fecha="2026-01-11",evidencia="Acta final",promesa=v["abierta"]["id"])
        self.escribir("resultado",422,**cierre)
        obra = test_gestion.proyecto()
        obra["partidas"][0]["unidad"]="kg"
        self.api("obra",dict(id=1,revision=1,obra=obra,accion="guardar"),422)
        obra["partidas"][0].update(avance=10,unidad="un")
        self.api("obra",dict(id=1,revision=1,obra=obra,accion="guardar"))
        self.api("agentes",self.base,409)
        self.base["revision"]=2
        self.assertIsNone(self.escribir("resultado",**cierre)["abierta"])
        self.assertEqual(self.api()["obras"][1]["partidas_con_promesas"], ["A"])

    @patch("gateway.opciones",return_value=[dict(id="deepseek")])
    def test_fuentes(self,_):
        self.acta(8)
        self.acta(12)
        consulta=dict(pregunta="¿Hay contradicción de dotación y riesgo de plazo?",proveedor="deepseek")
        with patch("gateway.turno",side_effect=[alcance(fuente="memoria_partida"), conforme(), llamadas(peticion("a","memoria_partida")),
                fin("El acta indica 12 personas [E1].")]) as modelo:
            self.escribir("chat",422,**consulta)
            self.escribir("chat",422,pregunta="Pregunta",proveedor="reglas",consentimiento=True)
            modelo.assert_not_called()
            r = self.escribir("chat",consentimiento=True,**consulta)
            self.assertNotIn("reservado",str(modelo.call_args_list))
        turno = r["chat"][0]
        self.assertEqual(turno["pasos"][0]["rol"],"memoria_partida")
        self.assertEqual(turno["referencias"],["E1"])
        self.assertIn("indica 12",turno["conclusion"])
        with patch("gateway.turno",return_value=llamadas(peticion("a","otra_obra"))) as modelo:
            self.escribir("chat",422,consentimiento=True,**dict(consulta,pregunta="¿Y ahora?"))
            self.assertIn(turno["conclusion"],str(modelo.call_args.args[1]))
        self.assertEqual(len(self.ver()["chat"]),1)
        self.acta(9)
        with patch("gateway.turno",side_effect=gateway.NoDisponible()) as modelo:
            self.escribir("chat",422,consentimiento=True,**consulta)
            self.assertNotIn(turno["conclusion"],str(modelo.call_args.args[1]))
        self.assertEqual(len(self.ver()["chat"]),1)

    @patch("gateway.opciones",return_value=[dict(id="deepseek")])
    def test_concurrencia(self,_):
        def cambio(*args,**kw):
            self.acta(8)
            return llamadas(peticion("a","memoria_partida"))
        with patch("gateway.turno",side_effect=cambio):
            self.escribir("chat",409,pregunta="Revisar actas",proveedor="deepseek",consentimiento=True)
        self.assertFalse(self.ver()["chat"])

    @patch("gateway.opciones",return_value=[dict(id="deepseek")])
    def test_revocacion_antes_de_enviar_indicadores(self,_):
        def salir(*args,**kw):
            self.api("salir",{})
            return llamadas(peticion("a","cierre"))
        with patch("gateway.turno",side_effect=salir) as enviar:
            self.escribir("chat",401,pregunta="Consultar costos",proveedor="deepseek",consentimiento=True)
        self.assertEqual(enviar.call_count,1)

    @unittest.skipUnless(importlib.util.find_spec("grail"),"Requiere graphgrail")
    def test_grail(self):
        self.acta(8)
        self.acta(12)
        raiz = self.app.db.parent
        with closing(gestion.conectar()) as con:
            fila=con.execute("SELECT * FROM memoria_obra ORDER BY id DESC LIMIT 1").fetchone()
            datos=grail_obras.observacion(fila)
            self.assertIn("DISCREPA_CON",str(datos))
            self.assertNotIn("reservado",json.dumps(datos))
            self.assertEqual(asyncio.run(grail_obras.proyectar(con,raiz,1)),3)
            self.assertEqual(asyncio.run(grail_obras.proyectar(con,raiz,1)),0)
            self.assertEqual(self.ver(id=2)["pendientes"],1)
            self.assertEqual(asyncio.run(grail_obras.proyectar(con,raiz,2)),1)
            self.assertIn("personal 12",self.ver()["gemelos"]["memoria"])
            self.assertNotIn("personal 12",self.ver(id=2)["gemelos"]["memoria"])
            (raiz/fila["proyecto"]/".escribiendo").touch()
            self.assertEqual(asyncio.run(grail_obras.proyectar(con,raiz,1)),3)
            self.assertEqual(self.ver(id=2)["pendientes"],0)
