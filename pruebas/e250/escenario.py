"""Una obra sintética y una fase por SQLite temporal. El chat solo recibe su propia pregunta."""

import asyncio
import csv
import hashlib
import json
import os
import re
import secrets
import tempfile
from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch

import actas_grail
import agentes_obra
import gestion
import grail_obras
from sinteticas.expedientes import cargar_obra, comprobar_ambito, expediente, registrar, version


@dataclass(frozen=True)
class Caso:
    id: str
    fase: int
    pregunta: str
    partida: str | None = None

    @property
    def obra(self):
        return self.id.split("-P")[0]


def leer(raiz, ids):
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Faltan casos o hay duplicados.")
    casos, datos = [], {}
    nueva = version(raiz) == "v2"
    for codigo in ids:
        identificador = re.fullmatch(r"(DEMO-0[2-6])-P(?:0[1-9]|[1-4][0-9]|50)(-[A-Z]{2,10})?", codigo)
        if not identificador or (identificador[2] and not nueva):
            raise ValueError("Identificador inválido.")
        obra = identificador[1]
        cuestionario = "variantes.csv" if identificador[2] else "preguntas.csv"
        with (raiz / "evaluacion" / obra / cuestionario).open(encoding="utf-8-sig") as f:
            (fila,) = [x for x in csv.DictReader(f, delimiter=";") if x["id"] == codigo]
        caso = Caso(codigo, int(fila["fase"]), fila["pregunta"], fila["partida"] if nueva else None)
        if caso.fase not in range(4) or not 2 <= len(caso.pregunta.strip()) <= 500:
            raise ValueError("Fase o pregunta inválida.")
        casos.append(caso)
        clave = (obra, caso.fase)
        if clave not in datos:
            datos[clave] = expediente(raiz / "obras" / obra, caso.fase)
        if nueva:
            cortes, _ = datos[clave]
            principal = cortes[-1][1]["partidas"][0]["codigo"]
            comprobar_ambito(raiz / "obras" / obra, principal, caso.partida, caso.pregunta)
    # La misma instantánea que se usará al ejecutar. Nunca se leen las soluciones ni eventos futuros.
    huella = hashlib.sha256()
    for c in casos:
        huella.update(json.dumps(vars(c), sort_keys=True).encode())
    for paquete in datos.values():
        huella.update(json.dumps(paquete, sort_keys=True).encode())
    return casos, datos, huella.hexdigest()


@contextmanager
def preparar(paquete):
    cortes, actas = paquete
    with (
        tempfile.TemporaryDirectory() as carpeta,
        patch.dict(
            os.environ,
            OBRA_DB=str(Path(carpeta) / "serie.sqlite3"),
            ODINIA_TRAZAS="",
            ODINIA_E5="",
            ODINIA_RERANKER="",
        ),
    ):
        api, sid = registrar(gestion, "ensayo", secrets.token_urlsafe(24))
        ctx = cargar_obra(api, paquete)
        destino = Path(carpeta) / ".grail" / Path(gestion.ruta_gestion()).name
        destino.mkdir(parents=True)
        with closing(gestion.conectar()) as con:
            while asyncio.run(grail_obras.proyectar(con, destino, ctx["id"])):
                pass
        principal = cortes[-1][1]["partidas"][0]["codigo"]
        cantidades = Counter(x[0] for x in actas)
        vistas = {}
        for partida in sorted({principal, *cantidades}):
            vista = api("agentes", dict(ctx, accion="ver", partida=partida))
            total = sum(r["tipo"] == "acta" for r in vista["registros"])
            if vista["pendientes"] or total != cantidades[partida]:
                raise ValueError("Proyección de GRAIL incompleta.")
            vistas[partida] = vista

        # El historial de ensayo nunca se escribe en la cartera.
        def consultar(pregunta, *, partida=principal, historial=(), localizadores=None):
            vista = dict(vistas[partida], chat=list(historial))
            if localizadores is not None:
                otras = {p["codigo"] for p in cortes[-1][1]["partidas"]} - {partida}
                for r in vista["registros"]:
                    if r["tipo"] == "acta" and r["consultables"]:
                        for f in actas_grail.fragmentos(r, partida, otras, r["datos"]["corte"]):
                            localizadores[r["id"], f["ref"]] = f["folio"]
            b = dict(
                ctx,
                partida=partida,
                accion="chat",
                cursor=vista["cursor"],
                consentimiento=True,
                compartir_texto=True,
                proveedor="deepseek",
                pregunta=pregunta,
            )

            def revisar():
                with closing(gestion.conectar()) as con:
                    agentes_obra.contexto(con, b, sid)

            return agentes_obra.consultar(b, vista, revisar, sid)

        yield consultar
