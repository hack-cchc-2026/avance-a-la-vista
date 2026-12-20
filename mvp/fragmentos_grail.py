"""Unidades de evidencia de GRAIL y extractos de actas autorizados para este turno."""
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
        resumen = dict(datos)
        extractos = resumen.pop("_extractos", [])
        if extractos and resumen.get("hechos"):
            # Si se autorizó la línea original, el mismo dato proyectado no compite con su cita.
            referencias = {f["ref"] for f in extractos}
            resumen["hechos"] = [h for h in resumen["hechos"]
                                 if h.get("metodo") != "documental" or h.get("ref") not in referencias]
        if not extractos or resumen.get("hechos"):
            for ruta, contexto, fila in _unidades(resumen):
                bloque = json.dumps(fila, ensure_ascii=False)
                yield ruta, contexto, bloque, None
        for f in extractos:
            contexto = dict(ref=f["ref"], origen=f["origen"], corte=resumen["corte"])
            if f.get("restringida"):
                contexto["restringida"] = True
            if "unidad" in f:
                contexto.update(unidad=f["unidad"], cantidad=f["cantidad"])
            if f["folio"]:
                contexto.update(folio=f["folio"], asunto=f["asunto"])
            yield "/fragmentos/"+f["ref"], contexto, f["texto"], None
    else:
        for inicio, frag in _texto(texto):
            yield f"texto/{inicio}", {}, frag, inicio


def localizador(unidad, i):
    # La posición de un hecho puede cambiar al retirar una discrepancia. Para
    # el original, conservar el identificador estable de documentos.extraer.
    ruta, contexto, _, _ = unidad
    return contexto["ref"] if ruta.startswith("/fragmentos/") else f"b{i}"


def presentar(e, unidades, i, ampliar=False):
    ruta, contexto, frag, inicio = unidades[i]
    posicion = dict(ruta=ruta, **contexto)
    if inicio is not None:
        posicion["inicio"] = inicio
    item = dict(e, contenido=frag[:1800], truncado=len(frag)>1800 or len(unidades)>1,
                ubicacion=posicion, recuperar_con=f"{e['observacion']}#{localizador(unidades[i], i)}")
    if ruta.startswith("/fragmentos/"):
        estado = "historica" if e.get("vigencia") == "historica" else "vigente"
        item.update(folio=contexto.get("folio"), estado=estado, fragmento=contexto["ref"],
                    truncado=len(frag)>1800, total_unidades=len(unidades))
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
            if j != i and ubicacion.startswith("/fragmentos/") == ruta.startswith("/fragmentos/"):
                vecinos.append(dict(ruta=ubicacion, contexto=metadatos, contenido=valor[:1000],
                                     truncado=len(valor)>1000))
        item.update(contenido=frag[:6000], truncado=len(frag)>6000, vecinos=vecinos,
                    total_unidades=len(unidades))
    item.pop("_elegible", None)
    return item
