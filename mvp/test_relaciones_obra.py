"""Regresiones E250-25. Cambiar el expediente debe cambiar lo que se puede citar."""

import unittest

import cambios_contrato
import despachos
import harness
import suficiencia
import test_cambios_contrato as cc
import test_despachos as ds


def verificar(codigo, datos, texto):
    fuente = dict(obra=3, revision=4)
    evidencia = {"1": dict(codigo=codigo, datos=dict(datos, fuente=fuente))}
    hechos = {}
    harness.verificar(texto, evidencia, hechos)
    return hechos.get("1", [])


def folios(modulo, datos, hechos):
    return {f["folio"] for f in modulo.fuentes_citadas(datos, hechos)}


class Cambios(unittest.TestCase):
    def setUp(self):
        self.filas = cc.expediente()
        self.d = cc.calcular(self.filas)

    def test_direccion_entre_ordenes_y_precio_individual(self):
        for texto, ruta, fuentes in (
            ("OC-02 se suma a OC-01", "/adicional_a/oc-02", {"E02", "D02"}),
            ("OC-02 no anula la OC-01 según E02", "/adicional_a/oc-02", {"E02", "D02"}),
            ("OC-02 reconoce 40000000 CLP en E02", "/ordenes/oc-02/ingreso_clp", {"E02"}),
            ("R2 sustituye a R1, no se acumulan", "/sustituye/cc-2", {"D08"}),
            ("Solo una orden firmada por el mandante reconoce ingreso", "/requisito_ingreso", {"D06"}),
            ("Para reconocer ingresos se exige una orden de cambio firmada por el mandante. "
             "La orden no acredita el cobro efectivo. Folio D06", "/requisito_ingreso", {"D06"}),
            ("Ingreso total 5678000000 CLP", "/ingreso_total_clp", {"D01", "D02", "E02"}),
        ):
            with self.subTest(texto=texto):
                hechos = verificar("CC", self.d, texto + ", revisión 4 [E1].")
                self.assertEqual([h["ruta"] for h in hechos], [ruta])
                self.assertEqual(folios(cambios_contrato, self.d, hechos), fuentes)

    def test_rechaza_inversion_monto_ajeno_y_documento_sustituido(self):
        for texto in (
            "OC-01 se suma a OC-02", "OC-02 anula OC-01", "OC-02 se suma a OC-01 y la reemplaza",
            "OC-02 se suma a OC-01 según E01", "OC-02 se suma a OC-01-B", "R1 sustituye a R2",
            "R2 no sustituye a R1", "R2 sustituye a R1 según D07", "R2 sustituye a R1, se acumulan",
            "OC-02 reconoce 38000000 CLP", "OC-02 reconoce 78000000 CLP", "OC-02 reconoce 40000000 CLP en D02",
            "OC-02 reconoce 40000000 CLP de CC-3", "Partida TAB, OC-02 se suma a OC-01",
            "OC-02 se suma a OC-01 según E99", "OC-02 está anulada", "R2 sustituye a R1 según E55",
            "Ingreso total 5678000000 CLP según D04", "Ingreso total 5678000000 CLP según folio E1",
            "Saldo contractual según E99",
            "Solo una orden firmada por el mandante reconoce ingreso y acredita el cobro efectivo",
            "Para reconocer ingresos no se exige una orden firmada por el mandante según D06",
        ):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                verificar("CC", self.d, texto + " [E1].")

    def test_relacion_depende_de_las_ordenes_y_del_texto(self):
        for fila in self.filas:
            for campo in ("asunto", "texto"):
                fila[campo] = fila[campo].replace("OC-02", "OC-97").replace("OC-01", "OC-52")
        orden = self.filas[11]
        orden["folio"] = "E07"
        datos = cc.calcular(self.filas)
        texto = "OC-97 se suma a OC-52 [E1]."
        self.assertEqual(folios(cambios_contrato, datos, verificar("CC", datos, texto)), {"D02", "E07"})
        for cambio in (dict(restringida=True), dict(vigencia="historica"), dict(truncado=True),
                       dict(texto=orden["texto"].replace(", adicionales a OC-52", ""))):
            filas = [*self.filas[:11], dict(orden, **cambio)]
            with self.subTest(cambio=list(cambio)), self.assertRaises(ValueError):
                verificar("CC", cc.calcular(filas), texto)

    def test_el_comite_necesita_cada_saldo_y_la_ultima_ratificacion(self):
        def evaluar(texto):
            nombre = "conciliar_cambios"
            meta = dict(id="O1", objetivo="Pendientes", herramientas=[nombre],
                        partida="CAM", indicador="regularizar_clp", unidad="CLP")
            s = dict(herramienta=nombre, referencia="E1", argumentos={"partida": "CAM"})
            paso = dict(solicitud=s, datos={"CC": self.d})
            hechos = verificar("CC", self.d, texto)
            return suficiencia.evaluar([meta], [paso], ["1"], {"1": hechos}, texto)[0]["estado"]

        saldos = ["CC-2 sin cobertura 22000000 CLP [E1].", "CC-3 sin cobertura 47000000 CLP [E1].",
                  "CC-4 sin cobertura 28000000 CLP [E1]."]
        self.assertEqual(evaluar("\n".join(saldos)), "confirmada")
        self.assertEqual(evaluar("\n".join(saldos[:2] + saldos[:1])), "sin_desglose")
        self.assertEqual(evaluar("Sin cobertura 97000000 CLP [E1]."), "sin_desglose")
        self.assertEqual(folios(cambios_contrato, self.d, verificar("CC", self.d, saldos[0])),
                         {"D03", "D08", "E02", "E03"})
        self.filas[-1]["texto"] = self.filas[-1]["texto"].replace("62.000.000", "63.000.000")
        self.assertEqual(cc.calcular(self.filas)["estado"], "contradiccion")


