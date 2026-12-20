"""E250-04. Una cifra idéntica en otra fuente o escenario no prueba la afirmación."""
import unittest
from unittest.mock import Mock, patch

import harness
import suficiencia
from test_ag16 import plan
from test_harness import conforme, fin, llamadas, peticion


FECHA = "2030-06-16"
CONTRATO = dict(id="O1", objetivo="Valor del subcontrato de la partida INST", partida="INST",
                herramientas=["buscar_grail"], indicador="subcontrato_clp")
ORIGINAL = dict(fuente=dict(obra=3), partida="INST", rol="administracion",
                datos="Presupuesto de partida $480.000.000 · Real $360.000.000.")
SIM = dict(id="O1", objetivo="Utilidad simulada", partida="CAM", indicador="utilidad_clp",
           herramientas=["simular_programa"], programa=dict(dias=7, texto_dias="7 días"))
DATOS = dict(fuente=dict(obra=4), partida="CAM", duracion_dias=7, pendiente_clp=90,
             original=dict(utilidad_clp=311), simulacion=dict(utilidad_clp=311))


def acta(folio="D01", codigo="SC-9", monto="480.000.000", **extra):
    fila = dict(tipo="acta", partida="INST", fecha_hecho=FECHA, estado="vigente", fragmento="F4",
                contenido=f"Se contrataron 100 puntos de instalaciones por {monto} CLP netos.",
                folio=folio, fuente="memoria_obra:5", observacion="g", vigencia="revision_actual",
                ubicacion=dict(ref="F4", folio=folio, corte=FECHA, asunto="Contrato · "+codigo))
    return dict(fila, **extra)


def verificar(meta, herramienta, datos, frase, **args):
    paso = dict(solicitud=dict(herramienta=herramienta, argumentos=args, referencia="E1"),
                datos={"GRAIL" if herramienta=="buscar_grail" else "T06":datos})
    hechos = {}
    refs = harness.verificar(frase, {"1":dict(datos=datos)}, hechos)
    item = suficiencia.evaluar([meta], [paso], refs, hechos, frase)[0]
    return item["estado"], hechos


def contrastar(meta, frase, *filas):
    return verificar(meta, "buscar_grail", dict(estado="verificada", evidencias=list(filas)), frase)


class Citas(unittest.TestCase):
    def test_presupuesto_no_confirma_el_subcontrato_con_o_sin_coincidencia(self):
        meta = dict(id="O1", objetivo="Verificar el valor vigente del subcontrato de la partida INST.",
                    herramientas=["consultar_administracion"], partida="INST")
        for monto in ("480.000.000", "611.000.000"):
            datos = dict(ORIGINAL, datos="Presupuesto de partida $" + monto)
            texto = f"El presupuesto vigente de INST es CLP {monto} [E1]."
            estado, _ = verificar(meta, "consultar_administracion", datos, texto, partida="INST")
            self.assertNotEqual(estado, "confirmada")
            with self.assertRaises(ValueError):
                harness.verificar(f"El subcontrato vale CLP {monto} [E1].", {"1":dict(datos=datos)})

    def test_vinculo_exacto_entre_frase_documento_y_meta(self):
        fila = acta()
        texto = "Subcontrato SC-9 de INST por CLP 480000000, folio D01 [E1]."
        otras = [acta("D02", "SC-99"), fila]
        meta = dict(CONTRATO, identificador="SC-9", unidad="CLP", fecha=FECHA, estado="vigente", folio="D01")
        estado, hechos = contrastar(meta, texto, *otras)
        self.assertEqual(estado, "confirmada")
        hecho = next(h for h in hechos["1"] if h["indicador"]=="subcontrato_clp")
        self.assertEqual((hecho["ruta"], hecho["folio"], hecho["orden"], hecho["corte"]),
                         ("/evidencias/1/contenido", "D01", "SC-9", FECHA))
        for cambios in (dict(partida="OTR"), dict(fecha="2030-06-15"), dict(unidad="USD"),
                         dict(estado="aprobada"), dict(identificador="SC-99"), dict(folio="D02")):
            with self.subTest(cambios=cambios):
                self.assertNotEqual(contrastar(dict(meta, **cambios), texto, *otras)[0], "confirmada")

    def test_fuente_incompatible_no_sirve_incluso_si_repite_la_cifra(self):
        texto = "Valor del subcontrato SC-9 de INST por 480000000 CLP según D01 [E1]."
        for fila in [acta("D02"), acta(codigo="SC-19"), acta(estado="propuesta"), acta(truncado=True),
                     acta(vigencia="historica"), acta(fecha_hecho="2030-06-15"), acta(fuente="eventos:8"),
                     acta(contenido="Se propone contratar por 480000000 CLP."),
                     acta(contenido="Presupuesto de costo por 480000000 CLP."),
                     acta(contenido="No se contrataron trabajos por 480000000 CLP."),
                     acta(contenido="Se contrataron partidas por 480000000 USD."),
                     acta(contenido="Se contrataron partidas por 123 CLP. Costo de 480000000 CLP.")]:
            with self.subTest(fila=fila), self.assertRaises(ValueError):
                contrastar(CONTRATO, texto, fila)
        for frase in [texto.replace("CLP","USD"), texto.replace("INST","OTR"),
                      texto.replace("D01","D07"), texto.replace("SC-9","SC-1"),
                      texto.replace("según", "al 2030-06-15 según")]:
            with self.subTest(frase=frase), self.assertRaises(ValueError):
                contrastar(CONTRATO, frase, acta())

    def test_documento_distinto_parametrizado_y_posible_contradiccion(self):
        fila = acta("AX7","SC-71","91.500")
        texto = "El valor del subcontrato SC-71 según AX7 es 91500 CLP [E1]."
        self.assertEqual(contrastar(CONTRATO, texto, fila)[0], "confirmada")
        self.assertEqual(contrastar(CONTRATO, texto, fila, acta("AX8","SC-71","92.500"))[0], "contradiccion")

    def test_el_estado_del_texto_y_el_del_objetivo_deben_coincidir(self):
        texto = "El importe del subcontrato SC-9 según D01 es CLP 480000000 [E1]."
        estado, _ = contrastar(CONTRATO, texto, acta())
        self.assertEqual(estado,"confirmada")
        pendiente = texto + " El monto del subcontrato sigue sin verificar."
        self.assertNotEqual(contrastar(CONTRATO, pendiente, acta())[0], "confirmada")


