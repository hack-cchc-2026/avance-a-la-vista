"""Conciliación de un cobro lineal en CLP. Solo hechos explícitos de la partida en GRAIL."""
from collections import defaultdict
import re

from alcance_obra import SC
from archivo import normalizar
import lectura_acta

EP = re.compile(r"(?<![\w-])ep-[a-z0-9]+(?:-[a-z0-9]+)*(?![\w-])", re.I)
ACTA = re.compile(r"\bacta(?: (?:ito|firmada|de recepcion|de la ito)){0,2}\s+"
                  r"(?:(?:n(?:umero|ro\.?|\.?[o°])?|#)\s*)?(\d{1,9})\b")
_CRITERIO = re.compile(
    rf"(?:(?:el )?pago|(?:la )?valorizacion) de {SC.pattern} (?:se calcula|se determina) "
    r"(?:sobre|como) (?:la )?(?:aceptacion|medicion) acumulada firmada por (?:la )?ito,? "
    r"(?:menos|descontando|deduciendo) (?:los )?(?:abonos|pagos) (?:previos|anteriores)")
_SIN_TRANSFERENCIA = re.compile(
    r"no se (?:ha transferido|transfirio|ha abonado|abono) el (?:monto|importe) (?:recien )?respaldado")
_SIN_RECEPCION = re.compile(
    r"(?:falta|esta pendiente|queda pendiente) (?:la )?recepcion (?:formal )?de (?:la )?(?:inspeccion|ito)")
_MANDATO = re.compile(
    r"(?:la )?(?:decision|autorizacion) (?:de|del) (?:desembolso|pago) corresponde a (?:la )?jefatura financiera")
REQUERIDOS = ("contrato", "criterio", "solicitud", "aceptacion_ito_firmada", "abono")
INDICADORES = {
    "contrato_clp": "contrato", "cantidad_contratada": "contrato", "precio_unitario_clp": "contrato",
    "cantidad_aceptada": "aceptacion_ito_firmada", "aceptado_clp": "aceptacion_ito_firmada",
    "pagado_clp": "abono", "cobro_clp": "solicitud", "respaldado_clp": "criterio",
    "expuesto_clp": "criterio", "saldo_clp": "criterio",
}

_ORIGENES = {
    "precio_unitario_clp": ("contrato",),
    "cantidad_aceptada": ("aceptacion_ito_firmada",),
    "aceptado_clp": ("contrato", "aceptacion_ito_firmada"),
    "pagado_clp": ("abono",),
    "saldo_clp": ("contrato", "criterio", "aceptacion_ito_firmada", "abono"),
    "pago_parcial": ("contrato", "aceptacion_ito_firmada", "abono"),
    "sin_transferencia": ("sin_transferencia",),
}


def fuentes_citadas(datos, hechos):
    """Para comparar aceptación y pagos, abrir solo los operandos y el comprobante citado."""
    fuentes = datos.get("fuentes", {})
    campos = {h["indicador"] for h in hechos or ()}
    if not campos or not campos <= _ORIGENES.keys():
        return fuentes.values()
    roles = {rol for campo in campos for rol in _ORIGENES[campo]}
    return [f for rol, f in fuentes.items() if rol in roles]


def corresponde(meta, datos):
    """Un número de acta, un folio y un código de cobro son identificadores distintos."""
    objetivo = normalizar(meta["objetivo"])
    fuentes = datos["fuentes"]
    acta = fuentes["aceptacion_ito_firmada"].get("acta")
    numeros = {int(x) for x in ACTA.findall(objetivo)}
    if numeros and numeros != {acta}:
        return False
    for patron, campo in ((SC, "subcontrato"), (EP, "solicitud")):
        if any(x.upper() != datos[campo] for x in patron.findall(objetivo)):
            return False
    indicador = meta.get("indicador")
    rol = INDICADORES.get(indicador)
    # El resultado derivado depende de la cadena completa de antecedentes.
    origenes = fuentes if rol in (None, "criterio") else {rol: fuentes[rol]}
    if indicador in _ORIGENES:
        origenes = {k: fuentes[k] for k in _ORIGENES[indicador] if k in fuentes}
    folios = {f["folio"].upper() for f in origenes.values()}
    if numeros and "aceptacion_ito_firmada" in origenes:
        folios.add(str(acta))
    if meta.get("folio") and meta["folio"].upper() not in folios:
        return False
    codigo = normalizar(meta.get("identificador", ""))
    if m := ACTA.fullmatch(codigo):
        return int(m[1]) == acta
    return not codigo or codigo.upper() in folios | {datos["subcontrato"], datos["solicitud"]}


