import asyncio
from contextlib import closing
import importlib.util
import unittest
from unittest.mock import patch

import gateway
from test_harness import fin, llamadas, peticion
import gestion
import grail_obras
import test_gestion
from test_semanal import CORTES


class Causas(unittest.TestCase):
    def setUp(self):
        self.t = test_gestion.Gestion()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.api = self.t.api

    def ensayo(self,caso,tipo,n):
        oid = self.api("semanal",dict(accion="crear",escenario=caso))["id"]
        for i in range(1,n+1):
            self.api("semanal",dict(id=oid,accion="cargar",revision=i,semana=i,
                     csv=(CORTES/f"{caso}-{i:02}.example.csv").read_text()))
        cortes = self.api("evolucion",dict(id=oid,revision=n+1))["cortes"]
        return dict(id=oid,revision=n+1,analisis=cortes[-1]["analisis"]["id"],tipo=tipo)

    def test_automatico_y_reinicio(self):
        with patch("gateway.turno") as proveedor:
            b = self.ensayo("margen","margen",4)
            r = self.api("investigar",dict(b,accion="ver"))
            self.assertEqual(r["partida"],"EST")
            self.assertIn("2.700.000",str(r["hechos"]))
            self.assertIn("1.500.000",str(r["hechos"]))
            self.assertEqual([x["revision"] for x in r["pasos"]],[4,5])
            self.assertEqual([x["fecha"] for x in r["pasos"]],["2026-01-27","2026-02-03"])
            self.assertEqual([len(x["citas"]) for x in r["pasos"]],[2,2])
            gestion.preparar()
            self.assertEqual(self.api("investigar",dict(b,accion="ver")),r)
            proveedor.assert_not_called()

    def test_ruta_y_permisos(self):
        b = self.ensayo("ruta","ruta",2)
        otra = self.ensayo("margen","margen",2)
        self.api("investigar",dict(b,accion="ver",id=otra["id"]),409)
        self.api("investigar",dict(b,accion="ver",tipo="contrato"),422)
        u=dict(nombre="Visita",usuario="visita",clave="pruebas lector",rol="lector",activa=True,obras=[b["id"]])
        self.api("usuario",u)
        self.api("entrar",u)
        r=self.api("investigar",dict(b,accion="local"))
        self.assertEqual(r["partida"],"ELE")
        self.assertEqual([p["personal"] for p in r["pasos"]],[4,2])
        self.assertEqual(r["pasos"][1]["suministro"],"pendiente")
        self.api("investigar",dict(otra,accion="ver"),403)
        self.api("investigar",dict(b,accion="flash",consentimiento=True),403)
        self.api("salir",{})
        self.api("investigar",dict(b,accion="ver"),401)

    def test_flash_y_limites(self):
        b = dict(self.ensayo("margen","margen",4),accion="flash")
        with patch("gateway.turno",side_effect=[llamadas(peticion("a","consultar_evidencia",clave="administracion")),fin("Revisar el costo [E1].")]) as flash:
            self.api("investigar",b,422)
            flash.assert_not_called()
            b["consentimiento"]=True
            r = self.api("investigar",b)
            self.assertEqual(flash.call_count,2)
            self.assertEqual(r["modo"],"Servicio externo")
            self.assertEqual(r["prioridad"],"administracion")
            self.assertEqual(r["plan"],["administracion","terreno"])
            self.assertEqual(r["evidencias"]["E1"]["clave"],"administracion")
            self.assertNotIn("Rancagua",str(flash.call_args_list))
            self.assertNotIn("Ensayo ·",str(flash.call_args_list))
            self.assertNotIn(".csv",str(flash.call_args_list))
        for fallo in ([gateway.NoDisponible()],[llamadas(peticion("a","inventado"))],
                      [llamadas(peticion("a","consultar_evidencia",clave="inexistente"))]):
            with patch("gateway.turno",side_effect=fallo):
                self.api("investigar",b,422)
                anterior=self.api("investigar",dict(b,accion="ver"))
                self.assertEqual(anterior["hipotesis"],r["hipotesis"])
        with closing(gestion.conectar()) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM ejecuciones_corte").fetchone()[0],1)

    def test_revocacion(self):
        b = self.ensayo("ruta","ruta",2)
        def revocar(*args,**kwargs):
            self.api("salir",{})
            return dict(consultar=["bodega"])
        with patch("gateway.turno",side_effect=revocar) as flash:
            self.api("investigar",dict(b,accion="flash",consentimiento=True),401)
            self.assertEqual(flash.call_count,1)

    def test_ficha_sin_acta_y_revision_antigua(self):
        obra=test_gestion.proyecto()
        oid=self.api("obra",dict(accion="guardar",obra=obra,corte="2026-01-10"))["id"]
        self.api("obra",dict(id=oid,accion="guardar",revision=1,obra=dict(obra,termino="2026-01-20"),corte="2026-01-11"))
        b=dict(id=oid,revision=2,analisis=2,tipo="contrato",accion="local")
        r=self.api("investigar",b)
        self.assertIn("Falta acta",str(r["incertidumbres"]))
        self.assertEqual(r["prioridad"],"direccion")
        self.api("obra",dict(accion="guardar",obra=obra,id=oid,revision=2))
        self.api("investigar",b,409)
        self.api("obra",dict(id=oid,revision=3,accion="archivar"))
        self.api("investigar",dict(b,revision=4),409)

    @unittest.skipUnless(importlib.util.find_spec("grail"),"Requiere graphgrail")
    def test_lectura_grail(self):
        b = dict(self.ensayo("recuperacion","plazo",2),accion="local")
        with closing(gestion.conectar()) as con:
            raiz = self.t.db.parent/".grail"/(self.t.db.name+".gestion.sqlite3")
            raiz.mkdir(parents=True)
            asyncio.run(grail_obras.proyectar(con,raiz,b["id"]))
            r=self.api("investigar",b)
            citas=[c for p in r["pasos"] for c in p["citas"]]
            self.assertEqual(len(citas),4)
            self.assertTrue(all(c["grail"] for c in citas))
            with con:
                con.execute("UPDATE memoria_obra SET observacion='incorrecta' WHERE id=?",(citas[0]["evento"],))
            self.assertIsNone(self.api("investigar",b)["pasos"][0]["citas"][0]["grail"])
