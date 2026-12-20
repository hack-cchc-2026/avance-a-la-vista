"""Entrada común al cargador de la cartera y al medidor. Solo lee fuentes de la obra."""

import base64
import csv
import json
import re
import warnings
from collections import Counter


def version(raiz):
    archivo = raiz / "version.txt"
    if not archivo.exists():
        return "v1"
    if archivo.read_text(encoding="utf-8").strip() != "v2":
        raise ValueError("Versión de entrega desconocida.")
    return "v2"


def _calidad(ruta):
    with ruta.open(encoding="utf-8-sig") as f:
        filas = list(csv.DictReader(f, delimiter=";"))
    registro = {r["referencia"]: (r["partida"], r["fecha"]) for r in filas if r["estado"] == "cerrado"}
    if len(registro) != len(filas) or len(filas) != 4:
        raise ValueError("Se esperaban cuatro cierres de señalización independientes.")
    return registro


def comprobar_ambito(raiz, principal, partida, pregunta):
    """La selección del chat debe coincidir con la NC y el código que ve el usuario."""
    cierres = re.findall(r"\bNC-\d+\b", pregunta)
    if partida == principal and not cierres:
        return
    calidad = _calidad(raiz / "base" / "calidad.csv")
    if (
        len(cierres) != 1
        or cierres[0] not in calidad
        or calidad[cierres[0]][0] != partida
        or partida not in re.findall(r"[A-Z0-9_-]+", pregunta)
    ):
        raise ValueError("El ámbito de la pregunta difiere del cierre de señalización.")


def expediente(raiz, fase):
    if fase not in range(4):
        raise ValueError("Fase fuera de la serie.")
    base = raiz / "base"
    with (base / "avance.csv").open(encoding="utf-8-sig") as f:
        fechas = sorted({r["fecha"] for r in csv.DictReader(f, delimiter=";")})
    if len(fechas) != 4:
        raise ValueError("Se requieren los cuatro cortes de la serie.")
    cortes = [
        (fecha, json.loads((base / f"corte-{i}.json").read_text(encoding="utf-8")))
        for i, fecha in enumerate(fechas, 1)
    ]
    partidas = [p["codigo"] for p in cortes[-1][1]["partidas"]]
    nueva = version(raiz.parent.parent) == "v2"
    calidad = _calidad(base / "calidad.csv") if nueva else {}
    archivos = [base / "documentos" / f"D{i:02}.txt" for i in range(1, 27)]
    archivos += [raiz / "eventos" / f"E{i:02}.txt" for i in range(1, fase + 1)]
    actas = []
    conflictos = []
    for ruta in archivos:
        contenido = ruta.read_bytes()
        lineas = contenido.decode("utf-8").splitlines()
        folio, corte, _ = lineas[1].split(" | ", 2)
        if folio != ruta.stem or raiz.name not in lineas[0] or "Registro sintético" not in lineas[-1]:
            raise ValueError("El acta no corresponde al conjunto sintético.")
        partida = partidas[0]  # El cargador original vinculaba todas las actas a la partida principal.
        cierre = re.match(r"Registro (NC-\d+) de ([A-Z0-9_-]+)\.", lineas[4]) if len(lineas) > 4 else None
        if nueva:
            cabecera = re.fullmatch(r"Partida vinculada: ([A-Z0-9_-]{1,20})", lineas[2])
            if not cabecera or cabecera[1] not in partidas:
                raise ValueError(f"Partida desconocida en {folio}.")
            partida = cabecera[1]
            if cierre:
                if cierre[2] != partida or calidad.pop(cierre[1], None) != (partida, corte):
                    raise ValueError(f"El cierre de {folio} difiere del encabezado o de calidad.csv.")
            elif partida != partidas[0]:
                raise ValueError(f"Falta identificar el cierre de {folio}.")
        elif (
            len(lineas) > 2
            and lineas[2].startswith("Partida vinculada: ")
            and lineas[2] != f"Partida vinculada: {partida}"
        ):
            raise ValueError("La entrega con varias partidas requiere su versión.")
        elif cierre and cierre[2] != partida:
            # La línea base se conserva intacta. El diagnóstico no se pasa al chat.
            conflictos.append(folio)
        archivo = {"nombre": ruta.name, "base64": base64.b64encode(contenido).decode()}
        actas.append((partida, corte, archivo))
    if calidad:
        raise ValueError("Faltan los respaldos de calidad.csv.")
    if conflictos:
        warnings.warn(
            f"{raiz.name} v1 · Conflicto de partida en cierres de NC ({', '.join(conflictos)}). "
            "Se conserva la asociación original. Usa v2 para consultar los cierres.",
            stacklevel=2,
        )
    return cortes, actas


def registrar(gestion, usuario, clave):
    """Registrar la cuenta en la base temporal elegida por el proceso llamador."""
    gestion.preparar()
    prefijo = "/api/gestion/"
    alta = {"usuario": usuario, "nombre": "Prueba sintética", "clave": clave}
    _, token = gestion.operar("POST", prefijo + "registro", json.dumps(alta), "")
    sid = gestion.sesion(gestion.COOKIE + "=" + token)

    def api(ruta, datos):
        return gestion.operar("POST", prefijo + ruta, json.dumps(datos), sid)[0]

    return api, sid


def cargar_obra(api, paquete):
    cortes, actas = paquete
    ctx = {}
    for revision, (corte, ficha) in enumerate(cortes, 1):
        b = dict(ctx, accion="guardar", obra=ficha, corte=corte)
        if revision == 1:
            b["sintetico"] = True
        ctx = {"id": api("obra", b)["id"], "revision": revision}
    if [x["fecha"] for x in api("evolucion", ctx)["cortes"]] != [x[0] for x in cortes]:
        raise ValueError("Serie incompleta.")
    vistas = {}
    for partida, corte, archivo in actas:
        if partida not in vistas:
            vistas[partida] = api("agentes", dict(ctx, partida=partida, accion="ver"))
        datos = dict(
            ctx,
            partida=partida,
            accion="acta",
            cursor=vistas[partida]["cursor"],
            archivo=archivo,
            corte=corte,
        )
        vistas[partida] = api("agentes", datos)
    for partida, total in Counter(x[0] for x in actas).items():
        v = vistas[partida]
        if v["partida"] != partida or sum(r["tipo"] == "acta" for r in v["registros"]) != total:
            raise ValueError(f"Faltan actas de {partida}.")
    return ctx
