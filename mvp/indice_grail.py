"""Recuperación local sobre observaciones verificadas. No invoca proveedores."""
from collections import Counter
from functools import lru_cache
import json
from math import log, sqrt
import re
import unicodedata

import fragmentos_grail as fragmentos
import fusion_grail
import semantica_grail
import observabilidad
import paginacion_grail as paginas

EXTRACTOR = "contexto-obra-es-6"
EMBEDDING = "bm25-contexto-e5-1"
MODOS = ("local", "document", "cascade", "global")
# Vocabulario del índice. Las equivalencias nunca eligen herramientas ni redactan respuestas.
GRUPOS = (
    "dotacion personal personas trabajadores cuadrilla cuadrillas operarios plantilla mano_de_obra gente cabros",
    "costo costos gasto gastos gastada gastado",
    "contrato contratos subcontrato subcontratos contrataron contratado contratados",
    "muestra muestras muestreo muestreos muestreado muestreada",
    "abastecimiento suministro suministros insumos materiales material aprovisionamiento",
    "orden ordenes pedido pedidos compra compras",
    "bodega bodegas almacen almacenes", "cubierta cubiertas techo techos",
    "entrega entregas recepcion despacho despachos llegada",
    "acta actas minuta minutas", "decision decisiones acuerdo acuerdos resolucion resoluciones",
    "promesa promesas compromiso compromisos", "criticas critica critico criticos sin_holgura",
    "atraso atrasos retraso retrasos demora demoras", "utilidad ganancias ganancia beneficio",
    "contrastes discrepancia discrepancias diferencias contradicciones contradiccion",
    "documento documentos documento_archivado informe informes",
)
ALIAS = {termino: grupo.split()[0] for grupo in GRUPOS for termino in grupo.split()}
VACIAS = set("los las con por para que como cuando donde quien hay del una unos unas sobre fue esta estan cual cuales son tengo obra".split())
# Los nombres completos requieren un código unido o con separador explícito.
# «entrega 12 toneladas» y «cuadrilla 8 personas» son cantidades.
CODIGO = re.compile(
    r"\b(p|oc|ot|h|mat|nc|sc|w\d+(?=[-_])"
    r"|(?:entrega|cuadrilla|acta|decision|promesa)(?=[-_\d])"
    r"|[de](?=[-_]?\d{2}\b))\s*[-_]?\s*(\d+)\b"
)


def validar(consulta, modo):
    if modo not in MODOS or (consulta is not None and (
            not isinstance(consulta, str) or not consulta.strip() or len(consulta) > 400
            or not consulta.isprintable())):
        raise ValueError("Revisa la consulta y el modo de GRAIL.")


def conceptos(texto):
    texto = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1],16)), texto)
    t = unicodedata.normalize("NFKD", texto.casefold()).encode("ascii","ignore").decode()
    def codigo(m):
        prefijo, digitos = m.groups()
        if prefijo.startswith("w"):
            return prefijo + "_" + digitos
        return prefijo + (digitos.zfill(3) if prefijo == "p" else digitos)
    t = CODIGO.sub(codigo, t)
    t = t.replace("mano de obra","mano_de_obra").replace("sin holgura","sin_holgura")
    return Counter(ALIAS.get(x, x) for x in re.findall(r"[a-z][a-z0-9_]+", t)
                   if x not in VACIAS and (len(x) > 2 or CODIGO.fullmatch(x)))


@lru_cache(maxsize=1024)
def _extraer(proyecto, observacion, contenido, tipo, extractor, embedding, resumen, partida):
    # Clave inmutable por proyecto, revisión del contenido y familia de modelos.
    unidades = list(fragmentos.dividir({"contenido": contenido}, json.loads(resumen)))
    vectores = []
    primer_extracto = True
    for ruta, contexto, frag, inicio in unidades:
        if ruta.startswith("/fragmentos/"):
            # Cada línea conserva el folio para cruzarlo con códigos del texto.
            # El asunto solo apunta al primer párrafo.
            frag += " " + contexto.get("folio", "")
            if primer_extracto:
                frag += " " + contexto.get("asunto", "")
                primer_extracto = False
            frag += " " + partida
        elif inicio is None:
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
    semantica_grail.reconstruir()


def _coseno(a, b, pesos):
    def norm(v):
        return sqrt(sum((n*pesos[k])**2 for k,n in v.items()))
    return sum(a[k]*b[k]*pesos[k]**2 for k in a.keys() & b.keys()) / (norm(a)*norm(b) or 1)


def filtro_codigos(consulta):
    """Intersección por defecto. Solo una comparación admite alternativas."""
    normal = unicodedata.normalize("NFKD", consulta.casefold()).encode("ascii", "ignore").decode()
    partes = re.split(r"\s+(?:vs\.?|versus|frente a|contra|con|y)\s+|,\s*", normal)
    compara = re.search(r"\b(?:compar(?:a\w*|e\w*)|contrast\w*|diferencias?|versus|vs|frente a|contra)\b", normal)
    codigos = {x for x in conceptos(consulta) if CODIGO.fullmatch(x)}
    if not compara or len(codigos) < 2:
        return lambda fila: codigos <= fila.keys()
    grupos = [{x for x in conceptos(p) if CODIGO.fullmatch(x)} for p in partes]
    grupos = [g for g in grupos if g]
    # En «compara OC-1 y OC-2 para P165» la partida restringe ambas alternativas.
    familias = Counter(CODIGO.fullmatch(c)[1] for c in codigos)
    comunes = {c for c in codigos if familias[CODIGO.fullmatch(c)[1]] == 1}
    alternativas = [g | comunes for g in grupos if g - comunes] or [codigos]
    return lambda fila: any(g <= fila.keys() for g in alternativas)


