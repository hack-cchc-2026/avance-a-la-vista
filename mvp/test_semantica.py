from pathlib import Path
import unittest
from unittest.mock import patch

import test_mvp
import gateway
import semantica
import servicio

PERSONAL = dict(ref="F1", partida="P165", campo="personal", valor=12)
PLACA = dict(ref="F2", partida="P165", campo="placa", valor="sin confirmar")
CORTE = "2030-04-15"


class Semantica(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.addCleanup(servicio.PREV.clear)

    def adjuntar(self, nombre="acta-libre.txt"):
        archivo = test_mvp.file(nombre, Path("demo-documental",nombre).read_bytes())
        return self.app.req("chat/documentos", archivo=archivo, corte=CORTE)["token"]

    def extraer(self, token, code=200):
        return self.app.req("chat/extraer", token=token, compartir_texto=True, code=code)

    def test_consentimiento_y_caida(self):
        token = self.adjuntar()
        with patch("gateway.solicitar",side_effect=gateway.NoDisponible()) as llamada:
            self.app.req("chat/extraer",token=token,code=422)
            llamada.assert_not_called()
            self.extraer(token,503)
        self.app.accion("archivar",token=token,corte=CORTE)
        self.assertFalse(self.app.req("archivo")["documentos"][0]["hechos"])

    def test_cambio_de_version(self):
        def cambio(*args, **kwargs):
            self.app.reiniciar()
            return dict(hechos=[PERSONAL])
        with patch("gateway.solicitar", side_effect=cambio):
            self.extraer(self.adjuntar(),409)
        self.assertFalse(self.app.req("archivo")["documentos"])

    def test_anclaje(self):
        falsos = [dict(PERSONAL,ref="F20"),dict(PERSONAL,valor=13),
                  dict(PERSONAL,ref="F3",valor=4),dict(PERSONAL,partida="P040"),
                  dict(PLACA,valor="confirmada"),dict(PERSONAL,valor=True)]
        with patch("gateway.solicitar",return_value=dict(hechos=falsos+[PERSONAL,PERSONAL])):
            r = self.extraer(self.adjuntar())
        self.assertEqual(r["descartados"],len(falsos))
        self.assertEqual(len(r["propuesta"]["hechos"]),1)
        for texto in ["P165 sin confirmar 12 personas","P165 trabajaron 12 días",
                      "P165 con 12 personas el 2030-04-16","P165 no llegaron 12 personas"]:
            self.assertFalse(semantica.validar(PERSONAL,dict(corte=CORTE,fragmentos={"F1":dict(texto=texto)})))

    def test_contrastes_y_seleccion(self):
        self.app.accion("archivar",token=self.adjuntar("acta-1.txt"),corte=CORTE)
        inicio = self.app.req("estado")
        with patch("gateway.solicitar",side_effect=[dict(hechos=[PERSONAL,PLACA]),dict(primero=1)]):
            r = self.extraer(self.adjuntar())
        informes = r["propuesta"]["investigaciones"]
        self.assertEqual([i["campo"] for i in informes if i["prioritario"]],["placa"])
        self.assertEqual({e["rol"] for i in informes for e in i["evidencias"]},
                         {"terreno","direccion","administracion","bodega"})
        self.assertEqual(len(self.app.req("archivo")["documentos"]),1)
        for indices in [[True],[2],[-1],[0,0],[PERSONAL]]:
            self.app.accion("archivar",token=r["token"],corte=CORTE,seleccion=indices,code=422)
        self.app.accion("archivar",token=r["token"],corte=CORTE,seleccion=[0])
        doc = self.app.req("archivo")["documentos"][0]
        self.assertEqual([i["campo"] for i in doc["investigaciones"]],["personal"])
        self.assertEqual(len(doc["contrastes"]),1)
        self.assertEqual(self.app.req("estado")["calculo"],inicio["calculo"])

    def test_priorizacion_opcional(self):
        self.app.accion("archivar",token=self.adjuntar("acta-1.txt"),corte=CORTE)
        with patch("gateway.solicitar",side_effect=[dict(hechos=[PERSONAL,PLACA]),gateway.NoDisponible()]):
            r = self.extraer(self.adjuntar())
        self.assertEqual(len(r["propuesta"]["investigaciones"]),2)
        self.assertFalse(any(i["prioritario"] for i in r["propuesta"]["investigaciones"]))
