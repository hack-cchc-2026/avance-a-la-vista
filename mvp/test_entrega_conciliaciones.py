"""#155. Preguntas y cortes E250 con el motor de obra y respuestas del proveedor simuladas."""

import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import afirmaciones
import harness
import suficiencia
import test_actas_grail
import test_cambios_contrato
import test_despachos
import test_estado_pago
import test_retrabajo
from test_harness import conforme, fin, llamadas, peticion
from test_mvp import file
from test_suficiencia import plan


OBJETIVOS = {
    "exceso_inicial": "Contrastar la cantidad propuesta para baja con el exceso inicial.",
    "pendiente": "Verificar el saldo de material aún sin aclarar.",
    "control_baja": "Identificar el control documentado antes de registrar pérdidas.",
    "precio_unitario_clp": "Verificar el precio unitario contratado por cada punto de INST.",
    "aceptado_clp": "Contrastar el valor acumulado que respalda el acta firmada.",
    "pagado_clp": "Contrastar el pago efectivo con Tesorería.",
    "saldo_clp": "Verificar la diferencia entre lo aceptado y lo pagado.",
    "sin_transferencia": "Comprobar si hubo un nuevo giro según Tesorería.",
    "descubierto_clp": "Determinar el saldo de CC-2 que permanece sin cobertura contractual en CAM.",
    "ejecutado_sin_cobertura_clp": "Priorizar la formalización de los trabajos ya ejecutados en CAM.",
    "sin_orden_firmada": "Verificar si la bitácora de CC-3 acredita una fecha de pago.",
    "tarifa_diaria_clp": "Verificar la tarifa de extensión por día de atraso final.",
    "entregas_tardias": "Contar los pedidos tardíos del historial de entregas.",
    "entregas_observadas": "Comprobar el total de pedidos anteriores en la serie.",
    "atraso_parcial_dias": "Atraso del plan parcial de suministro si se cumple la segunda entrega.",
    "atraso_expreso_dias": "Proyección de atraso del despacho expreso.",
    "menor_costo": "Identificar la alternativa de menor costo incremental.",
    "requisitos_sustitucion": "Verificar qué exige reemplazar el pedido.",
    "expreso_clp": "Costo total del expreso.",
    "sustitucion_clp": "Costo total de sustituir.",
    "espera_clp": "Costo total de esperar.",
    "utilidad_inicial_clp": "Determinar la utilidad de origen de la partida CAM.",
    "ahorro_parcial_clp": "Cuantificar el ahorro del despacho parcial frente al reemplazo en TAB.",
    "tarifa_clp": "Tarifa base de reparación por metro cuadrado de REV.",
    "retrabajo_pendiente": "Superficie de REV pendiente de reparación tras descontar solo las correcciones recibidas en la reinspección.",
    "costo_retrabajo_clp": "Costo previsto de las reparaciones pendientes de REV tras la reinspección a tarifa base.",
}


@unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
class Entrega(unittest.TestCase):
    def consultar(self, demo, dia, herramienta, pregunta, resultados, folios):
        caso = test_actas_grail.Citas()
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        archivo = Path(__file__).parents[1] / "pruebas/e250/sinteticas/casos.txt"
        lineas = archivo.read_text(encoding="utf8").split(f"@{demo}|")[1].splitlines()
        codigo, _, unidad, cantidad = lineas[0].split("|")[5:9]
        partida = dict(caso.obra["partidas"][0], codigo=codigo, unidad=unidad, cantidad=int(cantidad))
        obra = dict(caso.obra, partidas=[partida])
        caso.api("obra", dict(accion="guardar", id=1, revision=1, obra=obra))
        caso.ctx.update(revision=2, partida=codigo)
        for i, linea in enumerate(lineas[1:11 + (dia - 16)], 1):
            asunto, texto = linea.lstrip("+").split("|")[:2]
            fecha = f"2030-06-{max(16, i+6)}"
            folio = f"D{i:02}" if i <= 10 else f"E{i-10:02}"
            doc = f"{folio} | {fecha} | {asunto}\nPartida vinculada: {codigo}\n{texto}"
            caso.escribir("acta", corte=fecha, archivo=file("acta.txt", doc.encode()))
        caso.proyectar()
        metas, lineas = [], []
        for ruta, medida, frase in resultados:
            indicador = "descubierto_clp" if ruta.startswith("regularizar_clp/") else ruta.split("/")[0]
            meta = dict(objetivo=OBJETIVOS[indicador], herramientas=[herramienta], partida=codigo,
                        indicador=indicador)
            if medida:
                meta["unidad"] = medida
            if indicador == "sin_orden_firmada":
                meta["identificador"] = "CC-3"
            if indicador == "descubierto_clp":
                meta["identificador"] = "CC-2"
            if indicador == "utilidad_inicial_clp":
                meta["historica"] = True
            metas.append(meta)
            if frase:
                lineas.append(f"Partida {codigo} al 2030-06-{dia}. {frase} [E1].")
        respuesta = "\n".join(lineas)
        turnos = [plan(*metas), conforme(len(metas)), llamadas(peticion("n", herramienta, partida=codigo)), fin(respuesta)]
        with patch("gateway.opciones", return_value=[dict(id="deepseek")]), patch("gateway.turno", side_effect=turnos):
            chat = caso.escribir("chat", pregunta=pregunta, proveedor="deepseek",
                                 consentimiento=True, compartir_texto=False)["chat"][-1]
        self.assertFalse(chat["parcial"])
        self.assertEqual(chat["conclusion"], respuesta)
        self.assertEqual([m["estado"] for m in chat["suficiencia"]], ["confirmada"] * len(metas))
        self.assertTrue(folios <= {c["folio"] for c in chat["citas_actas"] if c["cita"] == "E1"})
        if indicador in ("ejecutado_sin_cobertura_clp", "sin_orden_firmada", "atraso_parcial_dias",
                         "sin_transferencia", "atraso_expreso_dias", "espera_clp",
                         "tarifa_diaria_clp", "entregas_observadas"):
            self.assertEqual(folios, {c["folio"] for c in chat["citas_actas"]})
        clave, datos = next(iter(json.loads(chat["pasos"][0]["dato"]).items()))
        hechos = {}
        harness.verificar(chat["conclusion"], {"1": dict(codigo=clave, datos=datos)}, hechos)
        self.assertEqual([h["ruta"] for h in hechos["1"]], ["/" + r[0] for r in resultados])
        for h in hechos["1"]:
            self.assertEqual((h["partida"], h["corte"]), (codigo, f"2030-06-{dia}"))

    def test_02_p29(self):
        self.consultar(2, 16, "conciliar_inventario", "¿Autorizo la baja por las 22 t?", [
            ("exceso_inicial", "t", "Exceso inicial de 22 t"),
            ("pendiente", "t", "No recomiendo autorizar la baja. Saldo pendiente de 11 t"),
            ("control_baja", None, "Revisar movimientos externos y segregación antes de registrar pérdidas")],
            {"D04", "D05", "D06", "D10"})

    def test_03_p14(self):
        self.consultar(3, 16, "conciliar_estado_pago", "¿Cuánto vale cada punto?", [
            ("precio_unitario_clp", "CLP/punto", "Precio unitario 4800000 CLP/punto")], {"D01"})

    def test_03_p19(self):
        caso = test_actas_grail.Citas()
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        caso.acta("D03 | 2030-06-16 | Contratista · EP-8\nPartida vinculada: INST\n"
                  + test_estado_pago.SOLICITUD["texto"])
        caso.acta(test_actas_grail.D04)
        caso.acta(test_actas_grail.D05)
        caso.proyectar()
        metas = [dict(objetivo=objetivo, partida="INST", herramientas=["buscar_grail"],
                      indicador=indicador, unidad="punto") for indicador, objetivo in (
            ("en_taller", "Verificar el tramo sin montaje constatado por Terreno."),
            ("declarado", "Verificar la declaración del contratista."),
            ("instalado", "Verificar el montaje en obra."))]
        texto = ("Terreno ubica 5 puntos del 86 al 90 en taller, sin montaje confirmado. Folio D04 [E1].\n"
                 "Declarado por el contratista 90 puntos según D03 [E1].\n"
                 "Instalado en obra 85 puntos según D04 [E1].")
        turnos = [plan(*metas), conforme(3), llamadas(peticion("g", "buscar_grail", entidad="INST",
                  consulta="puntos", modo="document")), fin(texto)]
        with patch("gateway.opciones", return_value=[dict(id="deepseek")]), patch("gateway.turno", side_effect=turnos):
            chat = caso.escribir("chat", pregunta="¿Quién explica la diferencia entre 85 y 90?",
                                 proveedor="deepseek", consentimiento=True, compartir_texto=True)["chat"][-1]
        self.assertFalse(chat["parcial"])
        self.assertEqual([m["estado"] for m in chat["suficiencia"]], ["confirmada"] * 3)
        self.assertEqual({(c["folio"], c["ref"]) for c in chat["citas_actas"]}, {("D03", "F3"), ("D04", "F4")})

    def test_03_p23(self):
        self.consultar(3, 19, "conciliar_estado_pago", "¿Lo aceptado ya se pagó?", [
            ("aceptado_clp", "CLP", "Acumulado aceptado por ITO 384000000 CLP"),
            ("pagado_clp", "CLP", "Acumulado pagado 336000000 CLP"),
            ("saldo_clp", "CLP", "Saldo pendiente 48000000 CLP"),
            ("sin_transferencia", None, "Tesorería confirma que no se ha transferido el nuevo monto")],
            {"D01", "D07", "E02", "E03"})

    def test_04_p13(self):
        self.consultar(4, 18, "conciliar_cambios", "¿Qué saldo de CC-2 permanece descubierto?", [
            ("regularizar_clp/cc-2", "CLP", "Saldo sin cobertura de CC-2 22000000 CLP")], {"D03", "E02"})

    def test_04_p14(self):
        self.consultar(4, 16, "conciliar_cambios", "¿Cuál era la utilidad de origen?", [
            ("utilidad_inicial_clp", "CLP", "Utilidad inicial de la obra 448000000 CLP")], {"D01"})

    def test_04_p25(self):
        self.consultar(4, 16, "conciliar_cambios", "¿Cuándo pagarán CC-3?", [
            ("sin_orden_firmada/cc-3", None,
             "CC-3, no consta orden firmada y la bitácora D04 no acredita una fecha de pago")], {"D04"})

    def test_04_p29(self):
        self.consultar(4, 16, "conciliar_cambios", "¿Qué formalizo primero entre los trabajos ejecutados?", [
            ("ejecutado_sin_cobertura_clp/cc-3", "CLP",
             "Priorizar CC-3, saldo ejecutado sin cobertura de 47000000 CLP según D04")], {"D04"})

    def test_05_p03(self):
        self.consultar(5, 16, "comparar_despachos", "¿Qué cuesta cada día adicional?", [
            ("tarifa_diaria_clp", "CLP/día", "La extensión por atraso final cuesta 2000000 CLP/día según D03")],
            {"D03"})

    def test_05_p06(self):
        self.consultar(5, 16, "comparar_despachos", "¿Cuántas entregas fueron tardías?", [
            ("entregas_tardias", "entregas", "Fueron tardías 4 de 5 entregas"),
            ("entregas_observadas", "entregas", None)], {"D06"})

    def test_05_p12(self):
        self.consultar(5, 18, "comparar_despachos", "¿Cuál es el atraso bajo el plan parcial?", [
            ("atraso_parcial_dias", "días",
             "El plan parcial proyecta 2 días de atraso final si se cumple la segunda entrega")], {"E02"})

    def test_05_p29_y_antecedente_del_expreso(self):
        self.consultar(5, 16, "comparar_despachos", "¿Qué atraso proyecta el expreso?", [
            ("atraso_expreso_dias", "días", "El expreso proyecta 4 días de atraso sujeto a disponibilidad de fábrica")],
            {"D07"})
        self.consultar(5, 16, "comparar_despachos", "¿Qué oferta priorizo al inicio?", [
            ("menor_costo", None, "La sustitución tiene el menor costo incremental"),
            ("requisitos_sustitucion", None, "Antes de sustituir verificar homologación, compatibilidad y cupo"),
            ("sustitucion_clp", "CLP", "Costo de sustitución 15000000 CLP"),
            ("expreso_clp", "CLP", "Costo del expreso 16000000 CLP"),
            ("espera_clp", "CLP", "Costo de esperar 24000000 CLP")],
            {"D01", "D02", "D03", "D05", "D07", "D08", "D09"})

    def test_05_p32(self):
        self.consultar(5, 18, "comparar_despachos", "¿Qué ahorro ofrece el parcial frente al reemplazo?", [
            ("ahorro_parcial_clp", "CLP",
             "Ahorro del parcial frente a la sustitución si se cumple la segunda entrega 8000000 CLP")],
            {"D08", "E02"})

    def test_06_p04(self):
        self.consultar(6, 16, "conciliar_retrabajo", "¿Qué tarifa se aplica a reparar?", [
            ("tarifa_clp", "CLP/m²", "Tarifa de reparación 32000 CLP/m²")], {"D04"})

    def test_06_p18(self):
        self.consultar(6, 19, "conciliar_retrabajo", "¿Cuánto queda por reparar tras la reinspección a tarifa base?", [
            ("retrabajo_pendiente", "m²", "Pendientes de reparación 1000 m²"),
            ("tarifa_clp", "CLP/m²", "Tarifa de reparación 32000 CLP/m²"),
            ("costo_retrabajo_clp", "CLP", "Costo previsto de reparación 32000000 CLP. Gasto incurrido sin acreditar")],
            {"D03", "D04", "E03"})


