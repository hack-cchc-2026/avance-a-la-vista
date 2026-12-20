"""Cambios de alcance. Proyección documentada en CLP, sin modificar la ficha."""

import re

from archivo import normalizar
from lectura_acta import ENTERO, situacion

INDICADORES = {
    "contrato_original_clp": "contrato original",
    "costo_inicial_clp": "costo inicial",
    "utilidad_inicial_clp": "utilidad inicial",
    "adicionales_clp": "costo de los cambios",
    "reconocido_clp": "ingreso adicional reconocido",
    "descubierto_clp": "sin cobertura",
    "ingreso_total_clp": "ingreso total",
    "costo_total_clp": "costo total",
    "utilidad_proyectada_clp": "utilidad proyectada",
}
DESCRIPCION = (
    "Concilia cambios contractuales de una partida desde actas vigentes. Incluye todas las obras "
    "adicionales proyectadas, revisiones, minutas y órdenes reconocidas. Para formalizar trabajos "
    "ya ejecutados devuelve ejecutado_sin_cobertura_clp por cambio y su fuente de Terreno. No acredita cobros. "
    "sin_orden_firmada identifica bitácoras que documentan falta de formalización sin fijar fecha de pago. "
    "Incluye vínculos expresos entre órdenes (adicional_a) y revisiones de planos (sustituye). "
    "Indicadores: regularizar_clp (lista completa de saldos por cambio), " + ", ".join(INDICADORES)
)
MONTO = re.compile(rf"(?<![\w.,−-])({ENTERO}) clp\b")
CAMBIO = re.compile(r"\bcc-[a-z0-9]+(?:-[a-z0-9]+)*\b")
ORDEN = re.compile(r"\boc-[a-z0-9]+(?:-[a-z0-9]+)*\b")
_INCLUSION = re.compile(
    r"\b(?:con|considerando|incluyendo|incluida|incorporando|al (?:considerar|incluir|incorporar)|tras)"
    r"(?: el (?:alcance|efecto)(?: vigente)? de)?"
    rf"(?: la)?(?: orden(?: de cambio)?)? ({ORDEN.pattern})")
REVISION = re.compile(r"\br[0-9]+\b")
CONTEO = re.compile(r"ejecutar (?:los )?(\d+|dos|tres|cuatro|cinco|seis) cambios completos")
NUMEROS = dict(dos=2, tres=3, cuatro=4, cinco=5, seis=6)
EJECUTADO = "ejecutado_sin_cobertura_clp"


def _medido(asunto, texto):
    """Exigir constancia afirmativa de ejecución y medición en la misma bitácora."""
    cambios = CAMBIO.findall(asunto)
    if len(cambios) != 1 or set(CAMBIO.findall(texto)) - set(cambios):
        return False
    if (not re.match(r"se (?:ejecuto|ejecutaron) ", texto)
            or re.search(r"\b(?:no se ejecuto|no se ejecutaron|si|habria|posible|supuesto|estimad[oa])\b|[?¿]", texto)):
        return False
    partes = re.split(r"[.;]\s+", texto)
    return (len(partes) >= 2 and situacion(asunto, partes[0])["estado"] == "constatado"
            and re.fullmatch(rf"costo medido de {ENTERO} clp\.?", partes[1]) is not None)


