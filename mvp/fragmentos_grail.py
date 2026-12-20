"""Unidades de evidencia derivadas únicamente de resúmenes verificados de GRAIL."""
import json
import re


def _texto(texto):
    # Compatibilidad con observaciones de texto. Conservar los desplazamientos
    # exactos y preferir un cambio de párrafo, oración o palabra al cortar.
    inicio = 0
    for fin in [m.end() for m in re.finditer(r"\n\s*\n|(?<=[.!?])\s+", texto)] + [len(texto)]:
        while fin - inicio > 1300:
            corte = texto.rfind(" ", inicio + 650, inicio + 1300)
            hasta = corte + 1 if corte >= 0 else inicio + 1300
            yield inicio, texto[inicio:hasta]
            inicio = hasta
        if inicio < fin:
            yield inicio, texto[inicio:fin]
        inicio = fin


def _unidades(datos, ruta="", contexto=None):
    """Una fila, hecho o sección de evento, conservando su contexto más próximo."""
    contexto = dict(contexto or {})
    for k in ("obra", "partida", "tipo", "fecha", "corte", "estado", "ref", "pagina", "fila",
              "condicion", "unidad", "sustituye"):
        if k in datos and isinstance(datos[k], (str, int, float)):
            contexto[k] = datos[k]
    simples = {}
    for k,v in datos.items():
        if isinstance(v, list) and v and all(isinstance(f, dict) for f in v):
            for i,fila in enumerate(v):
                yield from _unidades(fila, f"{ruta}/{k}/{i}", contexto)
        elif isinstance(v, dict) and v:
            yield from _unidades(v, f"{ruta}/{k}", contexto)
        else:
            simples[k] = v
    if simples:
        yield ruta or "/", contexto, simples


def dividir(e, datos):
    # Los resúmenes se serializan juntos con el encabezado de la observación.
    # Nunca se abre la tabla de adjuntos ni se incorpora el historial del chat.
    texto = e["contenido"]
    if datos and "{" in texto:
        for ruta, contexto, fila in _unidades(datos):
            bloque = json.dumps(fila, ensure_ascii=False)
            yield ruta, contexto, bloque, None
    else:
        for inicio, frag in _texto(texto):
            yield f"texto/{inicio}", {}, frag, inicio


def presentar(e, unidades, i, ampliar=False):
    ruta, contexto, frag, inicio = unidades[i]
    posicion = dict(ruta=ruta, **contexto)
    if inicio is not None:
        posicion["inicio"] = inicio
    item = dict(e, contenido=frag[:1800], truncado=len(frag)>1800 or len(unidades)>1,
                ubicacion=posicion, recuperar_con=f"{e['observacion']}#b{i}")
    if contexto.get("partida"):
        item["partida"] = contexto["partida"]
    if inicio is not None:
        item["inicio"] = inicio
    if ampliar:
        # Entregar el bloque de origen alrededor del hecho, sin cruzar la
        # frontera de la observación, con un presupuesto independiente.
        vecinos = []
        for j in range(max(0,i-2), min(len(unidades),i+3)):
            ubicacion, metadatos, valor, _ = unidades[j]
            if j != i:
                vecinos.append(dict(ruta=ubicacion, contexto=metadatos, contenido=valor[:1000],
                                     truncado=len(valor)>1000))
        item.update(contenido=frag[:6000], truncado=len(frag)>6000, vecinos=vecinos,
                    total_unidades=len(unidades))
    item.pop("_elegible", None)
    return item
