"""Recuperación local sobre observaciones verificadas. No invoca proveedores."""
from collections import Counter
from functools import lru_cache
import json
from math import log, sqrt
import re
import unicodedata

import fragmentos_grail as fragmentos

EXTRACTOR = "contexto-obra-es-2"
EMBEDDING = "tfidf-conceptos-1"
MODOS = ("local", "document", "cascade", "global")
# Vocabulario del índice. Las equivalencias nunca eligen herramientas ni redactan respuestas.
GRUPOS = (
    "dotacion personal personas trabajadores cuadrilla cuadrillas operarios plantilla mano_de_obra",
    "abastecimiento suministro suministros insumos materiales material aprovisionamiento",
    "orden ordenes pedido pedidos compra compras",
    "entrega entregas recepcion despacho despachos llegada",
    "acta actas minuta minutas", "decision decisiones acuerdo acuerdos resolucion resoluciones",
    "promesa promesas compromiso compromisos", "criticas critica critico criticos sin_holgura",
    "atraso atrasos retraso retrasos demora demoras", "utilidad ganancias ganancia beneficio",
    "contrastes discrepancia discrepancias diferencias contradicciones contradiccion",
    "documento documentos documento_archivado informe informes",
)
ALIAS = {termino: grupo.split()[0] for grupo in GRUPOS for termino in grupo.split()}
VACIAS = set("los las con por para que como cuando donde quien hay del una unos unas sobre fue esta estan cual cuales son tengo obra".split())
CODIGO = re.compile(r"\b(p|oc|ot|h|mat)\s*[-_]?\s*(\d+)\b")


def validar(consulta, modo):
    if modo not in MODOS or (consulta is not None and (
            not isinstance(consulta, str) or not consulta.strip() or len(consulta) > 400
            or not consulta.isprintable())):
        raise ValueError("Revisa la consulta y el modo de GRAIL.")


def conceptos(texto):
    texto = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1],16)), texto)
    t = unicodedata.normalize("NFKD", texto.casefold()).encode("ascii","ignore").decode()
    t = CODIGO.sub(lambda m: m[1] + (m[2].zfill(3) if m[1] == "p" else m[2]), t)
    t = t.replace("mano de obra","mano_de_obra").replace("sin holgura","sin_holgura")
    return Counter(ALIAS.get(x, x) for x in re.findall(r"[a-z][a-z0-9_]+", t)
                   if x not in VACIAS and len(x) > 2)


@lru_cache(maxsize=1024)
def _extraer(proyecto, observacion, contenido, tipo, extractor, embedding, resumen, partida):
    # Clave inmutable por proyecto, revisión del contenido y familia de modelos.
    unidades = list(fragmentos.dividir({"contenido": contenido}, json.loads(resumen)))
    vectores = []
    for ruta, contexto, frag, inicio in unidades:
        if inicio is None:
            # Cada atributo aparece una vez. Duplicar el corte, estado o
            # partida en el contexto distorsiona los pesos de frecuencia.
            fila = dict(contexto, **json.loads(frag))
            if partida:
                fila.setdefault("partida", partida)
            frag = json.dumps(fila, ensure_ascii=False)
        vectores.append(conceptos(" ".join([tipo, ruta, frag])))
    return unidades, vectores


def reconstruir():
    _extraer.cache_clear()


def _coseno(a, b, pesos):
    def norm(v):
        return sqrt(sum((n*pesos[k])**2 for k,n in v.items()))
    return sum(a[k]*b[k]*pesos[k]**2 for k in a.keys() & b.keys()) / (norm(a)*norm(b) or 1)


