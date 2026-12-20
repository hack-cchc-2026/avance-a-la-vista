"""E250-11. Balance físico, guías, valorización y citas del turno de obra."""
import importlib.util
import json
import unittest
from unittest.mock import patch

import agente_obra_nativo
import gestion
import harness
import inventario
import suficiencia
import test_actas_grail
from test_harness import conforme, fin, llamadas, peticion
from test_mvp import file
from test_suficiencia import plan

HERRAMIENTA = "conciliar_inventario"
PARTIDA = dict(codigo="ACERO", unidad="t", cantidad=200, precio=1)


def fila(folio, asunto, texto, dia=16):
    return dict(folio=folio, asunto=asunto, texto=texto, corte=f"2026-06-{dia}",
                evento=100*dia+int(folio[1:]), ref="F4", restringida=False)


PRECIO = fila("D01", "Compras · OC-A", "Precio neto de 950.000 CLP por tonelada. La orden considera 200 t.")
RECEPCION = fila("D02", "Recepción · consolidado",
                 "Las guías de las cuatro semanas suman 180 t de ACERO. El saldo inicial era cero.")
PATIO = fila("D03", "Bodega · inventario", "Conteo al cierre del patio principal, 20 t disponibles.")
CUBICACION = fila("D04", "Oficina técnica · cubicación", "Las armaduras del alcance original justifican "
                  "135 t incorporadas y 3 t de merma admisible.")
ADICIONAL = fila("D05", "Planos · revisión C", "La medición firmada acredita 6 t instaladas, "
                 "fuera de la cubicación original. Sustituye revisión B.")
SEGREGADO = fila("D06", "Calidad · NC-17", "Segregadas 5 t de barras en jaula exterior. "
                 "No se incluyen en las 20 t del patio ni en la merma.")
RESERVA = fila("D07", "Correo · logística", "Se pidió un camión para transferir hasta 8 t a otra obra.")
REGLA = fila("D10", "Administración · control", "Solo se concilian movimientos con guía recibida o medición firmada.")
BASE = [PRECIO, RECEPCION, PATIO, CUBICACION, ADICIONAL, SEGREGADO, RESERVA, REGLA]
SALIDA = fila("E01", "Transporte · GD-88", "Guía firmada de salida de 8 t de barras hacia obra Cordillera. "
              "Falta el acuse de la obra receptora.", 17)
ACUSE = fila("E02", "Cordillera · acuse GD-88", "Se reciben completas las 8 t consignadas en GD-88. "
             "La recepción corresponde a la misma carga despachada, sin devolución.", 18)
RECUENTO = fila("E03", "Auditoría · recuento", "Segundo conteo independiente. Patio principal 20 t y "
                "jaula NC-17 con 5 t. No se encontró otro vale firmado.", 19)


def calcular(filas, partida=PARTIDA):
    return inventario.conciliar(partida, dict(estado="verificada", evidencias=filas))


