from test_harness import fin, llamadas, peticion
import unittest
from unittest.mock import patch

import gateway
import seguimiento
import test_gestion


class Ejecutivo(unittest.TestCase):
    def setUp(self):
        self.t = test_gestion.Gestion()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.api = self.t.api
        self.flash = dict(flash=True,consentimiento=True)
        for i,nombre in enumerate(("Escuela Norte","Clínica Sur","Parque Central")):
            obra = dict(test_gestion.proyecto(),nombre=nombre,inicio="2020-01-01",termino="2020-02-01")
            if i==1:
                obra["partidas"][1]["real"] += 500
            self.api("obra",dict(accion="guardar",obra=obra))
        self.ctx = dict(id=1,revision=1,partida="A")
        v = self.api("agentes",dict(self.ctx,accion="ver"))
        self.api("agentes",dict(self.ctx,accion="promesa",cursor=v["cursor"],meta="2020-01-05",
                                responsable="Reservado",evidencia="Acta privada"))

    def test_prioridad_y_foco(self):
        with patch("gateway.turno") as proveedor:
            r = self.api("ejecutivo",{})
            self.assertEqual((r["prioridad"],r["pendientes"]),(1,2))
            self.assertEqual(r["obras"][0]["principal"]["motivo"],"Promesa vencida")
            r = self.api("ejecutivo",dict(foco="administracion"))
            self.assertEqual((r["prioridad"],r["pendientes"]),(2,1))
            self.assertEqual(r["obras"][0]["principal"]["partida"],"B")
            proveedor.assert_not_called()

    def test_revision(self):
        seguimiento.ciclo(1)
        caso = self.api("ejecutivo",{})["obras"][0]["principal"]
        self.api("agentes",dict(self.ctx,accion="cerrar",cursor=caso["fuente"],
                                caso=caso["caso"],evidencia="Revisión de terreno"))
        self.assertEqual(self.api("ejecutivo",{})["prioridad"],2)
        self.api("obra",dict(id=2,revision=1,accion="archivar"))
        r = self.api("ejecutivo",{})
        self.assertEqual(len(r["obras"]),2)
        self.assertIsNone(r["prioridad"])

    def test_aislamiento(self):
        u=dict(nombre="Visita",usuario="visita",clave="pruebas lector",rol="lector",activa=True,obras=[2])
        self.api("usuario",u)
        self.api("entrar",u)
        r = self.api("ejecutivo",dict(id=1,obras=[1,2,3]))
        self.assertEqual([o["id"] for o in r["obras"]],[2])
        with patch("gateway.turno") as proveedor:
            self.api("ejecutivo",self.flash,403)
            self.api("salir",{})
            self.api("ejecutivo",{},401)
            proveedor.assert_not_called()

    def test_plan_y_verificacion(self):
        llamada = llamadas(peticion("a","consultar_evidencia",clave="obra_2"))
        with patch("gateway.turno",side_effect=[llamada,fin("Revisar el costo [E1].")]) as proveedor:
            self.api("ejecutivo",dict(flash=True),422)
            self.api("ejecutivo",dict(pregunta="Cuánto gastamos"),422)
            r = self.api("ejecutivo",dict(self.flash,pregunta="¿Dónde se nos va el margen?"))
            self.assertEqual(r["prioridad"],2)
            self.assertEqual(proveedor.call_count,2)
            self.assertEqual(r["historial"][0]["analisis"]["evidencias"]["E1"]["obra"],2)
            for texto in ("Escuela","Clínica","Reservado","Acta privada"):
                self.assertNotIn(texto,str(proveedor.call_args_list))
        for fallo in ([llamadas(peticion("a","consultar_evidencia",clave="obra_99"))],
                      [gateway.NoDisponible()],[fin("¿Qué obra?")]):
            with patch("gateway.turno",side_effect=fallo):
                self.api("ejecutivo",self.flash,422)

    def test_cambios_en_vuelo(self):
        def responder(*args,**kwargs):
            self.api("obra",dict(id=2,revision=1,accion="archivar"))
            return llamadas(peticion("a","consultar_evidencia",clave="obra_2"))
        with patch("gateway.turno",side_effect=responder):
            self.api("ejecutivo",self.flash,409)
