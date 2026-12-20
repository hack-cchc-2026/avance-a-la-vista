import asyncio
from contextlib import closing
import importlib.util
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

import chat_nativo
from test_chat import enviar
from test_harness import alcance, conforme,fin,llamadas,peticion
import archivo
import proyector
import servicio
import test_mvp

A = "P165. Terreno confirma 8 personas.\nP165. Reposición de placa confirmada.\nFolio privado"
B = "P165 · Dotación confirmada: 12 personas.\nP165 · Reposición de placa sin confirmar."


class Archivo(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.addCleanup(servicio.PREV.clear)

    def guardar(self, texto, corte="2030-04-15", code=200):
        doc = self.app.req("chat/documentos",archivo=test_mvp.file("privado.txt",texto.encode()), corte=corte)
        self.app.accion("archivar", token=doc["token"], corte=corte, code=code)
        return doc["propuesta"]

    def test_persistencia_aislamiento(self):
        inicial = self.app.req("estado")
        self.guardar(A)
        self.guardar(A,code=422)
        self.assertEqual(len(self.guardar(B)["contrastes"]),2)
        self.assertFalse(self.guardar(B,"2030-04-16")["contrastes"])
        servicio.preparar()
        docs = self.app.req("archivo")["documentos"]
        self.assertEqual(len(docs),3)
        self.assertEqual(docs[-1]["fragmentos"]["F3"]["texto"],"Folio privado")
        self.assertEqual(self.app.req("estado")["calculo"],inicial["calculo"])
        self.assertEqual(self.app.req("estado")["estado"],inicial["estado"])
        self.app.reiniciar()
        self.assertFalse(self.app.req("archivo")["documentos"])
        self.assertFalse(self.guardar(B)["contrastes"])

    def test_alcance(self):
        self.guardar(A)
        for t in ["P165. Se proponen 12 personas.", "P165. Dotación confirmada: 12 personas?",
                  "P165 y P040. Dotación confirmada: 12 personas.",
                  "P165. Avance aceptado 120 kg", "2030-04-17 P165 · Dotación confirmada: 12 personas."]:
            self.assertFalse(self.guardar(t)["hechos"])
        self.assertFalse(self.guardar("P040. Dotación confirmada: 12 personas.")["contrastes"])

    def test_planilla(self):
        self.guardar("P040. Días restantes: 100")
        self.app.lote("04_ruta.xlsx")
        self.assertEqual(len(self.app.req("archivo")["documentos"]),1)
        self.app.aplicar("04_ruta.xlsx")
        d = self.app.req("archivo")["documentos"][0]
        self.assertEqual(d["contrastes"][0]["antes"],100)
        self.assertEqual(d["contrastes"][0]["despues"],151)

    def test_transaccion(self):
        with patch("archivo.guardar",side_effect=RuntimeError),self.assertRaises(RuntimeError):
            self.guardar(A)
        self.assertEqual(self.app.req("estado")["version"],1)
        self.assertFalse(self.app.req("archivo")["documentos"])

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_graphgrail(self):
        self.guardar(A)
        self.guardar(B)
        self.assertNotIn("documentos",self.app.req("memoria"))
        with closing(sqlite3.connect(servicio.DB)) as con:
            raiz=Path(servicio.DB).parent/"grail"
            self.assertEqual(asyncio.run(proyector.procesar(con,raiz)),3)
            self.assertEqual(asyncio.run(proyector.procesar(con,raiz)),0)
            resumen=con.execute("SELECT resumen FROM memoria WHERE version=3").fetchone()[0]
            o=proyector.observacion(3,1,"2030-04-15 00:00:00","Acta",resumen)
            self.assertIn("DISCREPA_CON",str(o))
        m=self.app.req("memoria")
        self.assertNotIn("privado",json.dumps(m))
        self.assertTrue(all(d["verificado"] for d in m["documentos"]))
        r=chat_nativo.documentos_verificados(self.app.req("estado"),m,"P165")
        self.assertIn("v2 F1 = 8 frente a v3 F1 = 12",r["contradicciones"])

    def test_contraste_temporal(self):
        self.guardar(A)
        doc = self.app.req("chat/documentos",archivo=test_mvp.file("segundo.txt",B.encode()))
        self.app.accion("archivar",token=doc["token"],corte="2030-04-17",code=422)
        with closing(sqlite3.connect(servicio.DB)) as con, con:
            for v in (1,2):
                categoria = f"DEMO-01/ensayo-1/2030-04-15/v{v}"
                con.execute("UPDATE memoria SET categoria=?,observacion=? WHERE version=?",
                            (categoria,str(v),v))
        pasos = [alcance(fuente="contrastar_documentos"), conforme(),llamadas(peticion("a","leer_adjunto"),peticion("b","contrastar_documentos",partida="P165")),
                 fin("Conciliar con jefatura [E1] [E2].")]
        with patch("gateway.turno",side_effect=pasos) as flash:
            informe=enviar(self.app,"Contrasta el adjunto.",documento=doc["token"],compartir_texto=True)
            self.assertNotIn("privado",str(flash.call_args_list))
            self.assertNotIn("segundo.txt",str(flash.call_args_list))
        self.assertEqual(len(informe["discrepancias"]),2)
        self.assertEqual(len(self.app.req("archivo")["documentos"]),1)
