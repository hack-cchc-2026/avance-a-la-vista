import json
import unittest
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

import documentos
import gateway
import servicio
import test_mvp

from test_chat import enviar
from test_harness import alcance, conforme, fin, llamadas, peticion


def consulta(nombre="cierre",**kw):
    return llamadas(peticion("a",nombre,**kw),peticion("b","leer_adjunto"))


class Documentos(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.addCleanup(servicio.PREV.clear)

    def enviar(self, token, **kw):
        return enviar(self.app,"¿Qué cambia?",documento=token,**kw)

    def test_planilla_en_memoria(self):
        antes = self.app.req("estado")
        lote = self.app.lote("04_ruta.xlsx")
        with patch.object(gateway, "turno", side_effect=[alcance(fuente="consultar_direccion"), conforme(),consulta("consultar_direccion",partida="P040"),fin("Entrega 2030-09-16 [E1], variación −$5.400.000 [E2]")]) as flash:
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
        with patch.object(gateway, "turno",side_effect=[alcance(), conforme(),consulta(),fin("Variación −$2.550.000 [E1] [E2]")]) as flash:
            r = self.enviar(lote["token"])
        self.assertNotIn("recinto sur", str(flash.call_args_list))
        self.assertTrue(any("planilla 3" in f["origen"] for f in r["citas"]))
        self.assertIn("−$2.550.000", r["texto"])
        self.assertNotIn("token",self.app.lote("99_errores.csv"))

    def test_adjuntos_de_lectura(self):
        archivo = test_mvp.file("acta.txt",b"Terreno\nFalta material en P165")
        doc = self.app.req("chat/documentos",archivo=archivo)
        token = doc["token"]
        self.app.req("aplicar",token=token,code=422)
        with patch.object(gateway,"turno") as flash:
            self.enviar(token,code=422)
            flash.assert_not_called()
        final = "Revisar disponibilidad [E1] [E2]."
        with patch.object(gateway,"turno",side_effect=[alcance(fuente="consultar_bodega"), conforme(),consulta("consultar_bodega",partida="P165"),
                fin("Revisar [E9]."),fin("Revisar [E1]."),fin(final)]):
            r = self.enviar(token,compartir_texto=True)
            self.assertEqual(r["texto"],final)
            self.assertIn(dict(id="F2",texto="Falta material en P165",origen="línea 2"),r["citas"])
            self.assertNotIn(token,json.dumps(r))
        self.assertEqual(self.app.req("estado")["version"],1)

    def test_vencimiento_y_citas(self):
        token=self.app.lote("04_ruta.xlsx")["token"]
        with patch.object(gateway,"turno",side_effect=[alcance(), conforme(),consulta()]+[fin("Adjunto [E999]")]*6):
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
