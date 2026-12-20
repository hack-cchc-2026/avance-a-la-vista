import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import gestion
import instalacion
import obras


def proyecto():
    return dict(nombre="Escuela",inicio="2030-01-10",termino="2030-01-15",contrato=400,generales=15,
        partidas=[dict(codigo=k,actividad=k,unidad="un",cantidad=10,precio=10,avance=3,real=30,
                       pendiente=70,dias=3,pre=pre) for k,pre in (("A",[]),("B",[]),("C",["A","B"]))])


class PerfilFlash(unittest.TestCase):
    def test_modelo_y_configuracion(self):
        perfil = dict(modelo="prueba-local", base="http://127.0.0.1/v1")
        with patch("gateway.configuracion", return_value={"deepseek":perfil}):
            self.assertTrue(gestion.flash_configurado())
            perfil["modelo"] = "deepseek-flash"
            self.assertTrue(gestion.flash_configurado())
            perfil["clave_env"] = "ODINIA_PRUEBA"
            with patch.dict(os.environ, ODINIA_PRUEBA=""):
                self.assertFalse(gestion.flash_configurado())


class Gestion(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/"prueba.sqlite3"
        for p in (patch.dict(os.environ,OBRA_DB=str(self.db)),
                  patch.multiple(instalacion,_servicio=None,_al_abrir=None)):
            p.start()
            self.addCleanup(p.stop)
        gestion.preparar()
        self.cookie=""
        self.alta=dict(usuario="admin",nombre="Equipo",clave="solo para pruebas")
        self.api("registro",self.alta)
        self.admin=self.cookie

    def test_excepcion_del_controller_responde_json_sin_exponer_datos(self):
        def fallo(solicitud, sid):
            raise RuntimeError("detalle privado " + solicitud["pregunta"])

        cuerpo = json.dumps(dict(accion="chat", pregunta="pregunta confidencial")).encode()
        with patch("agentes_obra.operar", fallo), self.assertLogs("gestion", "ERROR") as registro:
            estado, tipo, datos, archivo, cookie = gestion.atender(
                "POST", "/api/gestion/agentes?extra=reservado", cuerpo, self.cookie
            )
        self.assertEqual((estado, tipo, archivo, cookie), (500, "application/json", None, None))
        self.assertIn("No se pudo completar", json.loads(datos)["error"])
        traza = " ".join(registro.output)
        self.assertIn("RuntimeError", traza)
        self.assertRegex(traza, r"test_gestion.py:\d+ fallo")
        for privado in ("detalle privado", "pregunta confidencial", "extra=reservado", self.cookie):
            self.assertNotIn(privado, traza + datos.decode())

    def api(self,ruta="",obj=None,code=200):
        url=ruta if ruta.startswith("/") else "/api/gestion"+("/"+ruta if ruta else "")
        status,_,datos,_,cookie=gestion.atender("GET" if obj is None else "POST",url,json.dumps(obj).encode(),self.cookie)
        self.assertEqual(status,code,datos[:150])
        if cookie:self.cookie=cookie.split(";")[0]
        return json.loads(datos)

    def test_sesion(self):
        self.assertFalse(self.api()["demo"])
        self.assertFalse(self.db.exists())
        self.api("/api/estado",code=403)
        self.api("registro",self.alta,409)
        self.api("salir",{})
        self.cookie=self.admin
        self.api("/api/estado",code=401)
        self.api("entrar",self.alta)
        self.api("clave",dict(actual=self.alta["clave"],clave="contraseña nueva"))
        self.api("entrar",self.alta,401)
        self.api("entrar",dict(self.alta,clave="contraseña nueva"))
        self.assertNotIn("clave",self.api()["yo"])

    def test_usuarios(self):
        for nombre in ("Primera","Segunda"):
            self.api("obra",dict(accion="guardar",obra=dict(proyecto(),nombre=nombre)))
        u=dict(nombre="Visita",usuario="visita",clave="pruebas lector",rol="lector",activa=True,obras=[1])
        self.api("usuario",u)
        self.api("entrar",u)
        self.assertEqual([o["nombre"] for o in self.api()["obras"]],["Primera"])
        self.api("demo",{},403)
        self.api("usuario",u,403)
        self.api("obra",dict(accion="guardar",obra=proyecto(),id=1,revision=1),403)
        anterior=self.cookie
        self.api("entrar",self.alta)
        self.api("usuario",dict(u,id=2,revision=1,rol="editor"))
        self.cookie=anterior
        self.api("/api/estado",code=401)
        self.api("entrar",u)
        self.api("obra",dict(accion="guardar",obra=proyecto(),id=2,revision=1),403)
        self.api("obra",dict(accion="archivar",id=1,revision=1),403)
        self.api("obra",dict(accion="guardar",obra=proyecto(),id=1,revision=1))
        self.assertEqual(self.api()["obras"][0]["historial"][0]["autor"],"visita")
        self.api("entrar",self.alta)
        self.api("usuario",dict(u,id=2,revision=2,activa=False))
        self.api("entrar",u,401)
        yo=self.api()["yo"]
        self.api("usuario",dict(yo,activa=False),403)

    def test_revisiones(self):
        self.api("obra",dict(accion="guardar",obra=proyecto()))
        self.api("obra",dict(accion="archivar",id=1,revision=1))
        self.api("obra",dict(accion="guardar",obra=proyecto(),id=1,revision=2),403)
        self.api("obra",dict(accion="restaurar",id=1,revision=2))
        self.api("obra",dict(accion="guardar",obra=proyecto(),id=1,revision=1),409)
        self.assertEqual(self.api()["obras"][0]["revision"],3)

    def test_explorar_grail(self):
        ruta = "/api/archivo/grail?ensayo=1&version=1&entidad=P040"
        self.api(ruta, code=403)
        self.assertFalse(self.db.exists())
        self.api("demo", {})
        inventario = self.api("/api/archivo")["grail"]
        self.assertEqual(len(inventario["fuentes"]), 6)
        self.assertEqual(inventario["pendientes"], 1)
        self.assertEqual(self.api(ruta)["resultado"]["estado"], "pendiente")
        self.api(ruta.replace("ensayo=1","ensayo=2"), code=409)
        self.api(ruta.replace("version=1","version=2"), code=409)
        self.api(ruta + "&entidad=P040", code=422)
        self.api(ruta.replace("P040","P999"), code=422)
        self.api("salir", {})
        self.api(ruta, code=401)

    def test_demo(self):
        with patch("instalacion.activar") as iniciar:
            self.api()
            iniciar.assert_not_called()
            self.api("demo",{})
            iniciar.assert_called_once()
            self.assertTrue(self.api()["demo"])
            with patch("despliegue.COMMIT","ab"*20):
                self.assertEqual(self.api("/api/version"),{"commit":"ab"*20})
                for url in ("/demo","/index.html"):
                    html=gestion.atender("GET",url,b"",self.cookie)[2]
                    self.assertIn(b'data-commit="'+b'ab'*20+b'"',html)
            self.api("usuario",dict(self.alta,usuario="visita",rol="lector",obras=[0],activa=True))
            self.api("entrar",dict(self.alta,usuario="visita"))
            for ruta in ("accion","ficha","chat/eventos","controller","aplicar"):
                self.api("/api/"+ruta,{},403)


class Programa(unittest.TestCase):
    def test_paralelo(self):
        p=obras.validar(proyecto())
        self.assertEqual((p["entrega"],p["atraso"],p["utilidad"],p["presupuesto"]),("2030-01-15",0,85,315))

    def test_rechazos(self):
        for cambio in (dict(pre=["C"]),dict(pre=["X"]),dict(avance=11),dict(dias=0),
                       dict(precio=True),dict(codigo="B"),dict(real=-1)):
            x=proyecto()
            x["partidas"][0].update(cambio)
            with self.assertRaises(ValueError):
                obras.validar(x)
