"""#155. Continuar sobre el mismo contrato cambia la magnitud que se debe comprobar."""
import importlib.util
import unittest
from unittest.mock import patch

import alcance_obra
import estado_pago
import harness
import suficiencia
import test_actas_grail
import test_estado_pago as ep
from test_harness import conforme, fin, llamadas, peticion
from test_relaciones_obra import verificar
from test_suficiencia import plan


PRECIO = dict(objetivo="Precio unitario por punto del subcontrato SC-9", partida="INST",
              herramientas=["conciliar_estado_pago"], indicador="precio_unitario_clp",
              identificador="SC-9", unidad="CLP/punto")
PREGUNTA = "¿Cuánto vale cada punto?"
RESPUESTA = ("El precio unitario de INST es 4800000 CLP por punto, según contrato SC-9, "
             "folio D01, al corte 2026-06-16 [E1].")


class PrecioEnHilo(unittest.TestCase):
    def test_la_mencion_del_contrato_no_convierte_el_unitario_en_total(self):
        self.assertFalse(alcance_obra.revisar(PRECIO, PREGUNTA))
        for cambios in (dict(herramientas=["buscar_grail"]), dict(partida=""),
                        dict(indicador="contrato_clp"), dict(indicador="subcontrato_clp"),
                        dict(objetivo="Precio del subcontrato SC-9 si se modifica la tarifa")):
            with self.subTest(cambios=cambios):
                self.assertTrue(alcance_obra.revisar(dict(PRECIO, **cambios), PREGUNTA))
        total = dict(PRECIO, indicador="subcontrato_clp", herramientas=["buscar_grail"],
                     unidad="CLP", objetivo="Valor total del subcontrato SC-9")
        self.assertFalse(alcance_obra.revisar(total, "¿Cuál es el valor del subcontrato?"))

    def test_unidad_contrato_y_folio_son_indivisibles(self):
        datos = ep.calcular(ep.BASE)
        for texto in (RESPUESTA, RESPUESTA.replace("según contrato", "según el contrato"),
                      RESPUESTA.replace("según contrato SC-9, folio", "contrato folio"),
                      RESPUESTA.replace("precio unitario", "valor unitario contratado")):
            h, = verificar("EP", datos, texto)
            self.assertEqual((h["ruta"], h["unidad"], h["folio"]), ("/precio_unitario_clp", "clp/punto", "D01"))
            self.assertEqual([f["folio"] for f in estado_pago.fuentes_citadas(datos, [h])], ["D01"])
        for a, b in (("por punto", "por m²"), ("por punto", ""), ("SC-9", "SC-91"),
                     ("D01", "D02"), ("4800000", "480000000"), ("precio unitario", "monto pagado"),
                     ("según contrato", "y total del contrato"), ("06-16", "06-15")):
            with self.subTest(cambio=b), self.assertRaises(ValueError):
                verificar("EP", datos, RESPUESTA.replace(a, b))

    def test_la_unidad_del_plan_y_la_del_hecho_conservan_el_denominador(self):
        datos = ep.calcular(ep.BASE)
        paso = dict(solicitud=dict(herramienta="conciliar_estado_pago", referencia="E1", argumentos={}),
                    datos={"EP": datos})
        hechos = {"1": verificar("EP", datos, RESPUESTA)}
        for unidad in ("CLP por punto", "CLP/punto", "CLP / punto", "CLP por cada punto", "CLP por m²", "USD/punto"):
            with self.subTest(unidad=unidad):
                meta = dict(PRECIO, id="O1", unidad=unidad)
                estado = suficiencia.evaluar([meta], [paso], ["1"], hechos, RESPUESTA)[0]["estado"]
                self.assertEqual(estado, "confirmada" if unidad.startswith("CLP") and "punto" in unidad else "sin_hecho")

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_p01_y_p14_en_el_mismo_corte(self):
        caso = test_actas_grail.Citas()
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        for f in ep.BASE:
            caso.acta(f"Centro Médico\n{f['folio']} | {f['corte']} | {f['asunto']}\nPartida vinculada: INST\n\n{f['texto']}")
        caso.proyectar()
        previo = dict(objetivo="Valor del subcontrato de instalaciones", herramientas=["buscar_grail"],
                      indicador="subcontrato_clp", partida="INST", unidad="CLP", referente="subcontrato")
        turnos = [plan(previo), conforme(), llamadas(peticion("g", "buscar_grail", entidad="INST",
                  consulta="subcontrato", modo="document")),
                  fin("Monto del subcontrato SC-9 de INST por 480000000 CLP, folio D01 [E1]."),
                  plan(PRECIO), conforme(), llamadas(peticion("p", "conciliar_estado_pago", partida="INST")),
                  fin(RESPUESTA)]
        with patch("gateway.opciones", return_value=[dict(id="deepseek")]), patch("gateway.turno", side_effect=turnos):
            for pregunta in ("¿Cuál es el valor del subcontrato?", PREGUNTA):
                chat = caso.escribir("chat", pregunta=pregunta, proveedor="deepseek",
                                     consentimiento=True, compartir_texto=True)["chat"]
                self.assertFalse(chat[-1]["parcial"])
                self.assertEqual([m["estado"] for m in chat[-1]["suficiencia"]], ["confirmada"])
        self.assertEqual(len(chat), 2)
        self.assertEqual(chat[0]["cursor"], chat[1]["cursor"])
        self.assertEqual(chat[-1]["conclusion"], RESPUESTA)
        self.assertEqual([(f["folio"], f["ref"]) for f in chat[-1]["citas_actas"]], [("D01", "F4")])
