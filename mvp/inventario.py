"""Balance de una partida con documentos vigentes de GRAIL. Las salidas no prueban consumo."""
from collections import defaultdict
import re

from alcance_obra import NC, saldo_previo
from archivo import normalizar
import lectura_acta

GUIA = re.compile(r"(?<![\w-])gd-[a-z0-9]+(?:-[a-z0-9]+)*(?![\w-])", re.I)
ORDEN = re.compile(r"(?<![\w-])oc-[a-z0-9]+(?:-[a-z0-9]+)*(?![\w-])", re.I)
_SALIDA = ("inicio", "recepcion", "patio")
_EXCESO = (*_SALIDA, "cubicacion")
_BASE = (*_EXCESO, "adicional", "segregacion")
_PENDIENTE = (*_BASE, "criterio", "salida", "acuse", "recuento")
# Las operaciones conservan todos los documentos que participan en ellas.
INDICADORES = {
    "saldo_inicial": ("inicio",), "recibido": ("recepcion",), "patio": ("patio", "recuento"),
    "incorporado": ("cubicacion",), "merma_admisible": ("cubicacion",), "previsto": ("cubicacion",),
    "salida_patio": _SALIDA, "exceso_inicial": _EXCESO,
    "adicional": ("adicional",), "segregado": ("segregacion", "recuento"), "reserva": ("reserva",),
    "pendiente_antes_traslados": _BASE, "despachado": ("criterio", "salida"),
    "traslado_conciliado": ("criterio", "salida", "acuse"),
    "pendiente": _PENDIENTE,
    "precio_unitario_clp": ("precio",), "exceso_inicial_clp": (*_EXCESO, "precio"),
    "pendiente_clp": (*_PENDIENTE, "precio"),
}


def origenes(datos, campo):
    roles = INDICADORES.get(campo)
    if campo == "control_baja":
        roles = ("criterio",)
    if campo == "saldo_inicial" and "inicio" not in datos["fuentes"]:
        roles = ("recepcion",)
    return [f for rol, f in datos["fuentes"].items() if not roles or rol.split("_")[0] in roles]


def corresponde(meta, datos):
    if saldo_previo(meta) and any(g["estado"] == "recibida" for g in datos["guias"].values()):
        # La conciliación vigente ya descontó un traslado. No reconstruye un corte anterior.
        return False
    campo = meta.get("indicador")
    folios = {f["folio"].upper() for f in origenes(datos, campo)}
    codigos = set()
    roles = INDICADORES.get(campo)
    if not roles or "salida" in roles:
        codigos.update(datos["guias"])
    if not roles or "segregacion" in roles:
        codigos.add(datos["nc"])
    if "orden" in datos and (not roles or "precio" in roles):
        codigos.add(datos["orden"])
    # La guía puede venir rotulada como folio por el planificador. Mantener el filtro
    # de movimiento, incluso al contrastar un total de varias guías.
    folio = meta.get("folio", "").upper()
    if folio and folio not in folios and not (GUIA.fullmatch(folio) and folio in codigos):
        return False
    pedidos = {x.upper() for patron in (GUIA, NC, ORDEN) for x in patron.findall(meta["objetivo"])}
    identificador = meta.get("identificador", "").upper()
    if campo in ("despachado", "traslado_conciliado"):
        # Una meta sobre una sola guía no puede validarse con el total de varias.
        guias = (pedidos | {identificador, folio}) & datos["guias"].keys()
        if guias and cantidad_guias(datos, campo, guias) != datos[campo]:
            return False
    return pedidos <= codigos and (not identificador or identificador in folios | codigos)


def cantidad_guias(datos, campo, guias):
    return sum(datos["guias"][g]["cantidad"] for g in guias
               if campo == "despachado" or datos["guias"][g]["estado"] == "recibida")


