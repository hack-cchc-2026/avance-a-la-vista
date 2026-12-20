"""La vigencia, la proyección y el respaldo proceden del mismo cierre de DEMO-01."""
import unittest
from unittest.mock import patch

import chat_nativo
import harness
import servicio
import supervisor_grail
import test_mvp
from test_chat import enviar
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan


class Promesa(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.enterContext(patch.object(supervisor_grail, "habilitado", False))

    def datos(self):
        panel = self.app.req("estado")
        herramienta = chat_nativo.capacidades(servicio.DB, panel, {}, {})["evaluar_promesa"]
        self.assertFalse(herramienta.validar({"personas": 12}))
        return herramienta.ejecutar()

    def test_dotacion_no_confirma_respaldos(self):
        inicial = self.datos()
        self.assertEqual((inicial["promesa"], inicial["entrega"], inicial["atraso"]),
                         ("Contradicha", "2030-09-04", 4))
        self.app.accion("dotacion", personas=12)
        d = self.datos()
        self.assertEqual((d["entrega"], d["objetivo"], d["promesa"]),
                         ("2030-08-31", "2030-08-31", "Condicionada"))
        self.assertEqual(d["criticas"], ["P123", "P148", "P165"])
        self.assertEqual((d["confirmados"], d["total_respaldos"]), (0, 4))
        self.assertEqual(d["responsables_pendientes"], {
            "Dotación y frentes": "Jefatura de terreno", "Reposición de placa": "Bodega",
            "Fabricación y oferta": "Administración", "Presupuesto y atribuciones": "Dirección de obra"})
        for clave in servicio.CHECKS:
            self.app.accion("validar", clave=clave, valor=True)
        d = self.datos()
        self.assertEqual(d["promesa"], "Respaldada")
        self.assertEqual(d["responsables_pendientes"], {})
        self.assertIsNone(self.app.req("estado")["estado"]["decision"])

    def test_ruta_sin_recuperacion(self):
        self.app.accion("dotacion", personas=12)
        self.app.aplicar("04_ruta.xlsx")
        d = self.datos()
        self.assertEqual((d["entrega"], d["objetivo"], d["atraso"]), ("2030-09-16", "2030-08-31", 16))
        self.assertEqual(d["criticas"], ["P040"])
        self.assertTrue(d["reforzar_P165_no_cambia_entrega"])
        with self.assertRaises(ValueError):
            harness.verificar("Entrega proyectada para 2030-08-31 [E1].", {"1": dict(codigo="C01", datos=d)})

    def test_chat_verifica_fecha_aunque_coincida_con_objetivo(self):
        self.app.accion("dotacion", personas=12)
        antes = self.app.req("estado")
        meta = dict(objetivo="Entrega proyectada", herramientas=["evaluar_promesa"], indicador="entrega")
        turnos = [plan(meta), conforme(), llamadas(peticion("p", "evaluar_promesa")),
                  fin("Entrega proyectada para 2030-08-31 [E1]. La promesa está condicionada [E1].")]
        with patch("gateway.turno", side_effect=turnos):
            r = enviar(self.app, "¿Qué fecha proyecta la obra?")
        self.assertFalse(r.get("parcial"))
        self.assertEqual(r["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual(r["pasos"][0]["hechos"][0]["ruta"], "/entrega")
        self.assertEqual(antes, self.app.req("estado"))

    def test_parcial_conserva_el_cierre_vigente(self):
        for n in (6, 8, 12):
            self.app.accion("dotacion", personas=n)
        meta = dict(objetivo="Credibilidad de la promesa", herramientas=["evaluar_promesa"])
        turnos = [plan(meta), conforme(), llamadas(peticion("p", "evaluar_promesa")),
                  *[fin("Entrega proyectada para 2030-09-04 [E1].")] * 6]
        with patch("gateway.turno", side_effect=turnos):
            r = enviar(self.app, "¿Es creíble la promesa de entrega?")
        self.assertTrue(r["parcial"])
        for valor in ("12 personas", "2030-08-31", "condicionada", "Bodega", "[E1]"):
            self.assertIn(valor, r["texto"])
        self.assertNotIn("2030-09-04", r["texto"])

    def test_antecedente_debe_identificarse(self):
        import suficiencia

        h = dict(historico=True, indicador="personas", valor="8", segmento=1)
        with self.assertRaises(ValueError):
            suficiencia.validar_vigencia("8 personas [E1]", {"1": [h]})
        balance = [dict(id="O1", estado="confirmada", referencias=["E1"])]
        texto = suficiencia.informe(balance, {"1": [h]}, "8 personas [E1]",
                                    metas=[dict(id="O1", historica=True)])
        self.assertIn("En un cierre anterior, se consideraban 8 personas", texto)
        suficiencia.validar_vigencia(texto, {"1": [h]})

    def test_documentacion_pendiente_no_oculta_la_proyeccion(self):
        import suficiencia

        datos = self.datos()
        paso = dict(solicitud=dict(herramienta="evaluar_promesa", referencia="E1"), datos={"C01": datos})
        balance = [dict(id="O1", estado="confirmada", objetivo="Condiciones pendientes", referencias=["E1"]),
                   dict(id="O2", estado="memoria_desactivada", objetivo="Acta de origen",
                        detalle="Memoria desactivada", referencias=["E2"])]
        texto = suficiencia.informe(balance, {}, pasos=[paso])
        self.assertIn("Reposición de placa (Bodega)", texto)
        self.assertIn("Memoria documental desactivada", texto)