def _datos(f):
    """El mandante reconoce ingresos. Cotizaciones y minutas no los acreditan."""
    asunto, t = normalizar(f["asunto"] or ""), normalizar(f["texto"])
    estado = situacion(asunto, t)
    if (not f["folio"] or f["restringida"] or estado["estado"] == "historico"
            or f.get("truncado") or f.get("vigencia") in ("historica", "sustituida", "anulada")):
        return
    rol = re.split(r"\s*[·:]\s*", asunto)[0]
    montos = [int(x.replace(".", "")) for x in MONTO.findall(t)]
    if (
        rol == "contrato"
        and estado["estado"] == "constatado"
        and len(montos) == 2
        and re.search(r"contrato original.*?" + ENTERO + r" clp.*?costo inicial.*?" + ENTERO + r" clp", t)
    ):
        yield "base", tuple(montos)
    elif rol == "administracion" and "orden firmada" in t and (m := CONTEO.search(t)):
        yield "politica", NUMEROS[m[1]] if m[1] in NUMEROS else int(m[1])
        if re.search(r"\bsolo una orden firmada por el mandante reconoce ingreso adicional\b", t):
            yield "requisito_ingreso", "orden_firmada_mandante"
    elif rol == "control" and "gastos generales originales se mantienen sin incremento" in t:
        yield "gastos", True
    elif len(montos) == 1:
        monto = montos[0]
        if rol == "mandante" and len(ORDEN.findall(asunto)) == 1 and (oc := ORDEN.search(asunto)):
            if (
                estado["firma"] == "sin_firma"
                or estado["estado"] == "propuesta"
                or "minuta" in asunto
                or re.search(r"\bno se reconoce", t)
            ):
                return
            if (
                re.search(r"\bse reconoce formalmente un mayor precio de ", t)
                and "costo adicional del mismo monto" in t
            ):
                yield "costo:" + oc[0], monto
                yield "orden:" + oc[0], (oc[0], monto)
            elif (
                re.match(r"orden firmada por (?:representante habilitado|el mandante)\.", t)
                and re.search(r"\bse reconocen? (?:[\d.]+) clp", t)
                and len(CAMBIO.findall(t)) == 1
            ):
                yield "orden:" + oc[0], (CAMBIO.search(t)[0], monto)
                anteriores = re.findall(rf"\badicional(?:es)? a ({ORDEN.pattern})", t)
                if (len(anteriores) == 1 and anteriores[0] != oc[0]
                        and not re.search(r"\b(?:no|anula\w*|reemplaza\w*|sustitu\w*)\b", t)):
                    yield "adicional_a:" + oc[0], anteriores[0]
        elif rol in ("mandante", "terreno", "ingenieria") and (cc := CAMBIO.search(asunto)):
            if re.search(r"(?:cotizacion de costo por|costo medido de|se estima en) [\d.]+ clp", t):
                yield "costo:" + cc[0], monto
                if rol == "terreno" and estado["estado"] != "propuesta" and _medido(asunto, t):
                    yield "ejecucion:" + cc[0], monto
                    if (re.search(r"(?:^|\. )no consta (?:una )?orden (?:de cambio )?firmada\.?$", t)
                            and not re.search(r"\b(?:pag\w*|cobr\w*|vencimiento|abono|transferencia)\b", t)):
                        yield "sin_orden_firmada:" + cc[0], True
        elif rol == "planos" and (cc := CAMBIO.search(t)) and "en sustitucion de" in t:
            # La revisión valida la cotización existente. Nunca es un adicional más.
            yield "revision:" + cc[0], monto
            actual = REVISION.findall(asunto)
            previa = re.findall(r"\ben sustitucion de (r\d+)\b", t)
            if (len(actual) == len(previa) == len(CAMBIO.findall(t)) == 1 and actual != previa
                    and estado["estado"] == "constatado" and not re.search(r"\bno\b", t)):
                yield "sustituye:" + cc[0], (actual[0], previa[0])
        elif rol == "coordinacion" and (cc := CAMBIO.search(t)):
            if (len(CAMBIO.findall(t)) == 1 and len(ORDEN.findall(t)) == 1 and
                    re.match(rf"se ratifica el costo total de {CAMBIO.pattern} en {ENTERO} clp\. "
                             rf"no hay ampliacion de {ORDEN.pattern}\.", t)):
                yield "ratificacion:" + cc[0], (monto, ORDEN.search(t)[0])
        elif rol == "mandante" and "minuta" in asunto and "falta firma" in t:
            yield "minuta", False


