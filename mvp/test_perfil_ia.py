import json
import os
from unittest.mock import patch
import unittest

import gateway
import gestion
import perfil_ia
import test_gestion


class Configuracion(unittest.TestCase):
    def setUp(self):
        self.app = test_gestion.Gestion()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.api = self.app.api
        self.base = "https://api.example.org/v1"
        self.datos = dict(base=self.base, modelo="alternativo", revision=0)
        perfiles = {"deepseek": dict(base=self.base, modelo="deepseek-flash", clave_env="TOKEN_PRUEBA")}
        for parche in (patch.object(gateway,"archivo",return_value=perfiles),
                       patch.dict(os.environ, TOKEN_PRUEBA="secreto-inicial")):
            parche.start()
            self.addCleanup(parche.stop)

    def test_permisos(self):
        for rol in ("lector","editor"):
            self.api("entrar",self.app.alta)
            u = dict(usuario=rol,nombre=rol,clave="prueba privada",rol=rol,activa=True,obras=[])
            self.api("usuario",u)
            self.api("entrar",u)
            for accion in ("ver","modelos","probar","guardar","restaurar"):
                self.api("ia",dict(self.datos,accion=accion),403)
        self.app.cookie = ""
        self.api("ia",{"accion":"ver"},401)

    def test_origen_y_cambio_modelo(self):
        r = self.api("ia",{"accion":"ver"})
        self.assertTrue(r["configurada"])
        self.assertNotIn("secreto-inicial", str(r))
        self.api("ia",dict(self.datos,accion="guardar"))
        self.assertTrue(gestion.flash_configurado())
        self.assertEqual(gateway.configuracion()["deepseek"]["modelo"],"alternativo")
        self.api("ia",dict(self.datos,accion="guardar"),422)
        self.api("ia",dict(accion="restaurar",revision=1))
        self.assertEqual(gateway.configuracion()["deepseek"]["modelo"],"deepseek-flash")
        self.assertFalse(perfil_ia.rutas()[1].exists())

    def test_cifrado_y_uso(self):
        r = self.api("ia",dict(self.datos,accion="guardar",bearer="Bearer secreto-nuevo"))
        self.assertNotIn("secreto-nuevo", str(r))
        self.assertNotIn("secreto-nuevo", str(gateway.opciones()))
        db, llave = perfil_ia.rutas()
        self.assertNotIn(b"secreto-nuevo", db.read_bytes())
        self.assertEqual(llave.stat().st_mode & 0o077,0)
        with patch("gateway.http.client.HTTPSConnection") as http:
            c = http.return_value
            res = c.getresponse.return_value
            res.status=200
            res.read.return_value=b'{"choices":[{"message":{"content":"{}"}}]}'
            gateway.solicitar("deepseek","guia","consulta",{})
            _,ruta,body,headers=c.request.call_args.args
            self.assertEqual(ruta,"/v1/chat/completions")
            self.assertEqual(headers["Authorization"],"Bearer secreto-nuevo")
            self.assertEqual(json.loads(body)["model"],"alternativo")
        llave.unlink()
        self.assertFalse(gestion.flash_configurado())
        with self.assertRaises(gateway.NoDisponible):
            gateway.solicitar("deepseek","guia","consulta",{})

    def test_no_reenvia_credenciales(self):
        with patch("gateway.http.client.HTTPSConnection") as http:
            for url in ("https://otro.example/v1","https://api.example.org/otro/v1",
                        "http://api.example.org/v1","https://a:b@otro.example/v1","https://ejemplo.org/?token=x"):
                self.api("ia",dict(self.datos,base=url,accion="modelos"),422)
            http.assert_not_called()
        with patch.object(gateway,"HABILITADO",False):
            self.assertEqual(self.api("ia",dict(self.datos,accion="guardar")),{"habilitado":False})
            self.assertFalse(gateway.opciones())

    def test_catalogo_y_prueba_sin_guardar(self):
        with patch("gateway.http.client.HTTPSConnection") as http:
            c=http.return_value
            res=c.getresponse.return_value
            res.status=200
            res.read.return_value=b'{"data":[{"id":"z"},{"id":"a"},{"id":"a"}]}'
            self.assertEqual(self.api("ia",dict(self.datos,accion="modelos"))["modelos"],["a","z"])
            self.assertEqual(c.request.call_args.args,("GET","/v1/models"))
            res.read.return_value=json.dumps({"choices":[{"message":{"content":'{"ok":true}'}}]}).encode()
            self.assertTrue(self.api("ia",dict(self.datos,accion="probar"))["ok"])
            res.status=302
            self.api("ia",dict(self.datos,accion="modelos"),422)
            self.assertEqual(c.request.call_count,3)
        self.assertEqual(perfil_ia.leer(),(0,None))
