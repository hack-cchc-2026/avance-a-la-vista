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
    "adicionales proyectadas, revisiones, minutas y órdenes reconocidas. No acredita cobros. "
    "Indicadores: " + ", ".join(INDICADORES)
)
MONTO = re.compile(rf"(?<![\w.,−-])({ENTERO}) clp\b")
CAMBIO = re.compile(r"\bcc-[a-z0-9]+\b")
ORDEN = re.compile(r"\boc-[a-z0-9]+\b")
CONTEO = re.compile(r"ejecutar (?:los )?(\d+|dos|tres|cuatro|cinco|seis) cambios completos")
NUMEROS = dict(dos=2, tres=3, cuatro=4, cinco=5, seis=6)


def _datos(f):
    """El mandante reconoce ingresos. Cotizaciones y minutas no los acreditan."""
    asunto, t = normalizar(f["asunto"] or ""), normalizar(f["texto"])
    estado = situacion(asunto, t)
    if not f["folio"] or f["restringida"] or estado["estado"] == "historico":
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
    elif rol == "control" and "gastos generales originales se mantienen sin incremento" in t:
        yield "gastos", True
    elif len(montos) == 1:
        monto = montos[0]
        if rol == "mandante" and (oc := ORDEN.search(asunto)):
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
        elif rol in ("mandante", "terreno", "ingenieria") and (cc := CAMBIO.search(asunto)):
            if re.search(r"(?:cotizacion de costo por|costo medido de|se estima en) [\d.]+ clp", t):
                yield "costo:" + cc[0], monto
        elif rol == "planos" and (cc := CAMBIO.search(t)) and "en sustitucion de" in t:
            # La revisión valida la cotización existente. Nunca es un adicional más.
            yield "revision:" + cc[0], monto
        elif rol == "mandante" and "minuta" in asunto and "falta firma" in t:
            yield "minuta", False


def orden_documental(fila):
    """Identificar solo la orden del encabezado que acredita el importe del párrafo."""
    u = fila.get("ubicacion") or {}
    if (fila.get("vigencia") != "revision_actual" or fila.get("estado") != "vigente"
            or not fila.get("folio") or u.get("folio") != fila["folio"] or not fila.get("fragmento")
            or u.get("ref") != fila["fragmento"] or not fila.get("fecha_hecho") or u.get("corte") != fila["fecha_hecho"]
            or fila.get("truncado") or u.get("restringida") or not fila.get("contenido")
            or len(ORDEN.findall(normalizar(u.get("asunto") or ""))) != 1):
        return
    fuente = dict(folio=fila["folio"], asunto=u["asunto"], texto=fila["contenido"], restringida=False)
    for clave, valor in _datos(fuente):
        if clave.startswith("orden:"):
            return clave[6:].upper(), valor[1]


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
        if clave.startswith("orden:"):
            cambio, precio = valor
            if cambio not in costos:
                return dict(r, estado="incompleto", faltantes=[cambio])
            reconocidos[cambio] += precio
    contrato, inicial = datos["base"]
    costo, ingreso = sum(costos.values()), sum(reconocidos.values())
    saldos = {k: max(0, v - reconocidos[k]) for k, v in costos.items()}
    pendientes = sorted((k for k in saldos if saldos[k]), key=lambda k: (-saldos[k], k))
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
        regularizar_clp={k: saldos[k] for k in pendientes},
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


def ruta_citada(texto, datos, numero, fecha):
    """Solo admitir una cifra por cita, con su concepto y su moneda."""
    if datos.get("estado") != "conciliado":
        raise ValueError("Sin conciliación vigente.")
    if re.search(r"\b(cobrad[oa]s?|pagad[oa]s?|se cobro|se pago|recaudad[oa])\b", texto):
        raise ValueError("Una orden no acredita cobro efectivo.")
    for orden in ORDEN.findall(texto):
        if orden not in datos["ordenes"]:
            raise ValueError("Orden ajena a la conciliación.")
    texto = ORDEN.sub("", texto)
    fechas = set(fecha.findall(texto))
    cambios = set(CAMBIO.findall(texto))
    texto = CAMBIO.sub("", fecha.sub("", texto))
    cifras = numero.findall(texto)
    if not cifras:
        return None
    campos = [k for k, v in INDICADORES.items() if v in texto or k in texto]
    if "utilidad de origen" in texto:
        campos.append("utilidad_inicial_clp")
    if not campos and ("descubierto" in texto or (cambios and re.search(r"\b(?:saldo|regularizar)\b", texto))):
        campos = ["descubierto_clp"]
    if len(campos) != 1 or fechas - {corte(datos, campos[0])}:
        raise ValueError("Identifica un concepto y su fecha de corte.")
    ruta, valor = "/" + campos[0], datos[campos[0]]
    if cambios:
        if len(cambios) != 1 or campos != ["descubierto_clp"]:
            raise ValueError("Separa el saldo del cambio de los totales de la obra.")
        cambio = cambios.pop()
        ruta = "/regularizar_clp/" + cambio
        valor = datos["regularizar_clp"].get(cambio)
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
