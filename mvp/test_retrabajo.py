"""#132 · Hallazgos del colegio y otras cantidades sin duplicar recepciones."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

import agente_obra_nativo
import harness
import retrabajo
import test_actas_grail
from test_harness import conforme, fin, llamadas, peticion
from test_mvp import file
from test_suficiencia import plan

PARTIDA = dict(codigo="REV", unidad="m²", cantidad=7500)
TOOL = "conciliar_retrabajo"


def documentos():
    archivo = Path(__file__).parents[1] / "pruebas/e250/sinteticas/casos.txt"
    for n, line in enumerate(archivo.read_text(encoding="utf-8").split("@6|")[1].splitlines()[1:14], 1):
        asunto, texto, *_ = line.lstrip("+").split("|")
        folio = f"D{n:02}" if n <= 10 else f"E{n-10:02}"
        yield dict(asunto=asunto, texto=texto, restringida=False, evento=n, ref="F4",
                   corte=f"2030-06-{max(16,6+n)}", folio=folio)


DOCS = list(documentos())


def calcular(filas=DOCS, estado="verificada"):
    return retrabajo.conciliar(PARTIDA, dict(estado=estado, evidencias=filas))


class Reparacion(unittest.TestCase):
    def test_saldo_en_cuatro_fases(self):
        for fase in range(4):
            r = calcular(DOCS[:10 + fase])
            self.assertEqual((r["instalado"], r["aceptado_inicial"], r["observado"]), (6000, 4800, 1200))
            self.assertEqual(r["aceptado"], 5000 if fase == 3 else 4800)
            self.assertEqual(r["retrabajo_pendiente"], 1000 if fase == 3 else 1200)
            self.assertEqual(r["costo_retrabajo_clp"], 32000000 if fase == 3 else 38400000)
            self.assertIsNone(r["costo_incurrido_clp"])
            self.assertEqual(r["sectores"]["aulas norte"]["pendiente"], 400 if fase == 3 else 600)
            self.assertEqual({k:v["lote"] for k,v in r["sectores"].items()},
                             {"aulas norte":"L7", "biblioteca":"L7", "comedor":"L8"})
            self.assertTrue(r["causa"].startswith("No acreditada"))
        self.assertEqual(calcular(DOCS + DOCS)["retrabajo_pendiente"], 1000)

    def test_solo_recepcion_respaldada(self):
        for cambio in (dict(asunto="Instalador · reinspección"), dict(restringida=True),
                       dict(asunto="ITO · propuesta de reinspección"), dict(asunto="ITO · reinspección sin firma")):
            r = calcular([*DOCS[:-1], dict(DOCS[-1], **cambio)])
            self.assertEqual(r["retrabajo_pendiente"], 1200)
        for estado in ("pendiente", "inconsistente", "desactualizada"):
            self.assertNotIn("retrabajo_pendiente", calcular(estado=estado))
        for falta in DOCS[:4]:
            self.assertEqual(calcular([d for d in DOCS if d != falta])["estado"], "incompleto")

    def test_variantes_y_conflictos(self):
        def cambio(i, antes, despues):
            docs = DOCS.copy()
            docs[i] = dict(docs[i], texto=docs[i]["texto"].replace(antes, despues))
            return calcular(docs)
        self.assertEqual(cambio(3, "32.000", "27.500")["costo_retrabajo_clp"], 27500000)
        self.assertEqual(cambio(-1, "200", "300")["retrabajo_pendiente"], 900)
        for i, antes, despues in [(0,"6.000","6.100"), (-1,"200","601"), (-1,"aulas norte","azotea")]:
            self.assertEqual(cambio(i, antes, despues)["estado"], "contradiccion")
        self.assertEqual(cambio(2,"sin superposición","en revisión")["estado"], "incompleto")

    def test_citas(self):
        fuente = {"1": dict(codigo="RT", datos=calcular())}
        for error in ("Se instalaron 4800 m²", "Costo incurrido 32000000 CLP", "La causa es L7", "El defecto se debe a V1", "Saldo pendiente 1000 m² D11",
                      "El procedimiento V1 provocó la falla", "Costo de reparación 38400000 CLP"):
            with self.assertRaises(ValueError):
                harness.verificar(error + " [E1].", fuente)
        hechos = {}
        harness.verificar("Pendientes 1000 m² [E1]. Costo de reparación 32000000 CLP [E1].", fuente, hechos)
        self.assertEqual([h["indicador"] for h in hechos["1"]], ["retrabajo_pendiente", "costo_retrabajo_clp"])


@unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
class Integracion(unittest.TestCase):
    @patch("gateway.opciones", return_value=[dict(id="deepseek")])
    def test_chat_con_actas_vigentes(self, _):
        caso = test_actas_grail.Citas()
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        obra = dict(caso.obra, partidas=[dict(caso.obra["partidas"][0], **PARTIDA)])
        caso.api("obra", dict(accion="guardar", obra=obra))
        caso.ctx.update(id=3, partida="REV")
        for d in DOCS:
            txt = f"{d['folio']} | {d['corte']} | {d['asunto']}\nPartida vinculada: REV\n{d['texto']}"
            caso.escribir("acta", corte=d["corte"], archivo=file("acta.txt", txt.encode()))
        import grail_obras
        import gestion
        from contextlib import closing
        import asyncio
        with closing(gestion.conectar()) as con:
            asyncio.run(grail_obras.proyectar(con, caso.raiz, 3))
        catalogo, _ = agente_obra_nativo.capacidades(caso.sid, 3, 1)
        self.assertEqual(catalogo[TOOL].ejecutar(partida="REV")["retrabajo_pendiente"], 1000)
        meta = dict(objetivo="Calcular costo pendiente de reparación", herramientas=[TOOL],
                    partida="REV", indicador="costo_retrabajo_clp", unidad="CLP")
        turnos = [plan(meta), conforme(), llamadas(peticion("r", TOOL, partida="REV")),
                  fin("Costo pendiente de reparación 32000000 CLP [E1].")]
        with patch("gateway.turno", side_effect=turnos) as modelo:
            chat = caso.escribir("chat", pregunta="¿Cuánto cuesta reparar lo pendiente?", proveedor="deepseek",
                                 consentimiento=True, compartir_texto=False)["chat"][-1]
        self.assertNotIn("El total contratado es de", str(modelo.call_args_list))
        self.assertFalse(chat["parcial"])
        self.assertEqual(chat["suficiencia"][0]["estado"], "confirmada")
        self.assertEqual({f["folio"] for f in chat["citas_actas"]}, {"D01","D02","D03","D04","D05","E03"})

class IndicadoresCalidad(unittest.TestCase):
    def lote(self, docs=DOCS[:10], lote="L7"):
        return retrabajo.conciliar(PARTIDA, dict(estado="verificada", evidencias=docs), lote=lote)

    def test_p14_a_p17_con_operandos_y_folios(self):
        r = self.lote()
        self.assertEqual((r["observado_lote"], r["observado"], r["observado_lote_pct"]), (900, 1200, 75))
        self.assertEqual((r["aceptado"], r["instalado"], r["aceptado_pct"]), (4800, 6000, 80))
        self.assertEqual((r["tarifa_clp"], r["costo_observado_clp"]), (32000, 38400000))
        self.assertEqual(self.lote(lote="L8")["observado_lote_pct"], 25)
        self.assertNotIn("observado_lote_pct", self.lote(lote="L9"))
        self.assertNotIn("observado_lote_pct", self.lote(DOCS[:4]))
        self.assertEqual({f["folio"] for f in r["fuentes"].values()}, {f"D0{i}" for i in range(1, 7)})
        hechos = {}
        harness.verificar("Observados en L7 900 m² [E1]. L7 concentra 75 % de la superficie observada [E1]. "
                          "Aceptado 80 % de lo instalado [E1]. Costo de todo lo observado 38400000 CLP [E1].",
                          {"1": dict(codigo="RT", datos=r)}, hechos)
        self.assertEqual([h["indicador"] for h in hechos["1"]],
                         ["observado_lote", "observado_lote_pct", "aceptado_pct", "costo_observado_clp"])

    def test_p06_p13_p18_p33_misma_cifra_distinta_autoridad(self):
        r = self.lote()
        self.assertEqual((r["correccion_declarada"], r["recibido_adicional"]), (200, 0))
        self.assertFalse(retrabajo.acreditado(r, "recibido_adicional"))
        with self.assertRaises(ValueError):
            harness.verificar("Aceptados 200 m² adicionales [E1].", {"1": dict(codigo="RT", datos=r)})
        r = self.lote(DOCS)
        self.assertEqual((r["recibido_adicional"], r["retrabajo_pendiente"]), (200, 1000))
        self.assertEqual((r["costo_observado_clp"], r["costo_retrabajo_clp"]), (38400000, 32000000))
        hechos = {}
        harness.verificar("El instalador declara 200 m² corregidos [E1]. Aceptados 200 m² adicionales [E1].",
                          {"1": dict(codigo="RT", datos=r)}, hechos)
        self.assertEqual([h["folio"] for h in hechos["1"]], ["D06", "E03"])
        for falsa in ["Recibidos 200 m² adicionales según D06", "Declarados 200 m² según E03",
                      "El ensayo confirma que L8 cumple"]:
            with self.subTest(falsa=falsa), self.assertRaises(ValueError):
                harness.verificar(falsa + " [E1].", {"1": dict(codigo="RT", datos=r)})

    def test_no_sustituir_lote_ni_porcentaje(self):
        fuente = {"1": dict(codigo="RT", datos=self.lote())}
        for frase in ["L8 concentra 75 % de las observaciones", "L7 tiene 1200 m² observados",
                      "L7 representa 80 % de la superficie observada", "Se aceptó el 75 % de lo instalado",
                      "L7 es la causa del defecto", "Aceptado 80 CLP"]:
            with self.subTest(frase=frase), self.assertRaises(ValueError):
                harness.verificar(frase + " [E1].", fuente)

    def test_ausencia_de_tarifa_superposicion_y_base_cero(self):
        sin_tarifa = self.lote(DOCS[:3] + DOCS[4:])
        self.assertNotIn("costo_observado_clp", sin_tarifa)
        self.assertNotIn("costo_retrabajo_clp", sin_tarifa)
        repetido = dict(DOCS[2], texto=DOCS[2]["texto"].replace("comedor", "biblioteca"))
        self.assertNotIn("observado_lote_pct", self.lote(DOCS[:2] + [repetido] + DOCS[3:10]))
        cero = [dict(f, texto=f["texto"].replace("6.000", "0").replace("4.800", "0")
                     .replace("600", "0").replace("300", "0")) for f in DOCS[:10]]
        r = self.lote(cero)
        self.assertNotIn("aceptado_pct", r)
        self.assertNotIn("observado_lote_pct", r)
