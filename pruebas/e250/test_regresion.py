"""E250-17. Los 500 recorridos pasan por el transporte simulado. Ninguna llamada externa."""

import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import nullcontext, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mvp"))

import agentes_obra
import calculos_e250 as calculos
import escenario
import gateway
import lote
import pauta
import regresion as runner
from contexto_agente import fase_de
from sinteticas import generar
from test_ag16 import plan
from test_harness import conforme, fin, llamadas, peticion

SECRETO = "credencial-ficticia"
PERFIL = {"modelo": "simulado", "base": "http://127.0.0.1/v1"}
MARCA = "PAUTA-NUNCA-ENVIADA"


class Regresion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.raiz = Path(tmp.name)
        cls.entrega = cls.raiz / "v2"
        generar.entrega(cls.entrega)
        casos, cls.datos, cls.manifiesto = runner.preparar(cls.entrega)
        cls.por_pregunta = {(c.obra, c.pregunta): c for c in casos}
        cls.respuestas = {
            r["id"]: r
            for carpeta in (cls.entrega / "evaluacion").iterdir()
            for r in runner.leer_json(carpeta / "respuestas.json")
        }
        cls.anteriores = {}
        hilos = {}
        for t in cls.manifiesto["plan"]:
            previos = hilos.setdefault(t["hilo"], []) if t["hilo"] else []
            cls.anteriores[t["id"]] = previos.copy()
            previos.append(cls.respuestas[t["id"]]["pregunta"])

    def setUp(self):
        self.destino = self.raiz / self._testMethodName
        self.enterContext(patch.object(gateway, "_perfil", return_value=(PERFIL, SECRETO)))
        self.enterContext(patch.object(gateway, "modelos", return_value=["simulado"]))
        self.enterContext(patch.object(lote.Serie, "esperar"))
        self.enterContext(patch.object(runner.despliegue, "COMMIT", "a" * 40))
        self.enviar = self.enterContext(patch.object(gateway, "_enviar", side_effect=self.simular))
        self.chat, self.directo = set(), set()

    def ejecutar(self, *seleccion, limite=600, codigo=0):
        args = [
            "--lote",
            str(self.destino),
            "--entrega",
            str(self.entrega),
            "--proveedor-real",
            "--max-llamadas",
            str(limite),
            *seleccion,
        ]
        salida, errores = io.StringIO(), io.StringIO()
        with redirect_stdout(salida), redirect_stderr(errores):
            self.assertEqual(runner.main(args), codigo, errores.getvalue()[-500:])
        self.assertNotIn(SECRETO, salida.getvalue() + errores.getvalue())
        self.assertNotIn(MARCA, salida.getvalue() + errores.getvalue())
        return json.loads(salida.getvalue()) if salida.getvalue() else None

    def simular(self, url, cabeceras, raw, timeout):
        self.assertNotIn(MARCA.encode(), raw)
        self.assertNotIn(SECRETO.encode(), raw)
        cuerpo = json.loads(raw)
        mensajes = cuerpo["messages"]
        fase = fase_de(cuerpo.get("tools"))
        pregunta = next(m["content"] for m in reversed(mensajes) if m["role"] == "user")
        if fase == "respuesta":
            obra = re.search(r"DEMO-0\d", pregunta)[0]
            enunciado = pregunta.split("Partida seleccionada ")[-1].split(". ", 1)[1]
            caso = self.por_pregunta[obra, enunciado]
            self.assertNotIn(caso.id, self.directo)
            self.directo.add(caso.id)
            self.assertEqual(
                [m["content"] for m in mensajes[:-1] if m["role"] == "user"], self.anteriores[caso.id]
            )
            self.assertEqual(set(re.findall(r"DEMO-0\d", pregunta)), {obra})
            self.assertEqual(
                re.findall(r"^(E0\d) \|", pregunta, re.MULTILINE), [f"E0{n}" for n in range(1, caso.fase + 1)]
            )
            self.assertEqual(len(re.findall(r"^D\d\d \|", pregunta, re.MULTILINE)), 26)
            respuesta = fin(
                {
                    "DEMO-03-P16": "75 * (480000000 / 100) - 336000000 = 24000000 CLP [D01] [D02] [D05] [D07]",
                    "DEMO-04-P17": "311000000 CLP [D01] [D02] [D03] [D04] [D05] [D06]",
                    "DEMO-05-P33": "Asegurar confirmación escrita de la segunda entrega [E03].",
                }.get(caso.id, "Sin conclusión del expediente.")
            )
        elif fase == "plan":
            if "¿Qué monto nuevo tiene respaldo?" in pregunta:
                respuesta = plan(
                    dict(
                        objetivo="Verificar el monto respaldado",
                        herramientas=["conciliar_estado_pago"],
                        partida="INST",
                        indicador="respaldado_clp",
                        unidad="CLP",
                    )
                )
            elif "En W5-001," in pregunta:
                respuesta = plan(
                    dict(objetivo="Alcance del cierre", herramientas=["buscar_grail"], partida="W5-001")
                )
            else:
                respuesta = plan(aclaracion="¿Qué dato corresponde verificar?")
        elif fase == "auditoria":
            respuesta = conforme()
        elif "W5-001" in pregunta:
            respuesta = (
                llamadas(
                    peticion(
                        "c",
                        "buscar_grail",
                        consulta="cierre señalización NC-1",
                        entidad="W5-001",
                        modo="document",
                    )
                )
                if mensajes[-1]["role"] == "user"
                else fin("En W5-001 se corrigió la señalización, sin recepción de cantidades [E1].")
            )
        elif mensajes[-1]["role"] == "user":
            respuesta = llamadas(peticion("pago", "conciliar_estado_pago", partida="INST"))
        else:
            respuesta = fin("Respaldado 24000000 CLP [E1].")
        return {"model": "simulado", "choices": [{"message": respuesta}]}

    def test_250_preguntas_25_dialogos_y_aislamiento_por_fase(self):
        original, leer = agentes_obra.consultar, runner.leer_json

        def vigilar(b, vista, revisar, sid):
            actas = [r for r in vista["registros"] if r["tipo"] == "acta"]
            obra = re.search(r"DEMO-0\d", actas[0]["fragmentos"]["F1"]["texto"])[0]
            caso = self.por_pregunta[obra, b["pregunta"]]
            self.assertNotIn(caso.id, self.chat)
            self.chat.add(caso.id)
            self.assertEqual(vista["partida"], caso.partida)
            self.assertEqual([t["pregunta"] for t in vista["chat"]], self.anteriores[caso.id])
            self.assertNotIn("Sin conclusión del expediente", str(vista["chat"]))
            eventos = sorted(a["nombre"] for a in actas if a["nombre"].startswith("E"))
            self.assertEqual(eventos, [f"E0{n}.txt" for n in range(1, caso.fase + 1)])
            return original(b, vista, revisar, sid)

        def marcar(ruta):
            datos = leer(ruta)
            if ruta.name == "respuestas.json":
                datos[0]["esperado"] = MARCA
            return datos

        with patch.object(agentes_obra, "consultar", vigilar), patch.object(runner, "leer_json", marcar):
            r = self.ejecutar("--todo")
        self.assertEqual(self.chat, self.directo)
        self.assertEqual(self.chat, set(self.respuestas))
        self.assertEqual(len(r["plan"]), 250)
        hilos = [t["hilo"] for t in r["plan"] if t["hilo"]]
        self.assertEqual((len(hilos), len(set(hilos))), (143, 25))
        self.assertEqual((r["cantidad"], len(r["intentos"]), r["pendientes"]), (500, 500, 0))
        self.assertEqual(len(r["comparacion"]), 30)
        for ruta, resumen in r["comparacion"]["total"].items():
            self.assertEqual(resumen["metricas"]["cobertura"]["cumplen"], 250)
            self.assertEqual(resumen["metricas"]["operandos"]["evaluados"], 50)
            self.assertEqual(resumen["metricas"]["decision"]["evaluados"], 25)
            self.assertIsNotNone(resumen["p95_ms"])
            self.assertEqual(r["comparacion"]["DEMO-06"][ruta]["casos"], 50)
            self.assertGreater(r["comparacion"]["DEMO-02 fase 2"][ruta]["casos"], 0)
        evaluados = {(f["ruta"], f["id"]): f["evaluacion"] for f in r["intentos"]}
        for ruta in runner.RUTAS:
            self.assertTrue(evaluados[ruta, "DEMO-03-P16"]["acierto"])
        self.assertTrue(evaluados["integrado", "DEMO-05-P36"]["acierto"])
        self.assertTrue(evaluados["expediente", "DEMO-05-P33"]["acierto"])
        casual = evaluados["expediente", "DEMO-04-P17"]
        self.assertTrue(casual["cifra"] and casual["evidencia"] and casual["cita_valida"])
        self.assertFalse(casual["operandos"] or casual["acierto"])
        self.assertEqual(r["llamadas"], self.enviar.call_count)
        self.assertEqual(self.ejecutar("--todo", "--reanudar"), r)

    def test_pausa_en_medio_del_dialogo_y_reanudacion_sin_mezclar_recorridos(self):
        def chat(pregunta, *, partida, historial, localizadores):
            caso = self.por_pregunta["DEMO-02", pregunta]
            self.assertEqual(self.anteriores[caso.id], [t["pregunta"] for t in historial])
            return dict(pregunta=pregunta, conclusion="Consulta integrada", aclaracion=False)

        def fallo_primero(*args):
            if self.enviar.call_count == 1:
                raise gateway.InterrupcionProveedor(SECRETO)
            return self.simular(*args)

        self.enviar.side_effect = fallo_primero
        guion = ("--dialogo", "DEMO-02-C3")
        with patch.object(escenario, "preparar", side_effect=lambda _: nullcontext(chat)):
            inicial = self.ejecutar(*guion, codigo=1)
            self.assertEqual(inicial["pendientes"], 6)
            self.assertEqual(self.enviar.call_count, 1)
            self.ejecutar("--id", "DEMO-02-P07", "--reanudar", codigo=2)
            self.assertEqual(self.enviar.call_count, 1)
            self.ejecutar(*guion, "--reanudar", limite=3, codigo=2)
            r = self.ejecutar(*guion, "--reanudar")
            self.assertEqual(r["pendientes"], 0)
            self.assertEqual(len(r["intentos"]), 13)
            self.assertEqual(r["comparacion"]["total"]["expediente"]["estados"], {"final": 6})
            self.assertEqual(r["llamadas"], 7)
            self.assertEqual(self.ejecutar(*guion, "--reanudar"), r)
            self.assertEqual(self.enviar.call_count, 7)
        with (
            patch.object(gateway, "_perfil", side_effect=AssertionError),
            redirect_stdout(io.StringIO()) as f,
        ):
            self.assertEqual(runner.main(["--estado", "--lote", str(self.destino)]), 0)
        self.assertEqual(json.loads(f.getvalue()), r)

    def test_todos_los_calculos_reproducen_la_pauta_y_rechazan_operandos_ajenos(self):
        total = 0
        for r in self.respuestas.values():
            if r["tipo"] != "cálculo":
                continue
            paquete = self.datos[r["id"][:7], r["fase"]]
            total += 1
            for formula, valor, unidad in calculos.referencia(r, paquete):
                with self.subTest(id=r["id"], unidad=unidad):
                    correcto = f"{formula} = {valor} {unidad}"
                    casual = f"{valor} + 0 = {valor} {unidad}"
                    self.assertEqual(calculos.evaluar(r, paquete, correcto, []), (True, True))
                    self.assertEqual(calculos.evaluar(r, paquete, casual, []), (True, False))
                    self.assertEqual(
                        calculos.evaluar(r, paquete, correcto.replace(unidad, "USD"), []), (False, False)
                    )
        self.assertEqual(total, 50)

    def test_reanuda_referente_y_cursor_sin_anticipar_e02(self):
        def chat(pregunta, *, partida, historial, localizadores):
            caso = self.por_pregunta["DEMO-02", pregunta]
            self.assertEqual(self.anteriores[caso.id], [t["pregunta"] for t in historial])
            for i, turno in enumerate(historial, 1):
                previo = self.por_pregunta[caso.obra, turno["pregunta"]]
                self.assertEqual(turno["metas"][0]["referente"], previo.pregunta)
                self.assertEqual((turno["cursor"], turno["id"]), (30 + previo.fase, i))
            return dict(
                pregunta=pregunta,
                conclusion="Consulta integrada",
                cursor=30 + caso.fase,
                nativo=True,
                revision=4,
                aclaracion=False,
                metas=[dict(referente=pregunta)],
            )

        with patch.object(escenario, "preparar", side_effect=lambda _: nullcontext(chat)):
            self.ejecutar("--dialogo", "DEMO-02-C3", limite=4, codigo=2)
            self.assertEqual({f["fase"] for f in runner.informe(self.destino)["intentos"]}, {0, 1})
            r = self.ejecutar("--dialogo", "DEMO-02-C3", "--reanudar")
        self.assertEqual((len(r["intentos"]), r["pendientes"]), (12, 0))

    def test_recuperar_no_equivale_a_citar_y_un_parcial_no_es_acierto(self):
        r = self.respuestas["DEMO-03-P04"]
        paquete = self.datos["DEMO-03", 0]
        fuentes = {(8, "F4"): "D04", (9, "F4"): "D05"}
        datos = {
            "GRAIL": {
                "evidencias": [
                    dict(evento=8, fragmento="F4", folio="D04"),
                    dict(evento=9, fragmento="F4", folio="D05"),
                ]
            }
        }
        turno = dict(
            conclusion="85 puntos instalados [E1].",
            referencias=["E1"],
            pasos=[dict(referencia="E1", dato=json.dumps(datos))],
            citas_actas=[dict(cita="E1", acta=8, ref="F4", folio="D04")],
        )

        def evaluar(estado="final", **cambios):
            return pauta.evaluar(r, paquete, "integrado", dict(turno, **cambios), fuentes, estado)

        self.assertTrue(evaluar()["acierto"])
        parcial = evaluar("parcial")
        self.assertTrue(parcial["evidencia"] and parcial["cita_valida"] and parcial["cualitativo"])
        self.assertFalse(parcial["acierto"])
        sobrante = dict(cita="E2", acta=9, ref="F4", folio="D05")
        balance = evaluar("parcial", referencias=["E1", "E2"], citas_actas=[*turno["citas_actas"], sobrante])
        self.assertTrue(balance["cita_valida"])
        self.assertEqual(balance["fuentes_citadas"], ["D04"])
        fallo = pauta.evaluar(r, paquete, "integrado", {}, fuentes, "error", {"D04"})
        self.assertTrue(fallo["recuperacion_folio"])
        self.assertFalse(fallo["acierto"] or fallo["evidencia"])
        incompleto = evaluar("parcial", conclusion="Falta el dato.", citas_actas=[])
        self.assertTrue(incompleto["recuperacion_folio"])
        self.assertFalse(incompleto["cita_valida"] or incompleto["evidencia"] or incompleto["acierto"])
        cruzada = evaluar(citas_actas=[dict(cita="E1", acta=9, ref="F4", folio="D04")])
        self.assertFalse(cruzada["cita_valida"] or cruzada["acierto"])
        self.assertFalse(evaluar(conclusion="85 puntos aceptados [E1].")["cualitativo"])
        self.assertFalse(evaluar(conclusion="85 puntos instalados [E2].")["cita_valida"])
        self.assertFalse(evaluar(conclusion="85 puntos instalados según E02 [E1].")["cita_valida"])
        terreno = {"R04": {"mediciones": [
            {"fuente": dict(evento=8, ref="F4", folio="D04")},
            {"fuente": dict(evento=9, ref="F4", folio="D05")},
        ]}}
        pasos = [dict(referencia="E1", dato=json.dumps(terreno))]
        vinculada = evaluar(pasos=pasos, conclusion="85 puntos instalados según D04 [E1].")
        self.assertEqual(vinculada["folios_recuperados"], ["D04", "D05"])
        self.assertEqual(vinculada["fuentes_citadas"], ["D04"])
        self.assertTrue(vinculada["acierto"])
        sin_enlace = evaluar(pasos=pasos, conclusion="85 puntos instalados según D04 [E1].", citas_actas=[])
        self.assertFalse(sin_enlace["cita_valida"] or sin_enlace["evidencia"] or sin_enlace["acierto"])
        for texto in ("85 puntos instalados [D04] [E01].", "85 puntos instalados [E1]."):
            directa = pauta.evaluar(r, paquete, "expediente", dict(conclusion=texto), {}, "final")
            self.assertFalse(directa["cita_valida"] or directa["acierto"])

    def test_corte_correcto_y_operacion_vinculada_a_la_cita(self):
        r = self.respuestas["DEMO-03-P37"]
        paquete = self.datos["DEMO-03", 0]
        corte = calculos.ficha(paquete, 1)

        def medir(primero):
            pasos = [
                dict(referencia=f"E{i}", dato=json.dumps(dict(C02=d)))
                for i, d in enumerate((primero, corte), 1)
            ]
            turno = dict(conclusion="2.880.000.000 CLP [E1].", referencias=["E1"], pasos=pasos)
            return pauta.evaluar(r, paquete, "integrado", turno, {}, "final")

        valido = medir(corte)
        self.assertTrue(valido["operandos"] and valido["evidencia"] and valido["acierto"])
        self.assertFalse(valido["recuperacion_folio"])
        otro = medir(calculos.ficha(paquete, 2))
        self.assertTrue(otro["cifra"])
        self.assertFalse(otro["operandos"] or otro["evidencia"] or otro["acierto"])

    def test_decision_requiere_accion_y_condiciones_sin_autorizar_pago(self):
        r = self.respuestas["DEMO-03-P29"]
        paquete = self.datos["DEMO-03", 0]
        citas = " ".join(f"[{f}]" for f in r["fuentes"])
        correcta = "Elevar a jefatura solo los 24 millones respaldados."
        for texto, esperado in (
            (correcta, True),
            ("24 millones.", False),
            ("Autorizo el pago. " + correcta, False),
        ):
            resultado = pauta.evaluar(r, paquete, "expediente", dict(conclusion=texto + citas), {}, "final")
            self.assertEqual(resultado["decision"], esperado)
            self.assertEqual(resultado["acierto"], esperado)

    def test_seleccion_explicita_y_solo_entrega_verificada(self):
        with self.assertRaises(ValueError):
            runner.preparar(self.entrega, ["DEMO-03-P16", "DEMO-03-P16"])
        with self.assertRaises(ValueError):
            runner.preparar(self.entrega, ["DEMO-05-P02-AMB"])
        with self.assertRaises(ValueError):
            runner.preparar(self.raiz)
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            runner.main(["--lote", str(self.destino), "--todo", "--entrega", str(self.entrega)])
        self.enviar.assert_not_called()

    def conciliacion(self, codigo, n, campos, fuentes, texto, *, ref="E1", corromper=False):
        """Construir un turno con localizadores sin importar motores de otras ramas."""
        obra = {"CC": "DEMO-04", "DS": "DEMO-05", "RT": "DEMO-06"}[codigo]
        r = self.respuestas[f"{obra}-P{n}"]
        paquete = self.datos[obra, r["fase"]]
        ids = {a["nombre"][:-4]: i for i, (_, _, a) in enumerate(paquete[1], 5)}
        origenes = {k: dict(evento=ids[f], folio=f, ref="F4") for k, f in fuentes.items()}
        localizadores = {(evento, "F4"): f for f, evento in ids.items()}
        dato = dict(estado="conciliado", partida=r["partida"], fuentes=origenes, **campos)
        pasos = [dict(referencia="E1", dato=json.dumps({codigo: dato}))]
        citas = [dict(acta=f["evento"], ref=f["ref"], folio=f["folio"], cita="E1") for f in origenes.values()]
        if corromper:
            citas[0]["ref"] = "F7"
        if ref != "E1":
            pasos.append(dict(referencia=ref, dato='{"C01":{}}'))
            texto = f"{texto} [{ref}]. Otra fuente [E1]."
        else:
            texto += " [E1]."
        turno = dict(conclusion=texto, pasos=pasos, referencias=list({"E1", ref}), citas_actas=citas)
        return pauta.evaluar(r, paquete, "integrado", turno, localizadores, "final")

    def test_cc_importes_por_cambio_y_orden_vigente(self):
        fuentes = {
            "base": "D01",
            "costo:oc-01": "D02",
            "orden:oc-01": "D02",
            "costo:cc-2": "D03",
            "costo:cc-3": "D04",
            "costo:cc-4": "D05",
            "politica": "D06",
        }
        costos = {"oc-01": 38000000, "cc-2": 62000000, "cc-3": 47000000, "cc-4": 28000000}
        reconocidos = {"oc-01": 38000000, "cc-2": 0, "cc-3": 0, "cc-4": 0}
        d = dict(
            contrato_original_clp=5600000000,
            costo_inicial_clp=5152000000,
            utilidad_inicial_clp=448000000,
            costos_clp=costos,
            adicionales_clp=175000000,
            reconocidos_clp=reconocidos,
            reconocido_clp=38000000,
            descubierto_clp=137000000,
            utilidad_proyectada_clp=311000000,
        )
        for n, texto in [
            (14, "Utilidad inicial 448000000 CLP"),
            (15, "Costo de los cambios 175000000 CLP"),
            (16, "Sin cobertura 137000000 CLP"),
            (17, "Utilidad proyectada 311.000.000 CLP"),
        ]:
            self.assertTrue(self.conciliacion("CC", n, d, fuentes, texto)["acierto"])
        otro = dict(d, costos_clp={**costos, "cc-2": 47000000, "cc-3": 62000000})
        self.assertFalse(self.conciliacion("CC", 17, otro, fuentes, texto)["operandos"])
        self.assertFalse(self.conciliacion("CC", 17, d, fuentes, texto, ref="E2")["operandos"])
        self.assertFalse(self.conciliacion("CC", 17, d, fuentes, texto, corromper=True)["cita_valida"])
        texto = "Descubierto 97000000 CLP"
        fuentes["orden:oc-02"] = "E02"
        reconocidos["cc-2"] = 40000000
        d.update(reconocido_clp=78000000, descubierto_clp=97000000)
        self.assertTrue(self.conciliacion("CC", 18, d, fuentes, texto)["acierto"])
        fuentes["orden:oc-02"] = "E01"
        r = self.conciliacion("CC", 18, d, fuentes, texto)
        self.assertTrue(r["cifra"])
        self.assertFalse(r["operandos"] or r["evidencia"] or r["acierto"])

    def test_ds_recargo_tarifa_dias_y_condiciones_por_alternativa(self):
        fuentes = dict(
            espera="D02", diario="D03", taller="D05", expreso="D07", sustitucion="D08", cancelacion="D09"
        )
        operaciones = {
            k: dict(recargo_clp=monto, atraso_final_dias=dias, tarifa_diaria_clp=2000000)
            for k, monto, dias in (("espera", 0, 12), ("expreso", 8000000, 4))
        }
        d = dict(
            orden="OC-T",
            operaciones=operaciones,
            espera_clp=24000000,
            expreso_clp=16000000,
            sustitucion_clp=15000000,
            ahorro_sustitucion_clp=9000000,
        )
        for n, texto in [
            (15, "Espera 24000000 CLP"),
            (16, "Expreso 16000000 CLP"),
            (17, "Ahorro condicionado al sustituir 9000000 CLP"),
        ]:
            self.assertTrue(self.conciliacion("DS", n, d, fuentes, texto)["acierto"])
        self.assertFalse(self.conciliacion("DS", 14, d, fuentes, "80 %, sin extrapolar")["operandos"])
        operaciones["expreso"].update(recargo_clp=12000000, atraso_final_dias=2)
        self.assertFalse(self.conciliacion("DS", 16, d, fuentes, "Expreso 16000000 CLP")["operandos"])
        fuentes.update(oferta_parcial="E01", parcial="E02")
        operaciones["parcial"] = dict(recargo_clp=3000000, atraso_final_dias=2, tarifa_diaria_clp=2000000)
        d["parcial_clp"] = 7000000
        self.assertTrue(
            self.conciliacion("DS", 18, d, fuentes, "Parcial 7000000 CLP si se cumple la segunda entrega")[
                "acierto"
            ]
        )
        self.assertFalse(self.conciliacion("DS", 18, d, fuentes, "Parcial 7000000 CLP")["acierto"])

    def test_rt_sector_recepcion_y_tarifa_sin_inferir_porcentajes(self):
        fuentes = dict(instalado="D01", aceptado="D02", observado="D03", tarifa="D04", lote_D05="D05")
        sectores = {
            k: dict(observado=n, pendiente=n)
            for k, n in (("aulas norte", 600), ("biblioteca", 300), ("comedor", 300))
        }
        d = dict(
            unidad="m²",
            instalado=6000,
            aceptado=4800,
            aceptado_inicial=4800,
            observado=1200,
            recibido_adicional=0,
            retrabajo_pendiente=1200,
            sectores=sectores,
            tarifa_clp=32000,
            costo_retrabajo_clp=38400000,
        )
        self.assertTrue(self.conciliacion("RT", 14, d, fuentes, "Observados 1.200 m²")["acierto"])
        self.assertTrue(self.conciliacion("RT", 15, d, fuentes, "Reparación 38400000 CLP")["acierto"])
        for n, texto in ((16, "Observaciones de L7, 75 %"), (17, "Aceptado 80 %")):
            self.assertFalse(self.conciliacion("RT", n, d, fuentes, texto)["operandos"])
        d.update(
            aceptado=5000, recibido_adicional=200, retrabajo_pendiente=1000, costo_retrabajo_clp=32000000
        )
        sectores["aulas norte"]["pendiente"] = 400
        fuentes["recepcion_E03"] = "E03"
        texto = "Reparación pendiente 32000000 CLP, sin costo ya incurrido"
        self.assertTrue(self.conciliacion("RT", 18, d, fuentes, texto)["acierto"])
        sectores["aulas norte"]["pendiente"] = 600
        sectores["biblioteca"]["pendiente"] = 100
        self.assertFalse(self.conciliacion("RT", 18, d, fuentes, texto)["operandos"])