def _hechos_documentales(fila):
    """Usar el mismo cotejo del encabezado y el párrafo en búsqueda y conciliación."""
    u = fila.get("ubicacion") or {}
    if (fila.get("vigencia") != "revision_actual" or fila.get("estado") != "vigente"
            or not fila.get("folio") or u.get("folio") != fila["folio"] or not fila.get("fragmento")
            or u.get("ref") != fila["fragmento"] or not fila.get("fecha_hecho") or u.get("corte") != fila["fecha_hecho"]
            or fila.get("truncado") or u.get("restringida") or not fila.get("contenido") or not u.get("asunto")):
        return
    fuente = dict(folio=fila["folio"], asunto=u["asunto"], texto=fila["contenido"], restringida=False)
    yield from _datos(fuente)


def orden_documental(fila):
    """Identificar solo la orden del encabezado que acredita el importe del párrafo."""
    for clave, valor in _hechos_documentales(fila):
        if clave.startswith("orden:"):
            return clave[6:].upper(), valor[1]


def bitacora_sin_orden(fila):
    for clave, _ in _hechos_documentales(fila):
        if clave.startswith("sin_orden_firmada:"):
            return clave.split(":")[1].upper()


def separar_codigos(frase, fila, codigo):
    """Distinguir el cambio y la orden anterior del importe de la orden del encabezado."""
    contenido = normalizar(fila["contenido"])
    cambios = set(CAMBIO.findall(frase))
    if cambios:
        if len(cambios) != 1 or cambios != set(CAMBIO.findall(contenido)):
            raise ValueError("El cambio citado no corresponde a la orden.")
        frase = CAMBIO.sub(" ", frase)
    if re.search(r"\b(?:cobrad[oa]s?|pagad[oa]s?|se cobro|se pago|transferid[oa]s?)\b", frase):
        raise ValueError("La orden acredita reconocimiento y no demuestra pago.")
    # Solo el párrafo firmado puede acreditar que la segunda orden se suma
    # a la anterior. El código de la anterior nunca es el titular del importe.
    anteriores = re.findall(r"\badicional(?:es)? a (oc-[0-9]+)\b", contenido)
    if len(anteriores) == 1 and codigo.lower() != anteriores[0]:
        anterior = re.escape(anteriores[0])
        frase = re.sub(rf"\b(?:adicional(?:es)? a|no anula) {anterior}\b", " ", frase)
    return frase