class Despachos(unittest.TestCase):
    def setUp(self):
        self.filas = list(ds.fuentes())
        self.d = ds.calcular(self.filas)

    def test_cada_condicion_con_su_respaldo(self):
        for texto, campo, fuentes in (
            ("Falta confirmación escrita de la segunda entrega según E03", "pendiente", {"E03"}),
            ("Verifica homologación, compatibilidad y cupo antes de emitir la nueva orden",
             "requisitos_sustitucion", {"D08", "D09"}),
            ("Desfase proyectado 14 días", "desfase_dias", {"D01", "D05"}),
            ("Atraso neto proyectado 12 días", "atraso_neto_dias", {"D01", "D02", "D05"}),
            ("Holgura de suministro 2 días", "holgura_suministro_dias", {"D02"}),
        ):
            with self.subTest(texto=texto):
                hechos = verificar("DS", self.d, texto + " [E1].")
                self.assertEqual([h["indicador"] for h in hechos], [campo])
                self.assertEqual(folios(despachos, self.d, hechos), fuentes)

    def test_condicion_no_autoriza_y_fecha_probable_no_garantiza(self):
        for texto in (
            "Falta confirmación escrita de la segunda entrega según E02",
            "OC-X requiere confirmación escrita de la segunda entrega",
            "Ya se recibió la confirmación escrita de la segunda entrega pendiente",
            "No se requiere confirmación escrita de la segunda entrega",
            "Emite la orden antes de verificar homologación, compatibilidad y cupo",
            "Atraso neto proyectado 14 días", "Desfase proyectado 12 días",
            "Atraso neto garantizado 12 días", "Expreso 16000000 CLP según D08",
        ):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                verificar("DS", self.d, texto + " [E1].")

    def test_sin_acta_vigente_no_se_infiere_la_condicion(self):
        for campo in ("restringida", "truncado", "vigencia"):
            acta = dict(self.filas[-1])
            acta[campo] = "sustituida" if campo == "vigencia" else True
            with self.subTest(campo=campo), self.assertRaises(ValueError):
                verificar("DS", ds.calcular([*self.filas[:-1], acta]),
                          "Falta confirmación escrita de la segunda entrega [E1].")
        self.filas[8]["restringida"] = True
        self.assertNotIn("requisitos_sustitucion", ds.calcular(self.filas))

    def test_la_serie_cambia_el_recuento_independientemente_de_la_revision(self):
        self.filas[5]["texto"] = self.filas[5]["texto"].replace("+3, +7", "-2, 0")
        datos = ds.calcular(self.filas)
        hechos = verificar("DS", datos, "Revisión 4, entregas tardías 2 de 5 según D06 [E1].")
        self.assertEqual([h["valor"] for h in hechos], ["2", "5"])
        self.assertEqual(folios(despachos, datos, hechos), {"D06"})
        for texto in ("4 entregas tardías", "2 de 6 entregas tardías", "Probabilidad de 2 entregas tardías"):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                verificar("DS", datos, texto + " [E1].")
        self.filas[5]["texto"] = self.filas[5]["texto"].replace("V5", "V6")
        self.assertNotIn("entregas_tardias", ds.calcular(self.filas))

    def test_mover_la_salida_exige_revisar_la_proyeccion(self):
        self.filas[4]["texto"] = self.filas[4]["texto"].replace("14 de julio", "15 de julio")
        self.assertEqual(ds.calcular(self.filas)["estado"], "contradiccion")
        ventana = self.filas[1]
        ventana["texto"] = ventana["texto"].replace("14 de julio", "15 de julio").replace("doce", "trece")
        d = ds.calcular(self.filas)
        self.assertEqual((d["desfase_dias"], d["atraso_neto_dias"]), (15, 13))
        with self.assertRaises(ValueError):
            verificar("DS", d, "Desfase proyectado de 14 días [E1].")