class Balance(unittest.TestCase):
    def test_cada_fase_se_acredita_sin_usar_el_programa_como_consumo(self):
        filas = [*BASE, fila("D08", "Terreno · parte", "Se imputó la totalidad de las salidas a instalación."),
                 fila("D09", "Planos · revisión B", "Archivo histórico. " + ADICIONAL["texto"].replace("6 t", "8 t"))]
        for evento, despachado, recibido, saldo in ((None, 0, 0, 11), (SALIDA, 8, 0, 11),
                                                     (ACUSE, 8, 8, 3), (RECUENTO, 8, 8, 3)):
            if evento:
                filas.insert(0, evento)
            r = calcular(filas)
            self.assertEqual(r["estado"], "conciliado")
            self.assertEqual((r["salida_patio"], r["previsto"], r["exceso_inicial"]), (160, 138, 22))
            self.assertEqual((r["incorporado"], r["merma_admisible"], r["adicional"], r["segregado"]), (135, 3, 6, 5))
            self.assertEqual((r["precio_unitario_clp"], r["exceso_inicial_clp"]), (950000, 20900000))
            self.assertEqual((r["reserva"], r["pendiente_antes_traslados"]), (8, 11))
            self.assertEqual((r["despachado"], r["traslado_conciliado"]), (despachado, recibido))
            self.assertEqual((r["pendiente"], r["pendiente_clp"]), (saldo, saldo*950000))
            self.assertEqual(r["corte"], (evento or RECEPCION)["corte"])
            self.assertEqual("recuento" in r["fuentes"], evento is RECUENTO)
            self.assertEqual(r["fuentes"]["adicional"]["folio"], "D05")
            self.assertTrue(r["diferencia_abierta"])
            self.assertFalse(r["causa_acreditada"] or r["merma_real_medida"] or r["autoriza_baja"])
            self.assertTrue(any("Diferencia abierta" in a for a in r["alertas"]))
            if evento:
                self.assertEqual(r["guias"]["GD-88"]["estado"], "recibida" if recibido else "sin_acuse")

    def test_no_duplicar_guias_ni_acumulados_aunque_cambie_el_folio(self):
        copias = [dict(SALIDA, folio="X11", evento=4000), dict(ACUSE, folio="X12", evento=4001)]
        filas = [*copias, *BASE, SALIDA, ACUSE, RECEPCION, ADICIONAL, SEGREGADO, RECUENTO]
        for orden in (filas, filas[::-1]):
            r = calcular(orden)
            self.assertEqual((r["despachado"], r["traslado_conciliado"], r["pendiente"]), (8, 8, 3))
            self.assertEqual(r["fuentes"]["salida_GD-88"]["folio"], "E01")
            self.assertEqual(r["fuentes"]["acuse_GD-88"]["folio"], "E02")
            self.assertIn("Documento repetido", str(r["alertas"]))
        otra = fila("X13", "Transporte · GD-90", "Guía firmada de salida de 3 t hacia obra Costa.", 17)
        r = calcular([*filas, otra])
        self.assertEqual((r["despachado"], r["traslado_conciliado"], r["pendiente"]), (11, 8, 3))
        acuse = fila("X14", "Costa · acuse GD-90", "Se reciben las 3 t consignadas en GD-90.", 19)
        r = calcular([*filas, otra, acuse])
        self.assertEqual((r["traslado_conciliado"], r["pendiente"]), (11, 0))
        self.assertFalse(r["diferencia_abierta"])

    def test_precio_documental_variable_y_ausente(self):
        for precio in (880000, 1050000):
            compra = dict(PRECIO, texto=f"Precio neto de {precio} CLP por t.")
            r = calcular([compra, *BASE[1:], SALIDA, ACUSE])
            self.assertEqual((r["exceso_inicial_clp"], r["pendiente_clp"]), (22*precio, 3*precio))
        for compra in (dict(PRECIO, texto="Precio de 33 CLP por kg."), dict(PRECIO, restringida=True)):
            r = calcular([compra, *BASE[1:]])
            self.assertEqual(r["pendiente"], 11)
            self.assertNotIn("pendiente_clp", r)
            self.assertNotIn("precio_unitario_clp", r)

    def test_otra_unidad_cantidades_orden_y_saldo_inicial(self):
        filas = [
            fila("A21", "Compras: OC-B", "Precio unitario de 1500 CLP por kilogramo."),
            fila("A22", "Recepción: pesaje", "Total recibido: 350 kg de MALLA. Saldo inicial: 5 kg."),
            fila("A23", "Bodega: cierre", "Inventario de patio, 50 kg disponibles."),
            fila("A24", "Oficina técnica: cubicación", "Las mallas justifican 260 kg incorporados y 10 kg de merma admisible."),
            fila("A25", "ITO: anexo", "Medición firmada confirma 20 kg instalados fuera del alcance original."),
            fila("A26", "Calidad: NC-32", "Segregados 5 kg. No se incluyen en los 50 kg del patio ni en la merma."),
            fila("A27", "Transporte: GD-46", "Guía firmada de salida de 6 kg hacia obra Estación.", 17),
            fila("A28", "Estación: acuse GD-46", "Se reciben los 6 kg consignados en GD-46.", 18), REGLA,
        ]
        r = calcular(filas, dict(codigo="MALLA", unidad="kg", cantidad=400))
        self.assertEqual((r["orden"], r["unidad"], r["nc"]), ("OC-B", "kg", "NC-32"))
        self.assertEqual((r["salida_patio"], r["exceso_inicial"], r["pendiente"], r["pendiente_clp"]), (305, 35, 4, 6000))

    def test_no_completar_ausencias_ni_mezclar_cortes_unidades_o_borradores(self):
        for falta in (RECEPCION, PATIO, CUBICACION, ADICIONAL, SEGREGADO, REGLA):
            filas = [x for x in BASE if x != falta]
            for reemplazo in (dict(falta, restringida=True), dict(falta, asunto=falta["asunto"]+" · borrador")):
                self.assertEqual(calcular([*filas, reemplazo])["estado"], "incompleto")
        for f, nuevo in ((ADICIONAL, dict(ADICIONAL, texto=ADICIONAL["texto"].replace("firmada", "sin firma"))),
                         (RECEPCION, dict(RECEPCION, texto="Las guías suman 180 t.")),
                         (PATIO, dict(PATIO, corte="2026-06-15")),
                         (SEGREGADO, dict(SEGREGADO, texto=SEGREGADO["texto"].replace("5 t", "5 kg")))):
            r = calcular([nuevo if x == f else x for x in BASE])
            self.assertNotIn("pendiente", r)
        for estado in ("pendiente", "inconsistente", "no_disponible", "desactualizada"):
            r = inventario.conciliar(PARTIDA, dict(estado=estado, evidencias=BASE))
            self.assertEqual(r["estado"], estado)
            self.assertNotIn("pendiente", r)

    def test_conflictos_de_cantidad_destino_acuse_fecha_y_recuento(self):
        for otro in (dict(SALIDA, texto=SALIDA["texto"].replace("8 t", "9 t")),
                     dict(ACUSE, texto=ACUSE["texto"].replace("8 t", "7 t")),
                     dict(ACUSE, asunto="Sur · acuse GD-88"), dict(ACUSE, corte="2026-06-16"),
                     dict(PRECIO, texto="Precio neto de 33 CLP por t."),
                     dict(RECUENTO, texto=RECUENTO["texto"].replace("5 t", "4 t"))):
            r = calcular([*BASE, SALIDA, otro])
            self.assertEqual(r["estado"], "contradiccion")
            self.assertNotIn("pendiente", r)
        self.assertEqual(calcular([*BASE, ACUSE])["faltantes"], ["salida_GD-88"])
        for guia in (dict(SALIDA, asunto="Transporte · borrador GD-88"), dict(SALIDA, restringida=True)):
            self.assertEqual(calcular([*BASE, guia])["despachado"], 0)


