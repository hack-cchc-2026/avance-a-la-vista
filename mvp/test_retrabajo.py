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
