"""Regresiones de CPM, cotizaciones, supuestos y cobertura de las alternativas."""
import json
import unittest
from unittest.mock import patch
from uuid import uuid4

import chat_nativo
import gateway
import test_mvp
from test_chat import enviar, simulacion
from test_harness import alcance, conforme, fin, llamadas, peticion


class Comparacion(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)

    def escenario(self,n,alza=15,alcance="obra"):
        return chat_nativo.escenario(self.app.req("estado"),n,alza,alcance)

    def test_sensibilidad(self):
        antes = self.app.req("estado")
        a,b = self.escenario(8),self.escenario(12)
        self.assertEqual((a["sobrecosto"],a["utilidad"],b["utilidad"]),(31147465,12778961,13578961))
        self.assertEqual((b["neto"],b["entrega"]),(800000,"2026-08-31"))
        self.assertEqual(antes,self.app.req("estado"))

    def test_costo_por_opcion_desglosa_refuerzo_y_extension_sin_aclaracion(self):
        self.app.accion("dotacion", personas=12)
        pregunta = "Compara 6, 8 y 12 personas en P165: utilidad, entrega y costo de cada opcion"
        personas = [6, 8, 12]
        metas = [dict(objetivo=campo, partida="P165", herramientas=["simular_dotacion"], indicador=campo)
                 for campo in ("utilidad", "entrega", "refuerzo", "extension")]
        plan = llamadas(peticion("p", "delimitar_escenarios", personas=personas, metas=metas))
        acciones = llamadas(*(peticion(str(n), "simular_dotacion", personas=n) for n in personas))
        texto = (
            "6 personas, utilidad CLP 43046426, entrega 2026-09-08, refuerzo CLP 0, costo de extensión CLP 3600000 [E1].\n"
            "8 personas, utilidad CLP 43926426, entrega 2026-09-04, refuerzo CLP 920000, costo de extensión CLP 1800000 [E2].\n"
            "12 personas, utilidad CLP 44726426, entrega 2026-08-31, refuerzo CLP 1920000, costo de extensión CLP 0 [E3]."
        )
        with patch.object(gateway, "turno", side_effect=[plan, conforme(4), acciones, fin(texto)]) as modelo:
            r = enviar(self.app, pregunta)
        # La misma definición debe llegar a planificación, auditoría independiente y ejecución.
        guia = modelo.call_args_list[0].args[1][0]["content"]
        auditor = json.loads(modelo.call_args_list[1].args[1][-1]["content"])
        herramientas = modelo.call_args_list[2].args[2]
        simulador = next(h["function"] for h in herramientas if h["function"]["name"] == "simular_dotacion")
        for instrucciones in (guia, auditor["fuentes"]["simular_dotacion"], simulador["description"]):
            self.assertIn("refuerzo y extensión", instrucciones)
        self.assertFalse(r.get("parcial"))
        self.assertFalse(r["aclaracion"])
        self.assertEqual(r["cobertura"], personas)
        self.assertEqual(r["texto"], texto)
        self.assertEqual([m["estado"] for m in r["suficiencia"]], ["confirmada"] * 4)
        for meta in r["suficiencia"]:
            self.assertEqual(meta["referencias"], ["E1", "E2", "E3"])

    def test_sin_clasificacion_por_texto(self):
        for respuesta in (fin("[8,12]"),fin('{"consultar":["S05"]}'),alcance(True),alcance(8.1),
                          alcance(-1),alcance(*range(13)),simulacion(8)):
            with patch.object(gateway,"turno",return_value=respuesta) as modelo:
                enviar(self.app,"Compara alternativas",code=422)
                self.assertEqual(modelo.call_count,1)
                self.assertEqual(modelo.call_args.args[2][0]["function"]["name"],"delimitar_escenarios")

    def test_ruta_bloqueada_y_falta_de_precio(self):
        self.app.aplicar("04_ruta.xlsx","02_costo.xlsx")
        a,b = self.escenario(6),self.escenario(12)
        self.assertEqual((a["neto"],b["neto"]),(920000,-1000000))
        self.assertIn("P040",b["criticas"])
        self.assertFalse(b["alza_aplicada"])
        self.assertNotIn("sobrecosto",b)

    def test_sin_oferta(self):
        d = self.escenario(10)
        self.assertEqual((d["entrega"],d["ahorro_extension"]),("2026-09-02",900000))
        self.assertEqual(d["sobrecosto"],31147465)
        for k in ("utilidad","cotizacion","neto"):
            self.assertIsNone(d[k])

    def test_fuentes_cruzadas(self):
        consulta = llamadas(peticion("c","cierre"),peticion("d","consultar_direccion",partida="P165"),
                            peticion("b","consultar_bodega",partida="P165"))
        with patch.object(gateway,"turno",side_effect=[alcance(), conforme(),consulta,fin("Revisa [E1] [E2] [E3].")]):
            r = enviar(self.app,"Revisa costo, entrega, ruta y suministro")
        self.assertEqual(r["fuentes"],["C01","P02","B03"])
        self.assertIn("4.686",str(r["pasos"][2]))
        self.assertEqual(r["pasos"][0]["datos"]["C01"]["utilidad"],43926426)

    def test_alza_de_partida(self):
        self.assertLess(self.escenario(8,15,"P165")["sobrecosto"],self.escenario(8)["sobrecosto"])

    def test_seguimiento(self):
        hilo = str(uuid4())
        with patch.object(gateway,"turno",side_effect=[
                alcance(12, supuestos=[dict(alza_materiales=15, texto_alza="15 %")]), conforme(),llamadas(peticion("a","simular_dotacion",personas=12,alza_materiales=15)),
                fin("12 personas [E1]"),alcance(10), conforme(),simulacion(10),fin("10 personas [E1]")]):
            enviar(self.app,"Doce con materiales 15 % más caros",hilo=hilo)
            r = enviar(self.app,"y si aumento solo a 10",hilo=hilo)
        self.assertEqual(r["pasos"][0]["datos"]["S05"]["sobrecosto"],31147465)

    def test_ruta_rectificada(self):
        self.app.aplicar("04_ruta.xlsx")
        d = self.escenario(10)
        self.assertEqual((d["entrega"],d["ahorro_extension"]),("2026-09-16",0))

    def test_cambio_version(self):
        def cambio(*args,**kwargs):
            self.app.accion("dotacion",personas=12)
            return alcance(10)
        with patch.object(gateway,"turno",side_effect=cambio):
            enviar(self.app,"¿Y diez?",code=409)