def conciliar(partida, grail):
    r = dict(tipo="cambios_contrato", partida=partida["codigo"], estado=grail["estado"])
    if grail["estado"] not in ("verificada", "sin_resultados"):
        return r
    if grail.get("parcial") or grail.get("filtrado"):
        return dict(r, estado="incompleto")
    datos, fuentes = {}, {}
    for f in grail["evidencias"]:
        for clave, valor in _datos(f):
            if clave in datos and datos[clave] != valor:
                return dict(r, estado="contradiccion", conflicto=clave)
            datos[clave] = valor
            fuentes[clave] = {k: f[k] for k in ("folio", "evento", "ref", "corte")}
    faltan = [k for k in ("base", "politica", "gastos") if k not in datos]
    costos = {k[6:]: v for k, v in datos.items() if k.startswith("costo:")}
    if len(costos) != datos.get("politica", 0) or not costos:
        faltan.append("costos de todos los cambios declarados")
    if faltan:
        return dict(r, estado="incompleto", faltantes=faltan)
    reconocidos = dict.fromkeys(costos, 0)
    for clave, valor in datos.items():
        if clave.startswith("revision:") and costos.get(clave[9:]) != valor:
            return dict(r, estado="contradiccion", conflicto=clave)
        if clave.startswith("ratificacion:"):
            cambio = clave.split(":")[1]
            monto, oc = valor
            orden = datos.get("orden:" + oc)
            if not orden:
                # La mención de una orden no suple una firma ausente.
                fuentes.pop(clave)
                continue
            if costos.get(cambio) != monto or orden[0] != cambio:
                return dict(r, estado="contradiccion", conflicto=clave)
        if clave.startswith("orden:"):
            cambio, precio = valor
            if cambio not in costos:
                return dict(r, estado="incompleto", faltantes=[cambio])
            reconocidos[cambio] += precio
    contrato, inicial = datos["base"]
    costo, ingreso = sum(costos.values()), sum(reconocidos.values())
    saldos = {k: max(0, v - reconocidos[k]) for k, v in costos.items()}
    pendientes = sorted((k for k in saldos if saldos[k]), key=lambda k: (-saldos[k], k))
    formalizados = {v[0] for k, v in datos.items() if k.startswith("orden:")}
    return dict(
        r,
        estado="conciliado",
        fuentes=fuentes,
        corte=max(x["corte"] for x in fuentes.values()),
        contrato_original_clp=contrato,
        costo_inicial_clp=inicial,
        utilidad_inicial_clp=contrato - inicial,
        adicionales_clp=costo,
        reconocido_clp=ingreso,
        descubierto_clp=sum(saldos.values()),
        ingreso_total_clp=contrato + ingreso,
        costo_total_clp=inicial + costo,
        utilidad_proyectada_clp=contrato + ingreso - inicial - costo,
        cobrado_clp=None,
        cobro="No acreditado por una orden de cambio",
        minuta_sin_firma="minuta" in datos,
        costos_clp=costos,
        reconocidos_clp=reconocidos,
        ordenes={
            k[6:]: dict(cambio=v[0], ingreso_clp=v[1]) for k, v in datos.items() if k.startswith("orden:")
        },
        adicional_a={k.split(":")[1]: v for k, v in datos.items()
                     if k.startswith("adicional_a:") and "orden:" + v in datos},
        sustituye={k.split(":")[1]: v for k, v in datos.items() if k.startswith("sustituye:")},
        requisito_ingreso=datos.get("requisito_ingreso"),
        regularizar_clp={k: saldos[k] for k in pendientes},
        ejecutado_sin_cobertura_clp={k: saldos[k] for k in pendientes if "ejecucion:" + k in datos},
        sin_orden_firmada={k: fuentes["sin_orden_firmada:" + k]["folio"] for k in pendientes
                           if "sin_orden_firmada:" + k in datos and k not in formalizados
                           and fuentes["sin_orden_firmada:" + k] == fuentes.get("ejecucion:" + k)},
        recomendacion=dict(accion="Revisar cobertura por monto pendiente", cambios=pendientes),
        operaciones=[
            "descubierto_clp = suma de máximos entre cero y costo menos reconocimiento de cada cambio",
            "utilidad_proyectada_clp = contrato_original_clp + reconocido_clp − costo_inicial_clp − adicionales_clp",
        ],
    )


def corte(datos, campo):
    if campo == "utilidad_inicial_clp":
        return datos["fuentes"]["base"]["corte"]
    return datos["corte"]


_COSTOS = ("costo:", "revision:", "ratificacion:")
_COMPONENTES = {
    "contrato_original_clp": ("base",),
    "costo_inicial_clp": ("base",),
    "utilidad_inicial_clp": ("base",),
    "adicionales_clp": _COSTOS,
    "reconocido_clp": ("orden:",),
    "descubierto_clp": (*_COSTOS, "orden:"),
    "ingreso_total_clp": ("base", "orden:"),
    "costo_total_clp": ("base", "gastos", *_COSTOS),
    "utilidad_proyectada_clp": ("base", "gastos", "orden:", *_COSTOS),
}


