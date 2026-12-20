"""Una obra sintética y una fase por SQLite temporal. El chat solo recibe su propia pregunta."""

import asyncio
import base64
import csv
import hashlib
import json
import os
import re
import secrets
import tempfile
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch

import agentes_obra
import gestion
import grail_obras


@dataclass(frozen=True)
class Caso:
    id: str
    fase: int
    pregunta: str

    @property
    def obra(self):
        return self.id.split("-P")[0]


def leer(raiz, ids):
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Faltan casos o hay duplicados.")
    casos, datos = [], {}
    for codigo in ids:
        if not re.fullmatch(r"DEMO-0[2-6]-P(0[1-9]|[1-4][0-9]|50)", codigo):
            raise ValueError("Identificador inválido.")
        obra = codigo.split("-P")[0]
        with (raiz / "evaluacion" / obra / "preguntas.csv").open(encoding="utf-8-sig") as f:
            (fila,) = [x for x in csv.DictReader(f, delimiter=";") if x["id"] == codigo]
        caso = Caso(codigo, int(fila["fase"]), fila["pregunta"])
        if caso.fase not in range(4) or not 2 <= len(caso.pregunta.strip()) <= 500:
            raise ValueError("Fase o pregunta inválida.")
        casos.append(caso)
        clave = (obra, caso.fase)
        if clave not in datos:
            datos[clave] = expediente(raiz / "obras" / obra, caso.fase)
    # La misma instantánea que se usará al ejecutar. Nunca se leen las soluciones ni eventos futuros.
    huella = hashlib.sha256()
    for c in casos:
        huella.update(json.dumps(vars(c), sort_keys=True).encode())
    for paquete in datos.values():
        huella.update(json.dumps(paquete, sort_keys=True).encode())
    return casos, datos, huella.hexdigest()


def expediente(raiz, fase):
    base = raiz / "base"
    with (base / "avance.csv").open(encoding="utf-8-sig") as f:
        fechas = sorted({r["fecha"] for r in csv.DictReader(f, delimiter=";")})
    if len(fechas) != 4:
        raise ValueError("Se requieren los cuatro cortes de la serie.")
    cortes = [
        (fecha, json.loads((base / f"corte-{i}.json").read_text(encoding="utf-8")))
        for i, fecha in enumerate(fechas, 1)
    ]
    archivos = [base / "documentos" / f"D{i:02}.txt" for i in range(1, 27)]
    archivos += [raiz / "eventos" / f"E{i:02}.txt" for i in range(1, fase + 1)]
    actas = []
    for ruta in archivos:
        contenido = ruta.read_bytes()
        lineas = contenido.decode("utf-8").splitlines()
        folio, corte, _ = lineas[1].split(" | ", 2)
        if folio != ruta.stem or raiz.name not in lineas[0] or "Registro sintético" not in lineas[-1]:
            raise ValueError("El acta no corresponde al conjunto sintético.")
        actas.append((corte, {"nombre": ruta.name, "base64": base64.b64encode(contenido).decode()}))
    return cortes, actas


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
        gestion.preparar()
        prefijo = "/api/gestion/"
        alta = {"usuario": "ensayo", "nombre": "Prueba sintética", "clave": secrets.token_urlsafe(24)}
        _, token = gestion.operar("POST", prefijo + "registro", json.dumps(alta), "")
        sid = gestion.sesion(gestion.COOKIE + "=" + token)
        ctx = {}
        for revision, (corte, ficha) in enumerate(cortes, 1):
            b = dict(ctx, accion="guardar", obra=ficha, corte=corte)
            r, _ = gestion.operar("POST", prefijo + "obra", json.dumps(b), sid)
            ctx = {"id": r["id"], "revision": revision}
        ctx["partida"] = cortes[-1][1]["partidas"][0]["codigo"]
        vista = agentes_obra.operar(dict(ctx, accion="ver"), sid)
        for corte, archivo in actas:
            b = dict(ctx, accion="acta", cursor=vista["cursor"], archivo=archivo, corte=corte)
            vista = agentes_obra.operar(b, sid)
        destino = Path(carpeta) / ".grail" / Path(gestion.ruta_gestion()).name
        destino.mkdir(parents=True)
        with closing(gestion.conectar()) as con:
            while asyncio.run(grail_obras.proyectar(con, destino, ctx["id"])):
                pass
        vista = agentes_obra.operar(dict(ctx, accion="ver"), sid)
        if vista["pendientes"] or sum(r["tipo"] == "acta" for r in vista["registros"]) != len(actas):
            raise ValueError("Proyección de GRAIL incompleta.")
        ctx.update(
            accion="chat",
            cursor=vista["cursor"],
            consentimiento=True,
            compartir_texto=True,
            proveedor="deepseek",
        )

        def revisar():
            with closing(gestion.conectar()) as con:
                agentes_obra.contexto(con, ctx, sid)

        # Consultar no persiste el diálogo. Cada medida empieza en un hilo independiente.
        def consultar(pregunta):
            return agentes_obra.consultar(dict(ctx, pregunta=pregunta), vista, revisar, sid)

        yield consultar
