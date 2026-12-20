"""#159. El chat autorizado recupera cada cierre de señalización en su propia obra."""
import asyncio
from contextlib import closing
import csv
import importlib.util
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mvp"))

import actas_grail
import gestion
import grail_obras
import escenario
from sinteticas import expedientes, generar
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan


class Cierres(unittest.TestCase):
    def test_v1_advierte_sin_reasignar_ni_exponer_el_fragmento(self):
        entrega = Path(self.enterContext(tempfile.TemporaryDirectory())) / "v1"
        generar.entrega(entrega, "v1")
        self.enterContext(patch.dict(os.environ, OBRA_DB=str(entrega / "ensayo.sqlite3")))
        api, _ = expedientes.registrar(gestion, "prueba", secrets.token_urlsafe(24))
        for obra in sorted((entrega / "obras").iterdir()):
            with self.subTest(obra=obra.name):
                with self.assertWarnsRegex(UserWarning, f"{obra.name} v1 .*D14, D18, D22, D26"):
                    paquete = expedientes.expediente(obra, 0)
                ctx = expedientes.cargar_obra(api, paquete)
                principal, *otras = [p["codigo"] for p in paquete[0][-1][1]["partidas"]]
                vista = api("agentes", dict(ctx, accion="ver", partida=principal))
                cierres = [r for r in vista["registros"] if r["tipo"] == "acta"
                           and r["nombre"] in {"D14.txt", "D18.txt", "D22.txt", "D26.txt"}]
                self.assertEqual(len(cierres), 4)
                for acta in cierres:
                    self.assertFalse(acta["consultables"])
                    self.assertFalse(actas_grail.fragmentos(acta, principal, set(otras), acta["datos"]["corte"]))

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_cierre_por_obra_partida_y_nc(self):
        raiz = Path(self.enterContext(tempfile.TemporaryDirectory()))
        entrega = raiz / "v2"
        generar.entrega(entrega, "v2")
        self.enterContext(patch.dict(os.environ, OBRA_DB=str(raiz / "ensayo.sqlite3")))
        self.enterContext(patch("gateway.opciones", return_value=[dict(id="agente")]))
        self.enterContext(patch("gateway._enviar", side_effect=AssertionError("Proveedor externo")))
        api, _ = expedientes.registrar(gestion, "prueba", secrets.token_urlsafe(24))
        ids = [f"DEMO-0{i}-P{p}" for i in range(2, 7) for p in (36, 40, 44, 48)]
        casos, bases, _ = escenario.leer(entrega, ids)
        obras = {}
        # NC y folio coinciden entre las cinco obras de la misma cuenta.
        for (obra, fase), paquete in bases.items():
            ctx = expedientes.cargar_obra(api, paquete)
            with closing(gestion.conectar()) as con:
                destino = raiz / ".grail" / Path(gestion.ruta_gestion()).name
                while asyncio.run(grail_obras.proyectar(con, destino, ctx["id"])):
                    pass
            with (entrega / "obras" / obra / "base" / "calidad.csv").open(encoding="utf8") as archivo:
                obras[obra] = ctx, {r["partida"]: r for r in csv.DictReader(archivo, delimiter=";")}
        self.assertEqual(len(casos), 20)
        for caso in casos:
            with self.subTest(id=caso.id):
                ctx, calidad = obras[caso.obra]
                p = caso.partida
                nc, fecha = calidad[p]["referencia"], calidad[p]["fecha"]
                base = dict(ctx, partida=p)
                vista = api("agentes", dict(base, accion="ver"))
                acta, = [r for r in vista["registros"] if r["tipo"] == "acta"]
                folio = Path(acta["nombre"]).stem
                metas = [dict(objetivo=o, herramientas=["buscar_grail"], partida=p, identificador=nc)
                         for o in ("Alcance del registro", "Cierre documentado", "Recepción de cantidades")]
                texto = (f"{nc} de {p} cubre la señalización [E1]. "
                         f"Al {fecha} se repuso la identificación del sector según {folio} [E1]. "
                         "El cierre limitado a señalización excluye la recepción de cantidades [E1].")
                busqueda = peticion("a", "buscar_grail", consulta=nc, entidad=p, modo="document")
                turnos = [plan(*metas), conforme(3), llamadas(busqueda), fin(texto)]
                with patch("gateway.turno", side_effect=turnos):
                    r = api("agentes", dict(base, accion="chat", pregunta=caso.pregunta, consentimiento=True,
                            compartir_texto=True, proveedor="agente", cursor=vista["cursor"]))["chat"][-1]
                self.assertFalse(r["parcial"] or r["aclaracion"])
                self.assertEqual(r["conclusion"], texto)
                self.assertEqual(r["citas_actas"], [dict(acta=acta["id"], ref="F4", folio=folio, cita="E1")])
                datos = json.loads(r["pasos"][0]["dato"])["GRAIL"]
                self.assertEqual({f["partida"] for f in datos["evidencias"]}, {p})
                self.assertEqual({f["ubicacion"]["corte"] for f in datos["evidencias"]}, {fecha})