def fuentes_citadas(datos, hechos):
    """Limitar el enlace a los operandos del resultado o a la relación citada."""
    fuentes = datos.get("fuentes", {})
    if not hechos:
        return ()
    claves = set()
    for h in hechos:
        campo = h["indicador"]
        if campo == "requisito_ingreso":
            claves.add(campo)
            continue
        if not h.get("orden"):
            claves.update(k for k in fuentes if k.startswith(_COMPONENTES.get(campo, ())))
            continue
        cambio = h["orden"].lower()
        if campo == "adicional_a":
            claves.update(("adicional_a:" + cambio, "orden:" + datos["adicional_a"][cambio]))
            continue
        if campo in ("sustituye", "sin_orden_firmada"):
            claves.add(campo + ":" + cambio)
            continue
        if campo == "ingreso_orden_clp":
            claves.add("orden:" + cambio)
            continue
        if campo == EJECUTADO:
            claves.add("ejecucion:" + cambio)
        elif campo == "descubierto_clp":
            claves.update(prefijo + cambio for prefijo in _COSTOS)
        else:
            continue
        claves.update("orden:" + oc for oc, orden in datos["ordenes"].items() if orden["cambio"] == cambio)
    return [f for clave, f in fuentes.items() if clave in claves]


_PLAZO_PAGO = re.compile(r"\b(?:fecha|plazo|vencimiento)(?: (?:ni|o) (?:fecha|plazo))? de (?:pago|cobro)\b")
_FALTA_FIRMA = re.compile(
    r"\b(?:no consta|no hay|no tiene|no cuenta con|sin|falta) (?:una |la )?orden (?:de cambio )?firmada\b")
_SIN_FECHA = re.compile(
    r"\b(?:sin|no (?:hay|tiene|consta|fija|establece|acredita|documenta|indica|incluye|"
    r"(?:se puede|puedo|permite) (?:confirmar|acreditar|determinar|fijar|establecer))) (?:una? |la |el )?"
    + _PLAZO_PAGO.pattern)


def limite_pago(texto, numero, fecha):
    """El número del cambio y la fecha del corte no son un abono ni un vencimiento."""
    cambios = set(CAMBIO.findall(texto))
    if not cambios or not _PLAZO_PAGO.search(texto):
        return
    resto = _SIN_FECHA.sub(" ", _FALTA_FIRMA.sub(" ", texto))
    resto = re.sub(r"\bno (?:es posible|se puede) confirmar cuando pagaran\b", " ", resto)
    # El encabezado puede fechar la partida o el corte, nunca el pago.
    resto = re.sub(r"\b(?:corte(?: al| del)?|partida [\w-]+ al)\s*:?\s*" + fecha.pattern, " ", resto)
    if (len(cambios) != 1 or not _SIN_FECHA.search(texto) or not _FALTA_FIRMA.search(texto)
            or ORDEN.search(texto) or REVISION.search(texto)
            or numero.search(CAMBIO.sub("", resto))
            or re.search(r"\b(?:pag\w*|cobr\w*|firm\w*|aprob\w*|autoriz\w*|abono|transferencia|"
                         r"vencimiento|importe|clp|no es cierto|es falso|no (?:se )?ejecut\w*)\b", resto)):
        raise ValueError("Cita un solo cambio, la falta de orden firmada y el límite de la bitácora "
                         "para acreditar una fecha de pago. Separa el corte y los importes.")
    return next(iter(cambios))


def orden_incluida(texto):
    """Una orden incorporada al cierre es contexto del saldo global, nunca un cambio individual."""
    if CAMBIO.search(texto) or re.search(
            r"\b(?:solo|solamente|unicamente|exclusivamente|no|exclu\w*|sin (?:la )?oc-|antes de|"
            r"reconoc\w*|anulad\w*|rechazad\w*)\b", texto):
        return None
    m = _INCLUSION.search(texto)
    return m[1] if m else None


def orden_vigente(datos, codigo):
    return codigo in datos.get("ordenes", {}) and bool(datos.get("fuentes", {}).get("orden:" + codigo))