def _bm25(q, fila, frecuencias, cantidad, promedio):
    ajuste = 1.2 * (0.25 + 0.75 * sum(fila.values()) / (promedio or 1))
    return sum(log(1 + (cantidad - frecuencias[k] + 0.5) / (frecuencias[k] + 0.5))
               * fila[k] * 2.2 / (fila[k] + ajuste) for k in q.keys() & fila.keys())


def recuperar(proyecto, documentos, consulta, modo, limite, *, preseleccion=False):
    """Cada documento proviene del cruce GRAIL/SQLite de un solo proyecto."""
    q = conceptos(consulta)
    cumple = filtro_codigos(consulta)
    frecuencias = Counter()
    bloques = []
    sustituidos = {d["sustituye"]: e["fuente"] for e,d,_,_ in documentos
                   if e["tipo"] == "acta" and d.get("sustituye")}
    candidatos = []
    longitud = 0
    for i, (e, datos, entidades, evento) in enumerate(documentos):
        unidades, filas = _extraer(proyecto, e["observacion"], e["contenido"], e["tipo"],
                                   EXTRACTOR, EMBEDDING, json.dumps(datos), e.get("partida") or "")
        bloques.append((unidades, filas))
        if not e.get("_elegible", True) or evento in sustituidos:
            continue
        if modo == "document" and e["tipo"] != "acta" and "documento" not in datos:
            continue
        filtro = e.get("_partida")
        for j, fila in enumerate(filas):
            ruta, contexto, frag, _ = unidades[j]
            if not cumple(fila) or (filtro and contexto.get("partida", filtro) != filtro):
                continue
            frecuencias.update(fila.keys())
            longitud += sum(fila.values())
            texto = frag if not contexto else f"{frag} {ruta} {json.dumps(contexto, ensure_ascii=False)}"
            candidatos.append(dict(i=i, j=j, fuente=e["fuente"], fragmento=f"{e['observacion']}#{fragmentos.localizador(unidades[j], j)}",
                                   texto=texto[:1800]))
    cantidad = len(candidatos)
    pesos = {k: 1 + log((1+cantidad)/(1+frecuencias[k])) for k in frecuencias.keys() | q.keys()}
    listas = {k: [] for k in ("bm25", "contextual", "semantica", "grafo")}
    valores, semantica = semantica_grail.similitudes(proyecto, consulta, [x["texto"] for x in candidatos])
    fondo = sum(valores) / len(valores) if valores else 0
    for n, c in enumerate(candidatos):
        fila = bloques[c["i"]][1][c["j"]]
        lex = _bm25(q, fila, frecuencias, cantidad, longitud/cantidad)
        if lex > 0:
            listas["bm25"].append(dict(c, puntaje=lex))
            listas["contextual"].append(dict(c, puntaje=_coseno(q, fila, pesos)))
        # E5 suele dar cosenos altos incluso a temas ajenos. Exigir mayor
        # similitud o separación del fondo si no existe ningún término común.
        if valores and (lex or valores[n] >= 0.85 or (valores[n] >= 0.81 and valores[n] > fondo + 0.035)):
            listas["semantica"].append(dict(c, puntaje=valores[n]))
    directos = {c["i"] for filas in listas.values() for c in filas}
    grupos = Counter(g for i in directos for g in documentos[i][2])
    if modo in ("cascade","global"):
        for c in candidatos:
            i = c["i"]
            comunes = grupos.keys() & documentos[i][2]
            if comunes and (modo == "global" or i not in directos):
                listas["grafo"].append(dict(c, puntaje=max(grupos[k] for k in comunes)/len(directos)))
    for lista in listas.values():
        lista.sort(key=lambda c: -c["puntaje"])
    elegidos = {}
    ordenados = fusion_grail.fusionar(consulta, listas)
    observabilidad.ranking(ordenados, listas)
    for c in ordenados:
        elegidos.setdefault(c["i"], c)
    orden = list(elegidos)
    estados = {}
    for ev, dato, _, oid in documentos:
        if ev["tipo"] in ("solicitud", "resolucion") and "clave" in dato:
            estados.setdefault(dato["clave"], (dato["estado"], ev["fuente"]))
    evidencias = []
    for i in orden[:limite if preseleccion else limite + 1]:
        e, datos, entidades, evento = documentos[i]
        unidades, filas = bloques[i]
        j = elegidos[i]["j"]
        item = fragmentos.presentar(e, unidades, j)
        if "procedencia" in elegidos[i]:
            item["procedencia"] = elegidos[i]["procedencia"]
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
        evidencias.append(item)
    datos = dict(estado="verificada" if evidencias else "sin_resultados", evidencias=evidencias,
                 modo=modo, extractor=EXTRACTOR, embedding=EMBEDDING, semantica=semantica, examinados=len(documentos),
                 sustituidos=len(sustituidos), fragmentos=len(evidencias), parcial=False)
    return datos if preseleccion else paginas.pagina(datos, limite)