class Escenarios(unittest.TestCase):
    def test_cierre_vigente_no_prueba_la_hipotesis(self):
        meta = dict(id="O1", herramientas=["cierre"], indicador="utilidad_clp",
                    objetivo="Utilidad de cierre proyectada si se ejecuta todo lo pendiente hoy.")
        estado, _ = verificar(meta, "cierre", dict(fuente=dict(obra=4), utilidad_clp=311000000),
                              "La utilidad de cierre es 311000000 CLP [E1].")
        self.assertNotEqual(estado,"confirmada")

    def test_no_basta_el_original_o_una_simulacion_con_otros_parametros(self):
        texto = "Utilidad simulada de CAM por 311 CLP [E1]."
        estado, hechos = verificar(SIM, "simular_programa", DATOS, texto, partida="CAM", dias=7)
        self.assertEqual(estado,"confirmada")
        self.assertEqual(hechos["1"][0]["ruta"], "/simulacion/utilidad_clp")
        for args in (dict(dias=1),dict(dias=7,pendiente_clp=90)):
            with self.subTest(args=args):
                estado, _ = verificar(SIM, "simular_programa", DATOS, texto, partida="CAM", **args)
                self.assertNotEqual(estado,"confirmada")
        with self.assertRaises(ValueError):
            verificar(SIM, "simular_programa", dict(DATOS,simulacion=dict(utilidad_clp=312)),
                      texto, partida="CAM", dias=7)

    def setUp(self):
        self.simular = Mock(return_value=DATOS)
        self.catalogo = dict(cierre=harness.Herramienta("Cierre", {}, (), lambda: {}, "C01"),
                             buscar_grail=harness.Herramienta("Actas", {}, (), lambda: {}, "GRAIL"),
                             simular_programa=harness.Herramienta("Programa",
                                 dict(partida=dict(type="string"), dias=dict(type="integer",minimum=1,maximum=3650),
                                      pendiente_clp=dict(type="integer",minimum=0,maximum=10**12)),
                                 ("partida","dias"),self.simular,"S05"))

    def ejecutar(self, pregunta, *turnos):
        with patch("gateway.turno", side_effect=turnos):
            return list(harness.investigar(pregunta, [], self.catalogo, lambda:None))

    def test_no_interpretar_hoy_como_un_dia_ni_inventar_monto(self):
        meta = {k:v for k,v in SIM.items() if k not in ("id","programa")}
        for programa in (None, dict(dias=1,texto_dias="hoy"), dict(dias=1,texto_dias="un día"),
                         dict(dias=7,texto_dias="7 días",pendiente_clp=90,texto_pendiente="90 CLP")):
            pregunta = "¿Con qué utilidad cerraríamos ejecutando todo hoy?"
            if programa and "pendiente_clp" in programa:
                pregunta = "¿Y con 7 días en CAM?"
            m = dict(meta,programa=programa) if programa else meta
            r = self.ejecutar(pregunta, *[plan(m), conforme()]*2)[-1]
            self.assertTrue(r["aclaracion"])
            self.assertFalse(r["pasos"])
            self.simular.assert_not_called()

    def test_parametros_del_plan_y_ejecucion_no_pueden_divergir(self):
        meta = {k:v for k,v in SIM.items() if k!="id"}
        correcta = llamadas(peticion("sim","simular_programa",partida="CAM",dias=7))
        r = self.ejecutar("Simula la utilidad con duración total de CAM de 7 días", plan(meta), conforme(),
                        llamadas(peticion("otra","simular_programa",partida="CAM",dias=1)),
                        correcta, fin("Utilidad simulada de CAM por 311 CLP [E1]."))[-1]
        self.simular.assert_called_once_with(partida="CAM", dias=7)
        self.assertEqual(r["suficiencia"][0]["estado"],"confirmada")