def ruta_citada(texto, datos, numero, fecha):
    """Solo admitir una cifra por cita, con su concepto y su moneda."""
    if datos.get("estado") != "conciliado":
        raise ValueError("Sin conciliación vigente.")
    if cambio := limite_pago(texto, numero, fecha):
        if cambio not in datos.get("sin_orden_firmada", {}) or set(fecha.findall(texto)) - {datos["corte"]}:
            raise ValueError("La bitácora del cambio no respalda esa conclusión al corte.")
        return "/sin_orden_firmada/" + cambio
    # La cautela sobre el alcance de una orden no niega el requisito de firma.
    texto = re.sub(r"\bno (?:acredita|demuestra|prueba|implica) (?:el |un )?(?:cobro|pago)(?: efectivo)?\b",
                   "", texto)
    if re.search(r"\b(cobrad[oa]s?|pagad[oa]s?|cobro|pago|recaudad[oa]|pagara[n]?|cobrara[n]?)\b", texto):
        raise ValueError("Una orden no acredita cobro efectivo.")
    ordenes = set(ORDEN.findall(texto))
    for orden in ordenes:
        if orden not in datos["ordenes"]:
            raise ValueError("Orden ajena a la conciliación.")
    fechas = set(fecha.findall(texto))
    cambios = set(CAMBIO.findall(texto))
    revisiones = set(REVISION.findall(texto))
    if len(ordenes) > 1 or revisiones or (ordenes and re.search(r"\b(?:anula\w*|sustitu\w*|reemplaz\w*)\b", texto)):
        if (fechas - {datos["corte"]} or cambios or (ordenes and revisiones)
                or numero.search(ORDEN.sub("", fecha.sub("", texto)))):
            raise ValueError("Cita la relación documental separada de los importes y saldos.")
        if ordenes:
            for nueva, previa in datos.get("adicional_a", {}).items():
                if ordenes == {nueva, previa} and relacion_adicional(texto, nueva, previa):
                    return "/adicional_a/" + nueva
            raise ValueError("Consulta adicional_a. Si existe el vínculo, indica únicamente que la primera "
                             "orden se suma a la segunda, con los dos códigos y sin otras frases.")
        for clave, (actual, anterior) in datos.get("sustituye", {}).items():
            resto, n = re.subn(rf"\b{actual} (?:sustituye|reemplaza) (?:a )?{anterior}\b", " ", texto)
            resto = re.sub(r"\bno se (?:acumulan|suman)\b", "", resto)
            if (revisiones == {actual, anterior} and n == 1
                    and not re.search(r"\b(?:sustitu\w*|reemplaz\w*|se acumulan|se suman|es falso)\b", resto)):
                return "/sustituye/" + clave
        raise ValueError("Cita qué revisión sustituye a cuál según el plano vigente.")
    # El saldo con una orden debe pasar por el control del total y conservar
    # todas sus fuentes. El ingreso de la orden tiene una ruta y un valor propios.
    incluida = orden_incluida(texto) if len(ordenes) == 1 and "sin cobertura" in texto else None
    total_con_orden = incluida in ordenes and orden_vigente(datos, incluida)
    texto = ORDEN.sub("", texto)
    ejecutado = re.search(r"\b(?:ejecutad[ao]s?|se ejecuto|se ejecutaron|ejecutado_sin_cobertura_clp)\b", texto)
    if ejecutado:
        if (len(cambios) != 1 or ordenes
                or re.search(r"\b(?:no (?:fue |esta |se ha )?ejecutad[ao]s?|no se ejecuto|no se ejecutaron)\b", texto)):
            raise ValueError("Cita por separado un cambio con ejecución medida en Terreno.")
        cambio = next(iter(cambios))
        fuente = datos["fuentes"].get("ejecucion:" + cambio)
        folios = {f.upper() for f in re.findall(r"\b(?:d\d+|e0\d+)\b", texto)}
        if (not fuente or cambio not in datos.get(EJECUTADO, {}) or folios - {fuente["folio"].upper()}
                or not re.search(r"\b(?:sin cobertura|descubiert[oa]|ejecutado_sin_cobertura_clp)\b", texto)):
            raise ValueError("Comprueba el cambio, el folio de ejecución y el saldo sin cobertura al corte.")
    texto = CAMBIO.sub("", fecha.sub("", texto))
    cifras = numero.findall(texto)
    if not cifras:
        if ejecutado:
            raise ValueError("Cita el saldo ejecutado sin cobertura del cambio en CLP.")
        if (datos.get("requisito_ingreso") and not (ordenes or cambios) and "orden" in texto and "ingreso" in texto
                and re.search(r"\bfirmada por (?:el )?mandante\b", texto)
                and re.search(r"\b(?:solo|exige|requiere|necesita|necesaria)\b", texto)
                and not re.search(r"\b(?:no|sin|basta|borrador|minuta|correo)\b", texto)
                and not fechas - {datos["corte"]}):
            return "/requisito_ingreso"
        return None
    if ordenes and not total_con_orden:
        oc = next(iter(ordenes))
        orden = datos["ordenes"][oc]
        if (cambios - {orden["cambio"]} or fechas - {datos["corte"]}
                or not re.search(r"\b(?:reconoce|reconocid[oa]|reconocio|reconocimiento)\b", texto)
                or re.search(r"\b(?:no|total|costo|saldo|sin cobertura|utilidad)\b", texto)
                or len(cifras) != 1 or MONTO.findall(texto) != cifras
                or cifras[0].replace(".", "") != str(orden["ingreso_clp"])):
            raise ValueError("Cita el importe reconocido de una sola orden en CLP, separado del total.")
        return "/ordenes/" + oc + "/ingreso_clp"
    campos = [k for k, v in INDICADORES.items() if v in texto or k in texto]
    if "utilidad de origen" in texto:
        campos.append("utilidad_inicial_clp")
    if not campos and ("descubierto" in texto or EJECUTADO in texto
                       or (cambios and re.search(r"\b(?:saldo|regularizar)\b", texto))):
        campos = ["descubierto_clp"]
    if len(campos) != 1 or fechas - {corte(datos, campos[0])}:
        raise ValueError("Identifica un concepto y su fecha de corte.")
    ruta, valor = "/" + campos[0], datos[campos[0]]
    if cambios:
        if len(cambios) != 1 or campos != ["descubierto_clp"]:
            raise ValueError("Separa el saldo del cambio de los totales de la obra.")
        cambio = cambios.pop()
        campo = EJECUTADO if ejecutado else "regularizar_clp"
        ruta = "/" + campo + "/" + cambio
        valor = datos[campo].get(cambio)
    elif "utilidad_inicial_clp" in campos and re.search(r"\b(?:de la partida|de partida)\b", texto):
        raise ValueError("La utilidad inicial corresponde a la obra completa.")
    if (
        len(cifras) != 1
        or not re.search(r"\bclp\b", texto)
        or not re.fullmatch(r"[-−]?\$?" + ENTERO, cifras[0])
        or cifras[0].replace("$", "").replace(".", "").replace("−", "-") != str(valor)
    ):
        raise ValueError("Usa un único concepto de la conciliación y su importe exacto en CLP por cita.")
    return ruta


def relacion_adicional(texto, nueva, previa):
    """Exigir dirección explícita y excluir una sustitución o anulación simultánea."""
    relacion = (rf"\b{re.escape(nueva)} (?:es adicional a |se suma a |complementa (?:a )?"
                rf"|no anula (?:a )?)(?:la )?{re.escape(previa)}\b")
    resto, n = re.subn(relacion, " ", texto)
    resto = re.sub(r"\b(?:no|ni) (?:la )?(?:anula|sustituye|reemplaza)\b", "", resto)
    return n == 1 and not re.search(
        r"\b(?:anula\w*|sustitu\w*|reemplaz\w*|no es|no se suma|es falso|se descarta|en vez de)\b", resto)