def unidad_patron(unidad):
    u = normalizar(unidad)
    return {"t": r"(?:t|ton|toneladas?)", "kg": r"(?:kg|kilogramos?)", "m": r"(?:m|metros?)",
            "un": r"(?:un|unidades?)"}.get(u, re.escape(u))


def _n(valor):
    return int(valor.replace(".", ""))


def _hechos(f, p):
    """El emisor y la frase completa limitan lo que acredita cada fragmento."""
    asunto = normalizar(f["asunto"] or "")
    t = normalizar(f["texto"]).strip()
    # Un vale ausente en el recuento no cuestiona la firma del conteo físico.
    contexto = t
    if "recuento" in asunto:
        contexto = re.sub(r"\bno se (?:encontro|hallo) (?:otro|ningun) vale firmado\b", "", t)
    if (not f["folio"] or f["restringida"] or f.get("truncado")
            or f.get("vigencia") in ("historica", "sustituida", "anulada")
            or lectura_acta.situacion(asunto, contexto)["estado"] != "constatado"
            or set(re.findall(r"\b\d{4}-\d\d-\d\d\b", t)) - {f["corte"]}):
        return
    emisor = re.split(r"\s*[·:]\s*", asunto, maxsplit=1)[0].strip()
    frases = [s.strip() for s in re.split(r"\.\s+|;", t.rstrip("."))]
    u = unidad_patron(p["unidad"])
    q = rf"({lectura_acta.ENTERO})\s*{u}"
    codigo = re.escape(normalizar(p["codigo"]))

    if emisor == "compras" and (oc := ORDEN.search(asunto)):
        for s in frases:
            if m := re.fullmatch(rf"precio(?: unitario)?(?: neto)?(?: de |: ?| )"
                                 rf"({lectura_acta.ENTERO}) clp(?: por | ?/ ?){u}", s):
                yield "precio", (oc[0].upper(), _n(m[1]))
    elif emisor == "recepcion":
        for s in frases:
            if m := re.fullmatch(rf"(?:las guias(?: de [\w -]+)? suman |(?:total recibido|recepciones acumuladas)"
                                 rf"\s*[:=]\s*){q}(?: de {codigo})?", s):
                yield "recepcion", _n(m[1])
            if m := re.fullmatch(rf"(?:el )?saldo inicial(?: era |\s*[:=]\s*)(?:cero|{q})", s):
                yield "inicio", _n(m[1] or "0")
    elif emisor in ("bodega", "oficina tecnica"):
        for s in frases:
            if re.search(r"\b(?:no|sin|si|nunca|estimado|proyectado)\b", s):
                continue
            valores = {k: v for k, v, _ in lectura_acta.cifras(s, p)}
            if emisor == "bodega" and "patio" in s and "disponible" in valores:
                yield "patio", valores["disponible"]
            if emisor == "oficina tecnica" and "cubicacion" in asunto and "incorporado" in valores:
                yield "cubicacion", (valores["incorporado"], valores["merma_admisible"])
    elif emisor in ("planos", "inspeccion", "ito", "oficina de proyectos"):
        for s in frases:
            if m := re.fullmatch(rf"(?:la )?medicion firmada(?: acredita | confirma |: ?){q} "
                                 r"instalad[ao]s?,? fuera (?:de la cubicacion|del alcance) original", s):
                yield "adicional", _n(m[1])
    elif emisor == "calidad" and (nc := NC.search(asunto)):
        for s in frases:
            if m := re.fullmatch(rf"segregad[ao]s?\s*:?\s*{q}(?: de [\w -]+)?", s):
                for nota in frases:
                    if r := re.fullmatch(rf"no se incluyen en (?:las |los )?{q} del patio ni en la merma", nota):
                        yield "segregacion", (nc[0].upper(), _n(m[1]), _n(r[1]))
    elif emisor == "administracion":
        if any(re.fullmatch(r"solo se concilian (?:los )?movimientos con guia recibida(?: o medicion firmada)?", s)
               for s in frases):
            # Una regla para conciliar guías no basta para afirmar que existe
            # un procedimiento de baja. Conservar el alcance del mismo párrafo.
            yield "criterio", next((s for s in frases if re.fullmatch(
                r"no registrar perdidas antes de revisar (?:los )?movimientos externos y (?:la )?segregacion", s
            )), None)
    elif emisor in ("correo", "logistica"):
        for s in frases:
            if m := re.fullmatch(rf"se (?:pidio|solicito) (?:un camion para )?(?:transferir|trasladar) "
                                 rf"hasta {q}(?: a [\w -]+)?", s):
                yield "reserva", _n(m[1])
    elif emisor == "auditoria" and "recuento" in asunto:
        for s in frases:
            if m := re.fullmatch(rf"patio(?: principal)?\s*:?\s*{q} y jaula ({NC.pattern}) con {q}", s):
                yield "recuento", (_n(m[1]), m[2].upper(), _n(m[3]))
    elif guia := GUIA.search(asunto):
        if set(GUIA.findall(asunto + " " + t)) != {guia[0]}:
            return
        for s in frases:
            if emisor == "transporte":
                if m := re.fullmatch(rf"guia firmada de salida de {q}(?: de [\w -]+)? hacia (?:la )?obra ([\w -]+)", s):
                    yield "salida_" + guia[0].upper(), (_n(m[1]), m[2])
            elif "acuse" in asunto:
                if m := re.fullmatch(rf"se reciben (?:complet[ao]s? )?(?:las |los )?{q} consignad[ao]s? en "
                                     + re.escape(guia[0]), s):
                    yield "acuse_" + guia[0].upper(), (_n(m[1]), emisor.removeprefix("obra "))