def _hechos(f, p):
    """El rol de cada documento limita lo que puede acreditar, incluso si contiene otros importes."""
    asunto = normalizar(f["asunto"] or "")
    t = normalizar(f["texto"]).strip()
    estado = lectura_acta.situacion(asunto, t)
    if (f["restringida"] or f.get("truncado") or not f.get("folio")
            or f.get("vigencia") in ("historica", "sustituida", "anulada")
            or estado["estado"] in ("historico", "propuesta")):
        return
    frases = [s.strip() for s in re.split(r"\.\s+|;", t.rstrip("."))]
    autoridad = re.split(r"\s*[·:]\s*", asunto, maxsplit=1)[0].strip()
    if autoridad == "contrato" and estado["estado"] == "constatado":
        unidad = re.escape(normalizar(p["unidad"]))
        lineal = any(re.fullmatch(rf"(?:valorizacion|valoracion|pago) lineal por {unidad}", s) for s in frases)
        for s in frases:
            valores = {k: v for k, v, _ in lectura_acta.cifras(s, p)}
            if lineal and "cantidad_contratada" in valores and SC.search(asunto):
                yield "contrato", (valores["cantidad_contratada"], valores["contrato_clp"])
            if _CRITERIO.fullmatch(s):
                yield "criterio", True
    elif autoridad == "contratista" and EP.search(asunto):
        # Un protocolo anexo sin firma no convierte la solicitud en una recepción.
        for s in frases:
            m = re.fullmatch(rf"(?:el )?(?:cobro nuevo|monto solicitado)(?: es de|:)\s*({lectura_acta.ENTERO}) clp", s)
            if m and lectura_acta.situacion(asunto, s)["estado"] == "constatado":
                yield "solicitud", int(m[1].replace(".", ""))
    elif autoridad == "ito" and estado["firma"] == "firmada" and re.search(r"\bacumulad[ao]s?\b", t):
        for campo, valor, unidad in lectura_acta.mediciones(t, p, asunto):
            if campo == "aceptado" and unidad == p["unidad"]:
                yield "aceptacion_ito_firmada", valor
    elif autoridad == "tesoreria" and estado["firma"] != "sin_firma":
        for s in frases:
            s = s.removeprefix("el ")
            if s.startswith("acumulado "):
                for campo, valor, unidad in lectura_acta.mediciones(s, p, asunto):
                    if campo == "pagado" and unidad == "CLP":
                        yield "abono", valor
        if any(_SIN_TRANSFERENCIA.fullmatch(s) for s in frases):
            yield "sin_transferencia", True
    elif autoridad == "calidad" and "protocolo" in asunto and any(_SIN_RECEPCION.fullmatch(s) for s in frases):
        yield "protocolo_sin_recepcion", True
    elif (autoridad == "gerencia" and estado["estado"] == "constatado"
          and any(_MANDATO.fullmatch(s) for s in frases)):
        yield "jefatura_financiera", True