class Citas(unittest.TestCase):
    def test_recepcion_de_la_guia_no_es_el_ingreso_acumulado_de_origen(self):
        for con_acuse in (False, True):
            datos = calcular([*BASE, SALIDA] + ([ACUSE] if con_acuse else []))
            fuente = {"1": dict(codigo="INV", datos=datos)}
            for falsa in ("En Cordillera se recibieron 180 t", "En destino se recibieron 180 t",
                          "Se recibieron 180 t por GD-88", "Se recibieron 8 t en Costa", "Costa recibió 8 t"):
                with self.subTest(falsa=falsa, acuse=con_acuse), self.assertRaises(ValueError):
                    harness.verificar(falsa + " [E1].", fuente)
            harness.verificar("Se recibieron 180 t en la obra de origen [E1].", fuente)
            for frase in ("En Cordillera se recibieron 8 t", "Cordillera recibió 8 t",
                          "Se recibieron 8 t en destino", "Recibidas por GD-88 8 t"):
                with self.subTest(frase=frase, acuse=con_acuse):
                    if con_acuse:
                        hechos = {}
                        harness.verificar(frase + " [E1].", fuente, hechos)
                        self.assertEqual(hechos["1"][0]["indicador"], "traslado_conciliado")
                    else:
                        with self.assertRaises(ValueError):
                            harness.verificar(frase + " [E1].", fuente)
            if not con_acuse:
                with self.assertRaises(ValueError):
                    harness.verificar("La recepción en Cordillera está acreditada [E1].", fuente)
                harness.verificar("No se acreditó la recepción en Cordillera [E1].", fuente)
                harness.verificar("La recepción en Cordillera sigue pendiente [E1].", fuente)
                harness.verificar("Pide el acuse de recepción en destino correspondiente a esa guía [E1].", fuente)
                harness.verificar("Falta acreditar la recepción en Cordillera mediante el acuse [E1].", fuente)
            else:
                harness.verificar("Recepción en destino Cordillera acreditada mediante acuse E02 [E1]. "
                                  "Se sustenta en la recepción en destino, no en la reserva del camión [E1].", fuente)

    def test_revision_de_la_obra_no_es_tonelaje(self):
        datos = dict(calcular([*BASE, SALIDA]), fuente=dict(obra=1, revision=4))
        fuente = {"1": dict(codigo="INV", datos=datos)}
        texto = "Traslado conciliado 0 t [E1]. Corte 2026-06-17, revisión 4 [E1]."
        hechos = {}
        harness.verificar(texto, fuente, hechos)
        self.assertEqual([h["indicador"] for h in hechos["1"]], ["traslado_conciliado"])
        for otra in ("5", "4 t", "4.000", "4 CLP"):
            with self.subTest(otra=otra), self.assertRaises(ValueError):
                harness.verificar(texto.replace("revisión 4", "revisión " + otra), fuente)
        del datos["fuente"]
        with self.assertRaises(ValueError):
            harness.verificar(texto, fuente)

    def test_guia_como_folio_exige_movimiento_correcto_sin_sumar_otra_guia(self):
        datos = calcular([*BASE, SALIDA, ACUSE])
        meta = dict(objetivo="Conciliar el traslado", indicador="traslado_conciliado", folio="GD-88")
        self.assertTrue(inventario.corresponde(meta, datos))
        self.assertTrue(inventario.corresponde(dict(meta, indicador="pendiente"), datos))
        for cambio in (dict(indicador="recibido"), dict(folio="GD-89"), dict(folio="D02")):
            self.assertFalse(inventario.corresponde(dict(meta, **cambio), datos))
        otra = fila("X13", "Transporte · GD-90", "Guía firmada de salida de 3 t hacia obra Costa.", 17)
        acuse = fila("X14", "Costa · acuse GD-90", "Se reciben las 3 t consignadas en GD-90.", 19)
        doble = calcular([*BASE, SALIDA, ACUSE, otra, acuse])
        with self.assertRaises(ValueError):
            harness.verificar("En Cordillera se recibieron 11 t [E1].", {"1": dict(codigo="INV", datos=doble)})
        self.assertFalse(inventario.corresponde(meta, doble))
        self.assertFalse(inventario.corresponde(dict(meta, indicador="despachado"), doble))

    def test_separar_conceptos_incluso_si_coinciden_ambas_cantidades(self):
        datos = calcular([*BASE, SALIDA, ACUSE, RECUENTO])
        fuente = {"1": dict(codigo="INV", datos=datos)}
        texto = ("El exceso inicial sobre lo previsto fue de 22 t [E1]. Merma admisible de 3 t según D04 [E1]. "
                 "Por GD-88 se pueden conciliar 8 t [E1]. Tras el recuento E03 quedan pendientes 3 t, "
                 "equivalentes a $2.850.000 [E1]. No hay evidencia de sustracción [E1].")
        hechos = {}
        self.assertEqual(harness.verificar(texto, fuente, hechos), ["1"])
        self.assertEqual([h["ruta"] for h in hechos["1"]], ["/exceso_inicial", "/merma_admisible",
                         "/traslado_conciliado", "/pendiente", "/pendiente_clp"])
        for falsa in ("Salida del patio 135 t", "Saldo pendiente 11 t", "Segregado 20 t", "Saldo 3 kg",
                      "Pendiente 3 CLP", "Pendiente 2.850.000 USD", "Merma admisible 3 t según E03",
                      "Recibido 180 t según D04", "Recibido 180 t el 2026-06-19 según D02",
                      "GD-98", "Recuento E08", "Precio OC-B", "La merma real fue de 3 t",
                      "Traslado conciliado de 8 t según E01", "Saldo 3 t al 2026-06-16 según D02",
                      "Son dos envíos", "No quedan 3 t", "Hubo sustracción", "Se robaron las barras",
                      "Saldo sin aclarar de 3 t por robo", "Autorizo la baja", "Autoriza la baja", "Cierra la auditoría"):
            with self.subTest(falsa=falsa), self.assertRaises(ValueError):
                harness.verificar(falsa + " [E1].", fuente)

    def test_tras_el_acuse_el_subtotal_solo_no_responde_por_el_saldo(self):
        datos = calcular([*BASE, SALIDA, ACUSE, RECUENTO])
        fuente = {"1": dict(codigo="INV", datos=datos)}
        parcial = "Tras el recuento, antes de descontar traslados, quedan por aclarar 11 t [E1]."
        with self.assertRaisesRegex(ValueError, "saldo pendiente actual"):
            harness.verificar(parcial, fuente)
        harness.verificar(parcial + " Saldo pendiente actual de 3 t [E1].", fuente)
        sin_acuse = {"2": dict(codigo="INV", datos=calcular([*BASE, SALIDA]))}
        harness.verificar("Antes de descontar traslados quedaban pendientes 11 t [E2].", sin_acuse)
        with self.assertRaisesRegex(ValueError, "saldo pendiente actual"):
            harness.verificar(parcial + " Saldo pendiente de 11 t [E2].", {**fuente, **sin_acuse})

    def test_desglose_completo_cada_cifra_con_su_hecho(self):
        datos = calcular([*BASE, SALIDA, ACUSE, RECUENTO])
        fuente = {"1": dict(codigo="INV", datos=datos)}
        frases = ["Saldo inicial 0 t", "Recibidas 180 toneladas", "Quedan disponibles en patio 20 t",
                  "Incorporadas 135 t", "Merma admisible de 3 t", "Cubicación prevista con merma admisible 138 t",
                  "Salieron del patio 160 t", "La salida del patio excede lo previsto en 22 t",
                  "Adicional de 6 t", "Segregadas 5 t en NC-17", "Reserva de hasta 8 t",
                  "Antes de descontar traslados quedaban pendientes 11 t", "Despachadas 8 t",
                  "Traslado conciliado 8 t según E02", "Saldo pendiente de 3 t",
                  "Precio unitario de 950.000 CLP", "Exceso inicial por 20900000 CLP", "Saldo de 2850000 CLP"]
        hechos = {}
        harness.verificar(" ".join(s + " [E1]." for s in frases), fuente, hechos)
        self.assertEqual({h["indicador"] for h in hechos["1"]}, set(inventario.INDICADORES))

    def test_salida_sola_no_permite_atribuir_recepcion(self):
        datos = calcular([*BASE, SALIDA])
        fuente = {"1": dict(codigo="INV", datos=datos)}
        for falsa in ("La guía GD-88 acredita la recepción", "Traslado conciliado de 8 t",
                      "Ya se puede descontar el traslado", "Hay acuse", "Pendiente 3 t", "Traslado E02"):
            with self.subTest(falsa=falsa), self.assertRaises(ValueError):
                harness.verificar(falsa + " [E1].", fuente)
        texto = ("La guía GD-88 acredita la salida de 8 t [E1]. Falta el acuse del destino [E1]. "
                 "Traslado conciliado de 0 t [E1]. Siguen pendientes 11 t [E1].")
        hechos = {}
        refs = harness.verificar(texto, fuente, hechos)
        paso = dict(solicitud=dict(herramienta=HERRAMIENTA, referencia="E1", argumentos=dict(partida="ACERO")),
                    datos={"INV": datos})
        meta = dict(id="O1", objetivo="Traslado con acuse", herramientas=[HERRAMIENTA], indicador="traslado_conciliado")
        for filtro in ({}, dict(identificador="GD-88"), dict(folio="D10"), dict(folio="E01"), dict(fecha="2026-06-17")):
            r = suficiencia.evaluar([dict(meta, **filtro)], [paso], refs, hechos, texto)
            self.assertEqual(r[0]["estado"], "confirmada")
        for filtro in (dict(identificador="GD-32"), dict(folio="D04"), dict(unidad="kg"),
                       dict(partida="OTRA"), dict(fecha="2026-06-16"), dict(indicador="reserva"), dict(historica=True)):
            r = suficiencia.evaluar([dict(meta, **filtro)], [paso], refs, hechos, texto)
            self.assertNotEqual(r[0]["estado"], "confirmada")


@unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
class Chat(unittest.TestCase):
    @patch("gateway.opciones", return_value=[dict(id="deepseek")])
    def test_aislamiento_anulacion_y_traza_del_chat_sin_compartir_fragmentos(self, _):
        caso = test_actas_grail.Citas()
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        for p in caso.obra["partidas"]:
            p.update(unidad="t", cantidad=200)
        for oid in (1, 2):
            caso.api("obra", dict(accion="guardar", obra=caso.obra, id=oid, revision=1))
        caso.ctx["revision"] = 2
        ids = {}
        for f in [*BASE, SALIDA, ACUSE, RECUENTO]:
            texto = f"{f['folio']} | {f['corte']} | {f['asunto']}\nPartida vinculada: INST\n{f['texto']}"
            doc = file("control.txt", texto.replace("ACERO", "INST").encode())
            v = caso.escribir("acta", corte=f["corte"], archivo=doc)
            ids[f["folio"]] = v["registros"][0]["id"]

        def consultar(oid=1, partida="INST"):
            catalogo, _ = agente_obra_nativo.capacidades(caso.sid, oid, 2)
            self.assertFalse(catalogo[HERRAMIENTA].validar(dict(partida="INST", precio=99)))
            return catalogo[HERRAMIENTA].ejecutar(partida=partida)

        self.assertEqual(consultar()["estado"], "pendiente")
        caso.proyectar()
        self.assertNotIn("pendiente", consultar(partida="BOM"))
        self.assertNotIn("pendiente", consultar(oid=2))
        with self.assertRaises(gestion.Acceso):
            agente_obra_nativo.capacidades(caso.sid, 1, 1)
        meta = dict(objetivo="Balance físico", partida="INST", herramientas=[HERRAMIENTA], indicador="pendiente")
        turnos = [plan(meta), conforme(), llamadas(peticion("a", HERRAMIENTA, partida="INST")),
                  fin("Saldo pendiente 3 t [E1]. El saldo equivale a 2850000 CLP [E1].")]
        with patch("gateway.turno", side_effect=turnos) as modelo:
            chat = caso.escribir("chat", pregunta="¿Qué diferencia queda?", proveedor="deepseek",
                                 consentimiento=True, compartir_texto=False)["chat"][-1]
        self.assertFalse(chat["parcial"])
        self.assertEqual(chat["suficiencia"][0]["estado"], "confirmada")
        self.assertIn("Unidad física de INST en la ficha: t.", modelo.call_args_list[0].args[1][-1]["content"])
        self.assertEqual(chat["pregunta"], "¿Qué diferencia queda?")
        self.assertNotIn("Guía firmada de salida de", str(modelo.call_args_list))
        self.assertNotIn("La recepción corresponde", str(chat))
        self.assertEqual({f["folio"]: f["acta"] for f in chat["citas_actas"]}, ids)
        self.assertEqual({f["ref"] for f in chat["citas_actas"]}, {"F3"})
        inv = json.loads(chat["pasos"][0]["dato"])["INV"]
        self.assertEqual(inv["fuente"]["obra"], 1)
        self.assertEqual(inv["pendiente_clp"], 2850000)
        caso.escribir("anulacion", acta=ids["E02"], motivo="Acuse retirado")
        self.assertNotIn("pendiente", consultar())
        caso.proyectar()
        self.assertEqual(consultar()["pendiente"], 11)
        # La anulación obliga a calcular de nuevo. El historial no puede reinyectar
        # el saldo anterior ni el texto de la recepción que lo justificaba.
        nueva = "Saldo pendiente 11 t [E1]. El saldo equivale a 10450000 CLP [E1]."
        with patch("gateway.turno", side_effect=[*turnos[:-1], fin(nueva)]) as modelo:
            actual = caso.escribir("chat", pregunta="¿Y ahora?", proveedor="deepseek",
                                   consentimiento=True, compartir_texto=False)["chat"][-1]
        self.assertFalse(actual["parcial"])
        self.assertNotEqual(actual["cursor"], chat["cursor"])
        self.assertEqual(actual["conclusion"], nueva)
        self.assertNotIn("E02", {f["folio"] for f in actual["citas_actas"]})
        for restringido in (chat["conclusion"], ACUSE["texto"], "2850000"):
            self.assertNotIn(restringido, str(modelo.call_args_list))