def recuperar(proyecto, documentos, consulta, modo, limite):
    """Cada documento proviene del cruce GRAIL/SQLite de un solo proyecto."""
    q = conceptos(consulta)
    frecuencias = Counter()
    vectores = []
    bloques = []
    sustituidos = {}
    for e, datos, entidades, evento in documentos:
        unidades, vectores_fila = _extraer(proyecto, e["observacion"], e["contenido"], e["tipo"],
                                           EXTRACTOR, EMBEDDING, json.dumps(datos), e.get("partida") or "")
        bloques.append((unidades, vectores_fila))
        vector = Counter(k for fila in vectores_fila for k in fila)
        vectores.append(vector)
        frecuencias.update(vector.keys())
        if e["tipo"] == "acta" and datos.get("sustituye"):
            sustituidos[datos["sustituye"]] = e["fuente"]
    pesos = {k: 1 + log((1+len(documentos))/(1+frecuencias[k])) for k in frecuencias.keys() | q.keys()}
    puntajes = []
    elegidos = []
    codigos = {k for k in q if CODIGO.fullmatch(k)}
    for n, (unidades, filas) in enumerate(bloques):
        # Una coincidencia con P040 en una fila no autoriza a devolver la
        # cantidad de otra partida del mismo documento.
        filtro = documentos[n][0].get("_partida")
        opciones = [(_coseno(q, fila, pesos), -j) for j,fila in enumerate(filas)
                    if (not codigos or codigos.intersection(fila))
                    and (not filtro or unidades[j][1].get("partida", filtro)==filtro)]
        puntaje, negativo = max(opciones, default=(0,1))
        puntajes.append(puntaje)
        elegidos.append(-negativo)
    # Los identificadores explícitos restringen los resultados aun cuando coincidan otros términos.
    candidatos = []
    for i,(e, datos, entidades, evento) in enumerate(documentos):
        if not e.get("_elegible", True) or elegidos[i] < 0:
            continue
        if modo == "document" and e["tipo"] != "acta" and "documento" not in datos:
            continue
        if evento in sustituidos or (codigos and not codigos.intersection(vectores[i])):
            continue
        candidatos.append(i)
    directos = [i for i in candidatos if puntajes[i] > 0]
    grupos = Counter(g for i in directos for g in documentos[i][2])
    if modo in ("cascade","global"):
        for i in candidatos:
            comunes = grupos.keys() & documentos[i][2]
            if comunes and (modo == "global" or not puntajes[i]):
                puntajes[i] += 0.1 * max(grupos[k] for k in comunes) / len(directos)
    estados = {}
    for ev, dato, _, oid in documentos:
        if ev["tipo"] in ("solicitud", "resolucion") and "clave" in dato:
            estados.setdefault(dato["clave"], (dato["estado"], ev["fuente"]))
    orden = sorted((i for i in candidatos if puntajes[i] > 0), key=puntajes.__getitem__, reverse=True)
    evidencias = []
    presupuesto = 21000
    for i in orden[:limite]:
        e, datos, entidades, evento = documentos[i]
        unidades, filas = bloques[i]
        j = elegidos[i]
        item = fragmentos.presentar(e, unidades, j)
        diferencias = datos.get("diferencias", []) + datos.get("documento",{}).get("contrastes",[])
        previos = {x["anterior"] for x in diferencias if x["anterior"] not in sustituidos}
        item.update(coincidencias=sorted(filas[j].keys() & q.keys())[:15],
                    contraste_con=sorted(previos)[:12], entidades=sorted(entidades)[:12])
        if e["tipo"] == "acta" and diferencias:
            item["conciliacion"] = [
                dict(anterior=x["anterior"], estado=estado, fuente=fuente)
                for j,x in enumerate(diferencias) if x["anterior"] not in sustituidos
                for estado,fuente in [estados.get(f"{evento}-{j}", ("pendiente", e["fuente"]))]
            ][:12]
        item.pop("_partida", None)
        if modo == "global":
            item["comunidades"] = sorted(entidades & grupos.keys())[:8]
        presupuesto -= len(json.dumps(item,ensure_ascii=False))
        if presupuesto < 0:
            break
        evidencias.append(item)
    return dict(estado="verificada" if evidencias else "sin_resultados", evidencias=evidencias,
                modo=modo, extractor=EXTRACTOR, embedding=EMBEDDING, examinados=len(documentos),
                sustituidos=len(sustituidos), fragmentos=len(evidencias), parcial=len(orden)>len(evidencias))