def conciliar(partida, grail):
    resultado = dict(tipo="conciliacion_pago", partida=partida["codigo"], autorizacion=False,
                     decision="humana", estado=grail["estado"])
    if grail.get("filtrado") or grail.get("parcial"):
        return dict(resultado, estado="no_disponible" if grail.get("filtrado") else "pendiente")
    if grail["estado"] not in ("verificada", "sin_resultados"):
        return resultado

    por_rol = defaultdict(list)
    contratos, solicitudes = set(), set()
    for f in grail["evidencias"]:
        for rol, valor in _hechos(f, partida):
            contexto = f["asunto"] + " " + f["texto"]
            contratos.update(x.upper() for x in SC.findall(contexto))
            solicitudes.update(x.upper() for x in EP.findall(contexto))
            fuente = {k: f[k] for k in ("folio", "evento", "ref", "corte")}
            if rol == "aceptacion_ito_firmada" and (m := ACTA.search(normalizar(f["asunto"]))):
                fuente["acta"] = int(m[1])
            por_rol[rol].append((valor, fuente))

    # No sumar acumulados ni decidir por orden de carga. Dos importes
    # distintos al mismo corte requieren revisión de sus documentos.
    datos, fuentes, conflictos = {}, {}, []
    for rol, candidatos in por_rol.items():
        corte = max(f["corte"] for _, f in candidatos)
        vigentes = [(v, f) for v, f in candidatos if f["corte"] == corte]
        if len({v for v, _ in vigentes}) > 1:
            conflictos.append(rol)
        else:
            datos[rol], fuentes[rol] = vigentes[0]
    if len(contratos) > 1 or len(solicitudes) > 1:
        conflictos.append("identidad_del_contrato_o_cobro")
    if conflictos:
        return dict(resultado, estado="contradiccion", conflictos=conflictos)
    faltantes = [k for k in REQUERIDOS if k not in datos]
    if faltantes:
        return dict(resultado, estado="incompleto", faltantes=faltantes)

    cantidad, total = datos["contrato"]
    aceptada, pagado, cobro = (datos[k] for k in ("aceptacion_ito_firmada", "abono", "solicitud"))
    if not cantidad or not total or aceptada > cantidad or total % cantidad:
        return dict(resultado, estado="incompleto", faltantes=["precio_lineal_entero_y_cantidad_compatible"])
    if ("protocolo_sin_recepcion" in fuentes and
            fuentes["protocolo_sin_recepcion"]["corte"] < fuentes["aceptacion_ito_firmada"]["corte"]):
        fuentes.pop("protocolo_sin_recepcion")
    precio = total // cantidad
    aceptado = precio * aceptada
    saldo = aceptado - pagado
    # La negativa de Tesorería debe proceder del mismo párrafo que el último
    # acumulado y cubrir la aceptación vigente. Un saldo no prueba por sí solo el estado del giro.
    if (fuentes.get("sin_transferencia") != fuentes["abono"] or saldo <= 0
            or fuentes["abono"]["corte"] < fuentes["aceptacion_ito_firmada"]["corte"]):
        fuentes.pop("sin_transferencia", None)
    respaldo = min(cobro, max(0, saldo))
    return dict(resultado, estado="conciliado", subcontrato=next(iter(contratos)),
                solicitud=next(iter(solicitudes)), fuentes=fuentes, unidad=partida["unidad"],
                corte=max(f["corte"] for f in fuentes.values()), moneda="CLP",
                decision="jefatura financiera" if "jefatura_financiera" in fuentes else "humana",
                contrato_clp=total, cantidad_contratada=cantidad, precio_unitario_clp=precio,
                cantidad_aceptada=aceptada, aceptado_clp=aceptado, pagado_clp=pagado,
                saldo_clp=saldo, cobro_clp=cobro, respaldado_clp=respaldo, expuesto_clp=cobro-respaldo,
                sin_transferencia=True if "sin_transferencia" in fuentes else None,
                operaciones=[
                    "precio_unitario_clp = contrato_clp / cantidad_contratada",
                    "aceptado_clp = cantidad_aceptada × precio_unitario_clp",
                    "saldo_clp = aceptado_clp − pagado_clp",
                    "respaldado_clp = min(cobro_clp, max(0, saldo_clp))",
                    "expuesto_clp = cobro_clp − respaldado_clp",
                ])
