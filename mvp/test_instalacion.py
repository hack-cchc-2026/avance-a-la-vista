import json
import os
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

import instalacion as app


class Instalacion(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        for parche in (patch.multiple(app, _servicio=None, _al_abrir=None),
                       patch.dict(os.environ,OBRA_DB=str(self.raiz/"estado.db"))):
            parche.start()
            self.addCleanup(parche.stop)

    def api(self, ruta, datos=None, codigo=200):
        estado,_,body,_ = app.responder("GET" if datos is None else "POST","/api/"+ruta,json.dumps(datos).encode())
        self.assertEqual(estado,codigo,body[:120])
        return json.loads(body)

    def test_inicio_explicito(self):
        app.preparar()
        self.assertIsNone(app._servicio)
        self.api("estado",codigo=503)
        with patch.object(app,"ROOT",self.raiz), self.assertRaises(ValueError):
            app.activar()
        self.assertIsNone(app._servicio)

    def test_editar_ficha(self):
        ficha = self.api("ficha")
        ficha.update(nombre=" Proyecto uno ",ubicacion="Santiago")
        self.assertEqual(self.api("ficha",ficha)["revision"],1)
        self.api("ficha",ficha,422)
        self.assertEqual(self.api("ficha")["nombre"],"Proyecto uno")
        self.api("ficha",dict(ficha,revision=1,nombre=" "),422)
        self.api("ficha",dict(ficha,revision=1,corte="2030-01-01"),422)

    def test_archivos(self):
        import hashlib
        self.assertEqual(len(app.ARCHIVOS),29)
        for nombre,huella in app.ARCHIVOS.items():
            self.assertEqual(hashlib.sha256((app.raiz()/nombre).read_bytes()).hexdigest(),huella)