def conciliar(partida, grail):
    resultado = dict(tipo="conciliacion_inventario", partida=partida["codigo"], unidad=partida["unidad"],
                     estado=grail["estado"])
    if grail["estado"] not in ("verificada", "sin_resultados"):
        return resultado
    if grail.get("filtrado") or grail.get("parcial"):
        return dict(resultado, estado="incompleto")
    filas = defaultdict(list)
    for f in grail["evidencias"]:
        for rol, valor in _hechos(f, partida):
            fuente = {k: f[k] for k in ("folio", "corte", "ref", "evento")}
            filas[rol].append((valor, fuente))

    datos, fuentes, conflictos, alertas = {}, {}, [], []
    for rol, opciones in filas.items():
        # Un consolidado sustituye al anterior. Una guía identifica siempre una única carga.
        movimiento = rol.startswith(("salida_", "acuse_"))
        if not movimiento:
            fecha = max(f["corte"] for _, f in opciones)
            opciones = [(v, f) for v, f in opciones if f["corte"] == fecha]
        if len({v for v, f in opciones}) > 1:
            conflictos.append(rol)
        elif movimiento and len(opciones) > 1:
            alertas.append("Documento repetido para " + rol.split("_")[1] + ". Se cuenta una sola vez.")
        datos[rol], fuentes[rol] = min(opciones, key=lambda x: (x[1]["corte"], x[1]["evento"]))
    if conflictos:
        return dict(resultado, estado="contradiccion", conflictos=conflictos)
    faltantes = [k for k in (*_BASE, "criterio") if k not in datos]
    if faltantes:
        return dict(resultado, estado="incompleto", faltantes=faltantes)
    base = fuentes["recepcion"]["corte"]
    if any(fuentes[k]["corte"] != base for k in _BASE):
        return dict(resultado, estado="incompleto", faltantes=["balance_al_mismo_corte"])
    if fuentes["inicio"] == fuentes["recepcion"]:
        del fuentes["inicio"]
    for rol in ("reserva", "precio", "criterio"):
        if rol in fuentes and fuentes[rol]["corte"] > base:
            return dict(resultado, estado="incompleto", faltantes=[rol + "_al_corte"])
    nc, segregado, patio_nc = datos["segregacion"]
    patio = datos["patio"]
    if (patio != patio_nc or patio > datos["inicio"] + datos["recepcion"]
            or "recuento" in datos and (fuentes["recuento"]["corte"] < base
                                        or datos["recuento"] != (patio, nc, segregado))):
        return dict(resultado, estado="contradiccion", conflictos=["patio_o_segregacion"])

    guias = {}
    for codigo in sorted({k.split("_")[1] for k in datos if k.startswith(("salida_", "acuse_"))}):
        salida, acuse = "salida_" + codigo, "acuse_" + codigo
        if salida not in datos:
            return dict(resultado, estado="incompleto", faltantes=[salida])
        fecha = fuentes[salida]["corte"]
        if fecha < base or (acuse in datos and (datos[acuse] != datos[salida] or fuentes[acuse]["corte"] < fecha)):
            return dict(resultado, estado="contradiccion", conflictos=[codigo])
        guias[codigo] = dict(cantidad=datos[salida][0], destino=datos[salida][1],
                            estado="recibida" if acuse in datos else "sin_acuse")
        if acuse not in datos:
            alertas.append(codigo + " acredita la salida. Falta el acuse del destino para descontarla.")
    despachado = sum(g["cantidad"] for g in guias.values())
    traslado = sum(g["cantidad"] for g in guias.values() if g["estado"] == "recibida")
    salida = datos["inicio"] + datos["recepcion"] - patio
    incorporado, admisible = datos["cubicacion"]
    previsto = incorporado + admisible
    exceso = salida - previsto
    previo = exceso - datos["adicional"] - segregado
    pendiente = previo - traslado
    operaciones = [
        "salida_patio = saldo_inicial + recibido − patio",
        "previsto = incorporado + merma_admisible",
        "exceso_inicial = salida_patio − previsto",
        "pendiente_antes_traslados = exceso_inicial − adicional − segregado",
        "traslado_conciliado = suma por guía única con salida firmada y acuse del destino",
        "pendiente = pendiente_antes_traslados − traslado_conciliado",
    ]
    if "reserva" in datos:
        resultado["reserva"] = datos["reserva"]
        if not guias:
            alertas.append("La reserva de transporte es un máximo solicitado. No acredita una salida.")
    if datos["criterio"]:
        resultado["control_baja"] = datos["criterio"]
    if pendiente < 0:
        alertas.append("Los destinos documentados exceden la salida del patio. Revisar el balance y sus cortes.")
    elif pendiente:
        alertas.append("Diferencia abierta. Revisar movimientos y comprobantes antes de cerrar la auditoría.")
    if "precio" in datos and datos["precio"][1] > 0:
        orden, precio = datos["precio"]
        resultado.update(orden=orden, moneda="CLP", precio_unitario_clp=precio,
                         exceso_inicial_clp=exceso*precio, pendiente_clp=pendiente*precio)
        operaciones.extend(["exceso_inicial_clp = exceso_inicial × precio_unitario_clp",
                            "pendiente_clp = pendiente × precio_unitario_clp"])
    else:
        alertas.append("Falta el precio unitario documentado para valorizar en CLP.")
    return dict(resultado, estado="conciliado", corte=max(f["corte"] for f in fuentes.values()), nc=nc,
                fuentes=fuentes, guias=guias, operaciones=operaciones, alertas=alertas,
                saldo_inicial=datos["inicio"], recibido=datos["recepcion"], patio=patio,
                incorporado=incorporado, merma_admisible=admisible, previsto=previsto,
                salida_patio=salida, exceso_inicial=exceso, adicional=datos["adicional"], segregado=segregado,
                pendiente_antes_traslados=previo, despachado=despachado, traslado_conciliado=traslado,
                pendiente=pendiente, diferencia_abierta=bool(pendiente), causa_acreditada=False,
                merma_real_medida=False, autoriza_baja=False)
