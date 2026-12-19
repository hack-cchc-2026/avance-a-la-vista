import json
import unittest
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

import documentos
import gateway
import servicio
import test_mvp

PLAN = dict(consultar=["P02"], partida="P040")
FINAL = dict(texto="Entrega prevista {DOC.entrega}, variación {DOC.variacion_clp}.",
             fuentes=["P02"], neto=None, citas=["F1"])


class Documentos(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.addCleanup(servicio.PREV.clear)

    def enviar(self, token, **kw):
        return self.app.req("controller", modo="chat", pregunta="¿Qué cambia?", documento=token, **kw)

    def test_planilla_en_memoria(self):
        antes = self.app.req("estado")
        lote = self.app.lote("04_ruta.xlsx")
        with patch.object(gateway, "solicitar", side_effect=[PLAN, FINAL]) as flash:
            r = self.enviar(lote["token"])
            self.assertNotIn("04_ruta.xlsx", str(flash.call_args_list))
            self.assertIn("P040", r["citas"][0]["texto"])
            self.assertIn("−$5.400.000",r["texto"])
            self.assertIn("2030-09-16",r["texto"])
            self.assertEqual(r["pasos"][0]["datos"]["P02"]["criticas"],"P040")
        self.assertEqual(antes, self.app.req("estado"))
        nuevo = self.app.req("aplicar",token=lote["token"])
        self.assertEqual(nuevo["calculo"]["entrega"],"2030-09-16")
        self.enviar(lote["token"], code=409)

    def test_lote_y_privacidad(self):
        lote = self.app.lote("01_avance.csv","02_costo.xlsx","03_plazo.csv")
        with patch.object(gateway, "solicitar",side_effect=[dict(consultar=["C01"]),dict(FINAL,fuentes=["C01"],citas=["F1","F3"])]) as flash:
            r = self.enviar(lote["token"])
        self.assertNotIn("recinto sur", str(flash.call_args_list))
        self.assertIn("planilla 3", r["citas"][1]["origen"])
        self.assertIn("−$2.550.000", r["texto"])
        self.assertNotIn("token",self.app.lote("99_errores.csv"))

    def test_adjuntos_de_lectura(self):
        archivo = test_mvp.file("acta.txt",b"Terreno\nFalta material en P165")
        doc = self.app.req("chat/documentos",archivo=archivo)
        token = doc["token"]
        self.app.req("aplicar",token=token,code=422)
        with patch.object(gateway,"solicitar") as flash:
            self.enviar(token,code=422)
            flash.assert_not_called()
        plan = dict(consultar=["B03"],partida="P165")
        final = dict(texto="Revisar disponibilidad.",neto=None,citas=["F2"],fuentes=["B03"])
        with patch.object(gateway,"solicitar",side_effect=[plan,dict(final,citas=["F9"]),dict(final,texto="Cuenta con diez personas."),final]):
            r = self.enviar(token,compartir_texto=True)
            self.assertEqual(r["texto"], final["texto"])
            self.assertEqual(r["citas"],[dict(id="F2",texto="Falta material en P165",origen="línea 2")])
            self.assertNotIn(token,json.dumps(r))
        self.assertEqual(self.app.req("estado")["version"],1)

    def test_vencimiento_y_citas(self):
        token=self.app.lote("04_ruta.xlsx")["token"]
        with patch.object(gateway,"solicitar",side_effect=[PLAN]+[dict(FINAL,citas=["F999"])]*4):
            self.enviar(token,code=422)
        with patch("servicio.time.monotonic",return_value=servicio.PREV[token][0]+901):
            self.enviar(token,code=409)
            self.app.req("aplicar",token=token,code=409)

    def test_texto_docx_pdf(self):
        buf=BytesIO()
        with ZipFile(buf,"w") as z:
            z.writestr("word/document.xml","<doc><p><t>Material P165</t></p></doc>")
        r=documentos.extraer(test_mvp.file("acta.docx",buf.getvalue()))
        self.assertEqual(r["fragmentos"]["F1"]["origen"],"párrafo 1")
        with patch("documentos.subprocess.run") as pdf:
            pdf.return_value.returncode=0
            pdf.return_value.stdout=b"Primera\fSegunda\f"
            r=documentos.extraer(test_mvp.file("acta.pdf",b"%PDF-1"))
            self.assertEqual(r["fragmentos"]["F2"]["origen"],"página 2")
        for nombre,datos in [("x.pdf",b"falso"),("x.docx",b"falso"),("x.txt",b" "),
                             ("x.txt",b"x"*12001),("x.exe",b"texto")]:
            self.app.req("chat/documentos",archivo=test_mvp.file(nombre,datos),code=422)
