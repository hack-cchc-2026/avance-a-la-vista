"""E250-03. Lectura documental local, independiente de la carpeta privada de ensayos."""
import unittest
from unittest.mock import patch

import actas_grail
import agentes_obra
import avance_obra
import correcciones
import decisiones
import documentos
import extraccion_obra
import lectura_acta
from test_mvp import file

CORTE = "2026-06-16"
INST = dict(codigo="INST", unidad="punto", cantidad=100)


def fragmentos(texto, codigo="INST", asunto="Terreno", folio="RT-1"):
    if codigo:
        texto = f"{folio} | {CORTE} | {asunto}\nPartida vinculada: {codigo}\n{texto}"
    return documentos.extraer(file("local.txt", texto.encode()))["fragmentos"]


def acta(f, p=INST):
    return dict(tipo="acta", revision=1, id=7, fragmentos=f, huella=actas_grail.huella(f),
                datos=dict(corte=CORTE, hechos=agentes_obra.hechos(f, p, CORTE), diferencias=[]))


class Lectura(unittest.TestCase):
    def test_instalado_y_validado_son_hechos_distintos_y_conservan_la_cita(self):
        f = fragmentos("Se contabilizan 85 puntos instalados.\nINST. Avance validado 75 punto.", folio="D04")
        sello = actas_grail.huella(f)
        with patch("semantica.extraer") as externa:
            a = acta(f)
            lectura = lectura_acta.para_vista(a, INST, (), None, 1)
        externa.assert_not_called()
        self.assertEqual(sello, actas_grail.huella(f))
        self.assertEqual([(r["campo"], r["valor"], r["ref"]) for r in lectura],
                         [("instalado", 85, "F3"), ("validado", 75, "F4")])
        self.assertEqual(a["datos"]["hechos"][0],
                         dict(metodo="documental", campo="instalado", valor=85, ref="F3", partida="INST",
                              corte=CORTE, unidad="punto", folio="D04", estado="constatado",
                              firma="no_indicada", vigencia="vigente"))
        self.assertEqual(a["datos"]["hechos"][1], dict(campo="validado", valor=75, ref="F4", unidad="punto"))

    def test_cinco_obras_y_variantes_con_otros_codigos_valores_y_unidades(self):
        for codigo, unidad, total, texto, esperado in (
            ("ACERO", "t", 200, "Conteo al cierre del patio principal, 20 t disponibles.", {"disponible": 20}),
            ("INST", "punto", 100, "Se contrataron 100 puntos de instalaciones por 480.000.000 CLP netos.",
             {"contrato_clp": 480000000, "cantidad_contratada": 100}),
            ("CAM", "unidad", 9, "Se reconoce formalmente un mayor precio de 38.000.000 CLP.",
             {"mayor_precio_clp": 38000000}),
            ("TAB", "tablero", 10, "Entrega comprometida el 30 de junio de 2026.",
             {"entrega_comprometida": "2026-06-30"}),
            ("REV", "m²", 7500, "Se instalaron 6.000 m² de revestimientos interiores.", {"instalado": 6000}),
            ("PISO-2", "m²", 420, "Se registraron 312 m2 instalados.", {"instalado": 312}),
            ("REDES", "pieza", 16, "Constan 9 piezas aceptadas.", {"aceptado": 9}),
            ("FO", "ml", 600, "Se han contabilizado 500 ml facturados.", {"facturado": 500}),
            ("NUEVA", "ud", 200, "Para NUEVA se reconocen 77 ud acumuladas.", {"avance_control": 77}),
            ("TU", "m", 12, "Turno-C registra 8 personas con 316 horas totales en la semana.",
             {"personal_turno": 8, "horas_turno": 316}),
        ):
            with self.subTest(codigo=codigo):
                p = dict(codigo=codigo, unidad=unidad, cantidad=total)
                datos = agentes_obra.hechos(fragmentos(texto, codigo), p, CORTE)
                self.assertEqual({h["campo"]: h["valor"] for h in datos}, esperado)
                self.assertTrue(all(h["partida"] == codigo for h in datos))

    def test_la_solicitud_sin_firma_solo_acredita_lo_declarado(self):
        f = fragmentos("Solicito valorizar 90 puntos acumulados. Se adjuntó protocolo preliminar sin firma.")
        dato, = agentes_obra.hechos(f, INST, CORTE)
        self.assertEqual((dato["campo"], dato["valor"], dato["firma"]), ("declarado", 90, "sin_firma"))
        propuesta = fragmentos("Se aceptaron 92 puntos. Sin firma.", asunto="Borrador de recepción")
        self.assertFalse(agentes_obra.hechos(propuesta, INST, CORTE))
        self.assertEqual(lectura_acta.leer(propuesta, INST, CORTE)[0]["estado"], "propuesta")

    def test_versiones_y_firma_en_contexto(self):
        for texto, estado, vigencia in (
            ("Faltan firmas. Se aceptaron 51 puntos.", "incierto", "vigente"),
            ("Se aceptaron 51 puntos. No consta orden firmada.", "incierto", "vigente"),
            ("Se aceptaron 51 puntos. Sin orden firmada.", "incierto", "vigente"),
            ("Se aceptaron 51 puntos.\nSin firma.", "incierto", "vigente"),
            ("Se aceptaron 51 puntos. Versión histórica.", "historico", "historica"),
            ("Se aceptaron 51 puntos. Sustituida por R4.", "historico", "sustituida"),
            ("Se aceptaron 51 puntos.\nActa anulada.", "historico", "anulada"),
            ("Se aceptaron 51 puntos. Propuesta en revisión.", "propuesta", "vigente"),
            ("Se aceptaron 51 puntos. Pendiente de validación.", "incierto", "vigente"),
            ("Se aceptaron 51 puntos.\nFirma: pendiente", "incierto", "vigente"),
            ("Propuesta de recepción\nSe aceptaron 51 puntos.", "propuesta", "vigente"),
        ):
            with self.subTest(texto=texto):
                f = fragmentos(texto)
                self.assertFalse(agentes_obra.hechos(f, INST, CORTE))
                r, = lectura_acta.leer(f, INST, CORTE)
                self.assertEqual((r["estado"], r["vigencia"]), (estado, vigencia))
        f = fragmentos("En reemplazo del borrador 4, quedan aceptados los puntos 1 al 81 acumulados.",
                       asunto="ITO · acta 4 firmada")
        h, = agentes_obra.hechos(f, INST, CORTE)
        self.assertEqual((h["campo"], h["valor"], h["firma"]), ("aceptado", 81, "firmada"))

    def test_sectores_sin_total_ni_promocion_a_aceptacion(self):
        for texto, esperado in (
            ("Sector: Nave 8\nSe registran 6 puntos instalados.", [(6, "Nave 8")]),
            ("Se instalaron 5 puntos en el sector sur.", [(5, "sur")]),
            ("Se observan 3 puntos en aula norte, 2 puntos en biblioteca y 1 punto en comedor.",
             [(3, "aula norte"), (2, "biblioteca"), (1, "comedor")]),
        ):
            with self.subTest(texto=texto):
                f = fragmentos(texto)
                self.assertEqual([(r["valor"], r["sector"]) for r in lectura_acta.leer(f, INST, CORTE)], esperado)
                self.assertFalse(agentes_obra.hechos(f, INST, CORTE))
                self.assertFalse(list(avance_obra._acta(acta(f), INST, ())))
        fila, = actas_grail.fragmentos(acta(fragmentos("Sector: Planta 4\nSe instalaron 14 puntos.")),
                                       "INST", (), CORTE)
        ubicacion = dict(fila, cantidad=100, unidad="punto", corte=CORTE)
        evidencia = dict(ubicacion=ubicacion, fecha_hecho=CORTE, partida="INST",
                          estado="vigente", contenido=fila["texto"])
        self.assertFalse(list(avance_obra.desde_grail(evidencia)))

    def test_alcance_y_consentimiento(self):
        for f in (
            fragmentos("Se instalaron 33 puntos.", codigo=None),
            fragmentos("Se instalaron 33 puntos.", codigo="OTRA"),
            fragmentos("Se instalaron 33 puntos de OTRA."),
            fragmentos("Se instalaron 33 puntos. Fecha 2026-06-18."),
            fragmentos("Se instalaron 33 kg."),
            fragmentos("Se instalaron 133 puntos."),
            fragmentos("¿Se instalaron 33 puntos?"),
            fragmentos("Solo para uso interno\nINST. Avance aceptado 42 puntos."),
            fragmentos("INST. Costo real 3300 CLP.\nActa sin firma."),
            fragmentos("Borrador\nINST. Avance validado 20 puntos."),
        ):
            with self.subTest(f=f):
                self.assertFalse(agentes_obra.hechos(f, INST, CORTE, {"OTRA"}))
        with patch("semantica.extraer") as externa:
            for texto in ("Nota privada\nINST. Costo real 10 CLP.", "INST. Costo real 10 CLP.\nActa sin firma."):
                with self.assertRaises(ValueError):
                    extraccion_obra.proponer(dict(fragmentos=fragmentos(texto)), dict(partidas=[INST]), INST, CORTE, [])
            externa.assert_not_called()

    def test_lectura_efimera_de_actas_anteriores_y_sustituidas(self):
        f = fragmentos("Se verifican 42 puntos instalados.")
        a = acta(f)
        a["datos"]["hechos"] = []
        for cambio, revision, estado in (
            (None, 1, "vigente"), (None, 2, "historica"), ("anulacion", 1, "anulada"), ("acta", 1, "sustituida"),
        ):
            leida, = lectura_acta.para_vista(a, INST, (), cambio, revision)
            self.assertEqual((leida["valor"], leida["vigencia"]), (42, estado))
            self.assertFalse(a["datos"]["hechos"])
        a["fragmentos"]["F3"]["texto"] = "Se verifican 43 puntos instalados."
        self.assertFalse(lectura_acta.para_vista(a, INST, (), None, 1))

    def test_no_confundir_dinero_control_y_unidades(self):
        dinero = acta(fragmentos("Acumulado efectivamente pagado a SC-9 hasta el estado anterior, 336.000 CLP."))
        fisico = acta(fragmentos("Se pagaron 70 puntos."))
        self.assertEqual(dinero["datos"]["hechos"][0]["unidad"], "CLP")
        self.assertFalse(agentes_obra.contrastar(fisico["datos"]["hechos"], [dinero], CORTE))
        self.assertFalse(correcciones.fuentes([dinero])[0])
        tarea = dict(decision=dict(id=1, datos=dict(desde=CORTE, cantidad=100, avance=10, real=500)))
        for texto, esperado in (("Se validaron 14 puntos.", False), ("INST. Avance validado 14 puntos.", True)):
            a = acta(fragmentos(texto + "\nINST. Costo real 23000 CLP."))
            self.assertEqual(bool(list(decisiones.candidatos([a], tarea))), esperado)
