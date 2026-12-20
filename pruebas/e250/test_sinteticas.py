"""E250-15. Línea base, asociación de señalización, dos holguras y aislamiento del evaluador."""

import csv
import json
import os
import secrets
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mvp"))

import agentes_obra
import escenario
import gateway
import gestion
import lote
import obras
from sinteticas import expedientes, generar
from test_ag16 import plan
from test_harness import conforme, fin, llamadas, peticion


def leer(ruta):
    return json.loads(ruta.read_text(encoding="utf-8"))


def filas(ruta):
    with ruta.open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo, delimiter=";"))


class Entrega(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.raiz = Path(tmp.name)
        cls.v1, cls.v2 = cls.raiz / "v1", cls.raiz / "v2"
        cls.versiones = leer(generar.HERE / "versiones.json")
        cls.huellas = {v: generar.entrega(cls.raiz / v, v) for v in ("v1", "v2")}

    def test_identificadores_y_linea_base(self):
        ids = [f"DEMO-0{i}-P{j:02}" for i in range(2, 7) for j in range(1, 51)]
        series = []
        for version, ruta in (("v1", self.v1), ("v2", self.v2)):
            manifiesto = self.versiones[version]
            self.assertEqual(self.huellas[version], manifiesto["sha256"])
            self.assertEqual(sum(x.is_file() for x in ruta.rglob("*")), manifiesto["archivos"])
            with self.assertRaises(FileExistsError):
                generar.entrega(ruta)
            casos, _, _ = escenario.leer(ruta, ids)
            self.assertEqual([c.id for c in casos], ids)
            self.assertEqual(len(casos), manifiesto["preguntas"])
            series.append(casos)
            for obra in sorted((ruta / "evaluacion").iterdir()):
                respuestas = leer(obra / "respuestas.json")
                self.assertEqual([r["id"] for r in respuestas], [c.id for c in casos if c.obra == obra.name])
                for caso, r in zip((c for c in casos if c.obra == obra.name), respuestas, strict=True):
                    self.assertEqual(
                        (r["pregunta"], r["fase"], r.get("partida")), (caso.pregunta, caso.fase, caso.partida)
                    )
                    self.assertTrue(all(int(f[1:]) <= caso.fase for f in r["fuentes"] if f.startswith("E")))
        campos = self.versiones["v2"]["enunciados_modificados"]
        cambiadas = {f"DEMO-0{i}-{n}" for i in range(2, 7) for n in campos["todas_las_obras"]}
        cambiadas.update("DEMO-05-" + n for n in campos["DEMO-05"])
        self.assertEqual(len(cambiadas), 21)
        self.assertEqual({a.id for a, b in zip(*series, strict=True) if a.pregunta != b.pregunta}, cambiadas)
        self.assertEqual([a.fase for a in series[0]], [b.fase for b in series[1]])

    def test_veinte_asociaciones_y_archivo_por_partida(self):
        carpeta = self.raiz / "prueba"
        carpeta.mkdir()
        self.enterContext(patch.dict(os.environ, OBRA_DB=str(carpeta / "serie.sqlite3")))
        self.enterContext(patch.object(gateway, "_enviar", side_effect=AssertionError("Proveedor externo")))
        api, _ = expedientes.registrar(gestion, "ensayo", secrets.token_urlsafe(24))
        cantidad = 0
        for ruta in sorted((self.v2 / "obras").iterdir()):
            with self.subTest(obra=ruta.name):
                paquete = expedientes.expediente(ruta, 3)
                with patch.object(gestion, "guardar", wraps=gestion.guardar) as alta:
                    ctx = expedientes.cargar_obra(api, paquete)
                self.assertIs(alta.call_args_list[0].args[1]["sintetico"], True)
                self.assertEqual(alta.call_count, 4)
                respuestas = leer(self.v2 / "evaluacion" / ruta.name / "respuestas.json")
                principal = paquete[0][-1][1]["partidas"][0]["codigo"]
                vista = api("agentes", dict(ctx, accion="ver", partida=principal))
                actas = [r for r in vista["registros"] if r["tipo"] == "acta"]
                self.assertEqual(len(actas), 25)
                self.assertTrue(all(r["consultables"] for r in actas))
                for t, fila in enumerate(filas(ruta / "base" / "calidad.csv")):
                    pregunta = respuestas[35 + 4 * t]
                    partida = fila["partida"]
                    self.assertNotEqual(partida, principal)
                    self.assertEqual(pregunta["partida"], partida)
                    self.assertIn(fila["referencia"], pregunta["pregunta"])
                    self.assertIn(partida, pregunta["pregunta"])
                    self.assertIn(partida + " solo señalización, sin recepción", pregunta["esperado"])
                    folio = f"D{14 + 4 * t}"
                    self.assertEqual(pregunta["fuentes"], [folio, "calidad.csv"])
                    vista = api("agentes", dict(ctx, accion="ver", partida=partida))
                    (acta,) = [r for r in vista["registros"] if r["tipo"] == "acta"]
                    self.assertEqual(acta["nombre"], folio + ".txt")
                    self.assertEqual(acta["datos"]["corte"], fila["fecha"])
                    self.assertEqual(acta["fragmentos"]["F3"]["texto"], "Partida vinculada: " + partida)
                    cuerpo = acta["fragmentos"]["F4"]["texto"]
                    self.assertIn(f"Registro {fila['referencia']} de {partida}.", cuerpo)
                    self.assertIn("sin recepción de cantidades", cuerpo)
                    self.assertEqual(acta["consultables"], 1)
                    cantidad += 1
        self.assertEqual(cantidad, 20)

    def test_rechaza_partidas_cruzadas_y_pregunta_de_otra_partida(self):
        raiz = self.raiz / "alterada"
        shutil.copytree(self.v2, raiz)
        base = raiz / "obras" / "DEMO-05" / "base"
        acta = base / "documentos" / "D14.txt"
        preguntas = raiz / "evaluacion" / "DEMO-05" / "preguntas.csv"
        for archivo, antes, despues in (
            (acta, "vinculada: W5-001", "vinculada: TAB"),
            (acta, "NC-1 de W5-001", "NC-1 de W5-002"),
            (base / "calidad.csv", "NC-1;W5-001", "NC-1;W5-002"),
            (preguntas, ";W5-001;", ";W5-002;"),
            (preguntas, "NC-1,", "NC-2,"),
        ):
            with self.subTest(archivo=archivo, cambio=antes):
                original = archivo.read_bytes()
                archivo.write_bytes(original.replace(antes.encode(), despues.encode()))
                with self.assertRaises(ValueError):
                    escenario.leer(raiz, ["DEMO-05-P36"])
                archivo.write_bytes(original)

    def test_holguras_independientes_y_control_de_aclaracion(self):
        obra = "DEMO-05"
        raiz = self.v2 / "evaluacion" / obra
        base = self.v2 / "obras" / obra / "base"
        variantes = self.versiones["v2"]["variantes"]
        ids = [obra + "-P02", *variantes]
        (suministro, programa, ambigua), _, _ = escenario.leer(self.v2, ids)
        self.assertIn("suministro", suministro.pregunta)
        self.assertIn("OC-T", suministro.pregunta)
        self.assertIn("CPM", programa.pregunta)
        self.assertEqual(ambigua.pregunta, escenario.leer(self.v1, ids[:1])[0][0].pregunta)
        (hito,) = filas(base / "hitos_suministro.csv")
        ventana = (
            date.fromisoformat(hito["limite_sin_atraso"]) - date.fromisoformat(hito["compromiso"])
        ).days
        corte = obras.validar(leer(base / "corte-4.json"))
        holgura = next(p["holgura"] for p in corte["partidas"] if p["codigo"] == programa.partida)
        self.assertEqual((ventana, holgura), (2, 104))
        self.assertEqual(leer(raiz / "respuestas.json")[1]["esperado"], f"{ventana} días")
        cpm, duda = leer(raiz / "respuestas_variantes.json")
        self.assertEqual([cpm["id"], duda["id"]], variantes)
        self.assertEqual(cpm["esperado"], f"{holgura} días")
        self.assertTrue(duda["aclaracion"])

    def test_medidor_sin_soluciones_y_cambio_de_partida_en_un_mismo_lote(self):
        raiz = self.raiz / "sin-soluciones"
        shutil.copytree(self.v2, raiz)
        ids = ["DEMO-05-P36", "DEMO-05-P02-AMB"]
        huella = escenario.leer(raiz, ids)[-1]
        for archivo in (raiz / "evaluacion").rglob("*.json"):
            archivo.unlink()
        shutil.rmtree(raiz / "equipo")
        shutil.rmtree(raiz / "obras" / "DEMO-05" / "eventos")
        casos, datos, nueva = escenario.leer(raiz, ids)
        self.assertEqual(huella, nueva)

        # Solo se simula el modelo. El SDK local proyecta y recupera el documento por contenido.
        meta = {"objetivo": "Alcance del cierre", "herramientas": ["buscar_grail"], "partida": "W5-001"}
        respuestas = [
            plan(meta),
            conforme(),
            llamadas(
                peticion(
                    "c",
                    "buscar_grail",
                    consulta="cierre señalización NC-1",
                    entidad="W5-001",
                    modo="document",
                )
            ),
            fin("Se corrigió la señalización, sin recepción de cantidades [E1]."),
            plan(aclaracion="¿Te refieres a la ventana del suministro o a la holgura de programa?"),
        ]
        realizados = []
        original = agentes_obra.consultar

        def capturar(b, v, revisar, sid):
            resultado = original(b, v, revisar, sid)
            realizados.append((v["partida"], resultado["citas_actas"], resultado["aclaracion"]))
            return resultado

        destino = self.raiz / "lote"
        with (
            lote.abrir(destino, {"cantidad": 2}, False) as db,
            patch.object(agentes_obra, "consultar", side_effect=capturar),
            patch.object(gateway, "modelos", return_value=["prueba"]),
            patch.object(gateway, "_enviar", side_effect=[{"choices": [{"message": r}]} for r in respuestas]),
        ):
            perfil = {"modelo": "prueba", "base": "http://127.0.0.1/v1"}
            lote.Serie(db, perfil, "prueba-local", 5, lambda _: None).ejecutar(casos, datos)
        self.assertEqual([r["estado"] for r in lote.informe(destino)["intentos"]], ["final", "aclaracion"])
        self.assertEqual(realizados[0][0], "W5-001")
        self.assertEqual(realizados[0][1][0]["folio"], "D14")
        self.assertEqual(realizados[1], ("TAB", [], True))