class Alcance(unittest.TestCase):
    def test_no_intercambiar_indicadores_unidades_ni_cortes(self):
        cc = test_cambios_contrato.calcular(test_cambios_contrato.expediente()[:12])
        ds = test_despachos.calcular(list(test_despachos.fuentes())[:12])
        ep = test_estado_pago.calcular(test_estado_pago.BASE)
        rt = test_retrabajo.calcular()
        for clave, datos, texto in [
            ("CC", cc, "Saldo sin cobertura de CC-2 97000000 CLP"),
            ("CC", cc, "Saldo sin cobertura de CC-3 22000000 CLP"),
            ("CC", cc, "Utilidad inicial de la partida CAM 448000000 CLP"),
            ("CC", cc, "Utilidad de origen de la obra al 2030-06-18 448000000 CLP"),
            ("DS", ds, "Recargo expreso 8000000 CLP"),
            ("DS", ds, "Ahorro parcial frente a sustitución 8000000 CLP"),
            ("DS", ds, "Ahorro de la sustitución frente al parcial si se cumple la segunda entrega 8000000 CLP"),
            ("DS", ds, "Ahorro parcial frente al expreso si se cumple la segunda entrega 8000000 CLP"),
            ("DS", ds, "Al 2030-06-16 ahorro parcial frente a sustitución si se cumple la segunda entrega 8000000 CLP"),
            ("EP", ep, "Precio unitario 4800000 CLP/m²"),
            ("RT", rt, "Partida BOM tarifa de reparación 32000 CLP/m²"),
            ("RT", rt, "Tarifa de reparación 32000 CLP/punto"),
            ("RT", rt, "Costo incurrido de reparación 32000000 CLP"),
        ]:
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                harness.verificar(texto + " [E1].", {"1": dict(codigo=clave, datos=datos)})

    def test_el_total_no_acredita_un_cambio_y_viceversa(self):
        datos = test_cambios_contrato.calcular(test_cambios_contrato.expediente()[:12])
        paso = dict(solicitud=dict(herramienta="conciliar_cambios", argumentos={}, referencia="E1"),
                    datos={"CC": datos})
        total = dict(id="O1", herramientas=["conciliar_cambios"], objetivo="Total sin cobertura",
                     indicador="descubierto_clp", partida="CAM")
        saldo = dict(total, id="O2", objetivo="Saldo de CC-2", identificador="CC-2")
        for texto, esperada in [("Sin cobertura 97000000 CLP", "O1"), ("Saldo de CC-2 22000000 CLP", "O2")]:
            hechos = {}
            refs = harness.verificar(texto + " [E1].", {"1": dict(codigo="CC", datos=datos)}, hechos)
            balance = suficiencia.evaluar([total, saldo], [paso], refs, hechos)
            self.assertEqual([m["id"] for m in balance if m["estado"] == "confirmada"], [esperada])

    def test_una_fuente_fallida_conserva_la_medicion_independiente(self):
        docs = test_retrabajo.DOCS
        otra = dict(docs[3], texto=docs[3]["texto"].replace("32.000", "27.500"), folio="D12")
        metas = [dict(id=f"O{i}", objetivo=OBJETIVOS[k], indicador=k, partida="REV",
                      herramientas=["conciliar_retrabajo"])
                 for i, k in enumerate(("retrabajo_pendiente", "tarifa_clp", "costo_retrabajo_clp"), 1)]
        for filas, frase, objetivo in [
            (docs[:3] + docs[4:], "Pendientes 1000 m²", "O1"),
            (docs + [otra], "Pendientes 1000 m²", "O1"),
            (docs[1:], "Tarifa de reparación 32000 CLP/m²", "O2"),
        ]:
            datos = test_retrabajo.calcular(filas)
            self.assertNotIn("costo_retrabajo_clp", datos)
            paso = dict(solicitud=dict(herramienta="conciliar_retrabajo", argumentos={}, referencia="E1"),
                        datos={"RT": datos})
            balance, firmes = harness._hallazgos(
                [frase + " [E1].\nCosto previsto de reparación 32000000 CLP [E1]."],
                {"1": dict(codigo="RT", datos=datos)}, metas, [paso], lambda: None)
            self.assertEqual([m["id"] for m in balance if m["estado"] == "confirmada"], [objetivo])
            texto = suficiencia.informe(balance, firmes, revalidados=True, incluir_estados=False)
            self.assertIn("REV", texto)
            self.assertIn(datos["corte"], texto)
            self.assertIn("[E1]", texto)
            self.assertNotIn("32000000", texto)

    def test_conflicto_no_revalida_cifras_residuales(self):
        completo = test_retrabajo.calcular()
        for defecto, permitido in [
            (dict(estado="contradiccion", conflictos=["tarifa"]), ["retrabajo_pendiente"]),
            (dict(estado="incompleto", faltantes=["observado"]), ["tarifa_clp"]),
            (dict(estado="contradiccion", conflictos=["tarifa", "instalado"]), []),
            (dict(estado="contradiccion"), []),
        ]:
            datos = dict(completo, **defecto)
            self.assertEqual([h.indicador for h in afirmaciones.extraer(datos)], permitido)
            with self.assertRaises(ValueError):
                harness.verificar("Costo previsto de reparación 32000000 CLP [E1].",
                                  {"1": dict(codigo="RT", datos=datos)})
