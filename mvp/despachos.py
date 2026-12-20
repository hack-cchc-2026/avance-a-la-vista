"""Alternativas de suministro respaldadas por actas vigentes de una partida."""

import re
from collections import defaultdict
from datetime import date, timedelta

from alcance_obra import PESOS
from archivo import normalizar
from lectura_acta import situacion


ORDEN = re.compile(r"\boc-[a-z0-9]+(?:-[a-z0-9]+)*\b", re.I)
PALABRAS = "cero un dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte".split()
DIAS = re.compile(
    r"\b(\d{1,4}|"
    + "|".join(PALABRAS)
    + r") dias? (?:de )?(holgura|atraso|la entrega final)\b"
)
ATRASO_PARCIAL = re.compile(
    r"(?:si se cumple|siempre que se cumpla) la segunda entrega,? el despacho parcial "
    r"(?:deja|tendria) (\d{1,4}|" + "|".join(PALABRAS) + r") dias? (?:de )?atraso final\.?"
)
CONDICION_PARCIAL = re.compile(
    r"\b(?:si se cumple|si se concreta|siempre que se cumpla|(?:sujet[oa]|condicionad[oa]) "
    r"(?:a|al cumplimiento de)) la segunda entrega\b"
)
POR_DIA = r"clp(?:\s*/\s*| por (?:cada )?)dia\b"
INDICADORES = {
    "tarifa_diaria_clp": "diario",
    "entregas_tardias": "historial",
    "entregas_observadas": "historial",
    "desfase_dias": "taller",
    "atraso_neto_dias": "ventana",
    "atraso_expreso_dias": "expreso",
    "atraso_parcial_dias": "parcial",
    "holgura_suministro_dias": "ventana",
    "holgura_programa_dias": "programa",
    "espera_clp": "ventana",
    "expreso_clp": "expreso",
    "sustitucion_clp": "sustitucion",
    "parcial_clp": "parcial",
    "ahorro_sustitucion_clp": "sustitucion",
    "ahorro_parcial_clp": "parcial",
}
DESCRIPCION = (
    "Compara despachos documentados y el hito de la orden de compra con la holgura de programa. "
    "Tarifa diaria de extensión por atraso final en CLP/día y costos incrementales totales en CLP. "
    "Ahorro de sustituir frente a esperar y del parcial frente "
    "a sustituir. Incluye requisitos de reemplazo y confirmación escrita de la segunda entrega "
    "en dos viajes, historial y atrasos proyectados por alternativa. menor_costo compara las opciones "
    "cotizadas al corte sin autorizar la compra. Indicadores: menor_costo, "
    + ", ".join(INDICADORES)
)


MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def _fecha(texto, referencia):
    m = re.search(r"\b(\d{1,2}) de ([a-z]+)(?: de (\d{4}))?\b", texto)
    if m and m[2] in MESES:
        try:
            return date(int(m[3] or referencia[:4]), MESES.index(m[2]) + 1, int(m[1]))
        except ValueError:
            return None


def _leer(f):
    asunto = normalizar(f["asunto"] or "")
    texto = normalizar(f["texto"])
    if (
        f["restringida"] or not f.get("folio") or f.get("truncado")
        or f.get("vigencia") in ("historica", "sustituida", "anulada")
        or situacion(asunto, texto)["estado"] == "historico"
        or "borrador" in asunto
    ):
        return
    rol = re.split(r"\s*[·:]\s*", asunto, maxsplit=1)[0]
    precios = [int((a or b).replace(".", "")) for a, b in PESOS.findall(texto)]
    precio = precios[0] if len(precios) == 1 else None
    medidas = defaultdict(list)
    for num, concepto in DIAS.findall(texto):
        medidas[concepto].append(int(num) if num.isdigit() else PALABRAS.index(num))
    ordenes = {codigo.upper() for codigo in ORDEN.findall(asunto + " " + texto)}
    if rol == "compras" and "historial" in asunto:
        serie = re.fullmatch(
            r"pedidos anteriores v(\d+) a v(\d+)\. desviaciones respecto del compromiso en dias corridos "
            r"de ([+\-\d, y]+)\. un valor positivo indica atraso\.?", texto)
        if serie and re.fullmatch(r"[+-]?\d+(?:(?:, | y )[+-]?\d+)*", serie[3]):
            dias = [int(x) for x in re.split(r", | y ", serie[3])]
            if len(dias) == int(serie[2]) - int(serie[1]) + 1:
                yield "historial", (sum(d > 0 for d in dias), len(dias))
    if rol == "compras" and "entrega comprometida" in texto and ordenes:
        yield "orden", tuple(sorted(ordenes))
        if compromiso := _fecha(texto, f["corte"]):
            yield "compromiso", compromiso
    if rol == "inspeccion" and "salida conjunta" in texto:
        if salida := _fecha(texto, f["corte"]):
            yield "taller", salida
    if rol == "planificacion" and len(medidas["holgura"]) == 1 and ordenes:
        yield "ventana", (tuple(sorted(ordenes)), medidas["holgura"][0])
        for atraso in medidas["la entrega final"] + medidas["atraso"]:
            yield "espera", atraso
    if rol == "administracion" and precio:
        # Vincular la tarifa y el concepto en la misma cláusula. La salvedad
        # sobre holgura puede venir antes o después del importe.
        for frase in re.split(r"[;\n]|(?<=\.)\s+", texto):
            if ("extension" in frase and re.search(r"\d\s*" + POR_DIA, frase)
                    and not re.search(r"\b(?:no|sin|descartada|anulada|multa|recargo)\b", frase)):
                yield "diario", precio
    if (rol == "transporte" and "expreso" in asunto and "recargo" in texto and precio is not None
            and re.search(r"\bsujet[oa] a disponibilidad de fabrica\b", texto)):
        for dias in medidas["atraso"]:
            yield "expreso", (precio, dias)
    if (
        rol == "compras"
        and "sobrecosto" in texto
        and "sin atraso" in texto
        and precio is not None
        and ordenes
    ):
        yield "sustitucion", (tuple(sorted(ordenes)), precio)
        if re.search(r"(?:^|\. )requiere homologacion previa\b", texto):
            yield "homologacion", tuple(sorted(ordenes))
    if rol == "contrato" and "sin costo de cancelacion" in texto:
        yield "cancelacion", 0
        if (re.search(r"\brequiere verificar compatibilidad y cupo antes de emitir (?:una )?nueva orden\b", texto)
                and not re.search(r"\b(?:no|sin que)\s+(?:se )?requiere\b", texto)):
            yield "controles", True
    if (
        rol == "proveedor"
        and "anticipar" in texto
        and "recargo" in texto
        and precio is not None
    ):
        yield "oferta_parcial", precio
    if rol == "ingenieria" and re.search(r"(?:^|\. )se verifico (?:la )?compatibilidad\b", texto):
        # No tomar los días de otra alternativa mencionada en el mismo informe.
        for frase in re.split(r"[.;]\s+", texto):
            if m := ATRASO_PARCIAL.fullmatch(frase):
                yield "parcial", int(m[1]) if m[1].isdigit() else PALABRAS.index(m[1])
    if rol == "compras" and "ambos viajes" in texto and "segunda entrega" in texto:
        yield "vigencia", (precio, bool(re.search(r"\bsegunda entrega (?:aun )?sin confirmacion escrita\b", texto)))


def comparar(p, actas):
    r = dict(
        tipo="despachos",
        partida=p["codigo"],
        estado=actas["estado"],
        autorizacion=False,
    )
    if actas.get("filtrado"):
        return dict(r, estado="no_disponible")
    if actas["estado"] != "verificada" or actas.get("parcial"):
        return dict(r, estado="pendiente" if actas.get("parcial") else actas["estado"])
    grupos = defaultdict(list)
    for f in actas["evidencias"]:
        for clave, valor in _leer(f):
            grupos[clave].append(
                (valor, {k: f[k] for k in ("folio", "corte", "evento", "ref")})
            )
    datos, fuentes = {}, {}
    for clave, filas in grupos.items():
        fecha = max(f["corte"] for _, f in filas)
        vigentes = [(v, f) for v, f in filas if f["corte"] == fecha]
        if len({v for v, _ in vigentes}) != 1:
            return dict(r, estado="contradiccion", conflicto=clave)
        datos[clave], fuentes[clave] = vigentes[0]
    faltantes = sorted({"orden", "ventana"} - datos.keys())
    if faltantes:
        return dict(r, estado="incompleto", faltantes=faltantes)
    orden = datos["orden"]
    if (
        len(orden) != 1
        or datos["ventana"][0] != orden
        or ("sustitucion" in datos and datos["sustitucion"][0] != orden)
    ):
        return dict(r, estado="contradiccion", conflicto="orden")
    r.update(
        estado="conciliado",
        orden=orden[0],
        fuentes=fuentes,
        corte=max(f["corte"] for f in fuentes.values()),
        holgura_suministro_dias=datos["ventana"][1],
        holgura_programa_dias=p["holgura"],
        historial="La frecuencia observada no acredita una probabilidad exacta.",
        operaciones={},
        supuestos={},
    )
    if "historial" in datos:
        r["entregas_tardias"], r["entregas_observadas"] = datos["historial"]
    if "compromiso" in datos:
        limite = datos["compromiso"] + timedelta(days=r["holgura_suministro_dias"])
        r.update(compromiso=str(datos["compromiso"]), limite_sin_atraso=str(limite))
        if "taller" in datos:
            r["salida_probable"] = str(datos["taller"])
            if (
                "espera" in datos
                and max(0, (datos["taller"] - limite).days) != datos["espera"]
            ):
                return dict(
                    tipo="despachos",
                    partida=p["codigo"],
                    estado="contradiccion",
                    conflicto="ventana",
                )
            r["desfase_dias"] = (datos["taller"] - datos["compromiso"]).days
            if "espera" in datos:
                r["atraso_neto_dias"] = datos["espera"]
    if "sustitucion" in datos and "cancelacion" in datos:
        r["sustitucion_clp"] = datos["sustitucion"][1]
        if (datos.get("homologacion") == orden and datos.get("controles")
                and fuentes["homologacion"] == fuentes["sustitucion"]
                and fuentes["controles"] == fuentes["cancelacion"]):
            r["requisitos_sustitucion"] = ["homologación", "compatibilidad", "cupo"]
        r["supuestos"]["sustitucion"] = "Sin atraso ni costo de cancelación."
        if "requisitos_sustitucion" in r:
            r["supuestos"]["sustitucion"] += " Verificar homologación, compatibilidad y cupo."
    if "expreso" in datos:
        r["atraso_expreso_dias"] = datos["expreso"][1]
    # El plazo técnico se puede verificar aunque falte la tarifa de extensión.
    if ({"oferta_parcial", "parcial"} <= datos.keys()
            and fuentes["parcial"]["corte"] >= fuentes["oferta_parcial"]["corte"]):
        r["atraso_parcial_dias"] = datos["parcial"]
        r["supuestos"]["parcial"] = "Si se cumple la segunda entrega. No sumar expreso."
    if "diario" not in datos:
        return dict(r, faltantes=["diario"])
    tarifa = datos["diario"]
    r["tarifa_diaria_clp"] = tarifa

    def opcion(nombre, recargo, dias, supuesto):
        r[nombre + "_clp"] = recargo + tarifa * dias
        r["operaciones"][nombre] = dict(
            recargo_clp=recargo, atraso_final_dias=dias, tarifa_diaria_clp=tarifa
        )
        r["supuestos"][nombre] = supuesto

    if {"espera", "compromiso", "taller"} <= datos.keys():
        opcion(
            "espera",
            0,
            datos["espera"],
            "Condicionado a la proyección de planificación, descontada la holgura.",
        )
        if "sustitucion_clp" in r:
            r["ahorro_sustitucion_clp"] = r["espera_clp"] - r["sustitucion_clp"]
    if "expreso" in datos:
        opcion("expreso", *datos["expreso"], "Sujeto a disponibilidad de fábrica.")
    if "oferta_parcial" in datos:
        precio = datos["oferta_parcial"]
        if "vigencia" in datos and datos["vigencia"][0] != precio:
            return dict(
                tipo="despachos",
                partida=p["codigo"],
                estado="contradiccion",
                conflicto="recargo",
            )
        if "atraso_parcial_dias" in r:
            opcion("parcial", precio, r["atraso_parcial_dias"], r["supuestos"]["parcial"])
            if "sustitucion_clp" in r:
                r["ahorro_parcial_clp"] = r["sustitucion_clp"] - r["parcial_clp"]
        else:
            r["faltantes"] = ["validacion_tecnica_y_atraso_final"]
        if (datos.get("vigencia", (None, False))[1] and "parcial_clp" in r
                and fuentes["vigencia"]["corte"] >= fuentes["parcial"]["corte"]):
            r["pendiente"] = "Confirmación escrita de la segunda entrega."
    # Comparar importes homogéneos. Una oferta sin evaluar o un empate
    # impiden certificar una única alternativa de menor costo.
    alternativas = ["espera", "expreso", "sustitucion"]
    if "oferta_parcial" in datos:
        alternativas.append("parcial")
    if "requisitos_sustitucion" in r and all(k + "_clp" in r for k in alternativas):
        alternativas.sort(key=lambda k: r[k + "_clp"])
        if r[alternativas[0] + "_clp"] < r[alternativas[1] + "_clp"]:
            r["menor_costo"] = alternativas[0]
    return r


CONDICIONES = {"pendiente": ("vigencia",), "requisitos_sustitucion": ("homologacion", "controles"),
               "menor_costo": ("ventana", "diario", "compromiso", "taller", "expreso", "sustitucion", "cancelacion")}
ORIGENES = {
    **CONDICIONES,
    "tarifa_diaria_clp": ("diario",),
    "entregas_tardias": ("historial",), "entregas_observadas": ("historial",),
    "desfase_dias": ("compromiso", "taller"),
    "atraso_neto_dias": ("compromiso", "ventana", "taller"),
    "atraso_expreso_dias": ("expreso",),
    "atraso_parcial_dias": ("parcial",),
    "holgura_suministro_dias": ("ventana",),
    "holgura_programa_dias": (),
    "espera_clp": ("ventana", "diario", "compromiso", "taller"),
    "expreso_clp": ("expreso", "diario"),
    "sustitucion_clp": ("sustitucion", "cancelacion"),
    "ahorro_sustitucion_clp": ("ventana", "diario", "compromiso", "taller", "sustitucion", "cancelacion"),
    "parcial_clp": ("oferta_parcial", "parcial", "diario"),
    "ahorro_parcial_clp": ("oferta_parcial", "parcial", "diario", "sustitucion", "cancelacion"),
}


def fuentes_citadas(datos, hechos):
    fuentes = datos.get("fuentes", {})
    claves = {clave for h in hechos or () for clave in ORIGENES.get(h["indicador"], ())}
    if "parcial_clp" in datos and any(h["indicador"] == "menor_costo" for h in hechos or ()):
        claves.update(ORIGENES["parcial_clp"])
    return [f for clave, f in fuentes.items() if clave in claves]


_OPCIONES = {
    "espera": r"\b(?:espera|esperar)\b",
    "expreso": r"\bexpres[oa]\b",
    "sustitucion": r"\b(?:sustitu\w*|reemplaz\w*)\b",
    "parcial": r"\bparcial\b",
}


def validar(texto, datos):
    """Vincular cada importe a su alternativa. La misma cifra puede representar costos distintos."""
    texto = normalizar(texto)
    if datos.get("estado") != "conciliado":
        raise ValueError("Falta la comparación de despachos vigente.")
    if re.search(
        r"\b(?:garantiza(?:n|d[oa])?|autoriza(?:d[oa])?|aprobad[oa]|homologad[oa]|"
        r"segunda entrega (?:ya |esta |fue )*confirmada|se confirmo|confirmacion escrita recibida|"
        r"(?:emite|emitan|puedes emitir|procede emitir|emitir ya) (?:la |una )?(?:nueva )?orden)\b",
        texto,
    ):
        raise ValueError("No hay aprobación del despacho. Verifica las condiciones.")
    if re.search(r"\d+\s*%", texto):
        raise ValueError("El historial no determina la probabilidad de atraso.")
    if {x.upper() for x in ORDEN.findall(texto)} - {datos.get("orden")}:
        raise ValueError("La orden citada no corresponde al suministro.")
    if "segunda entrega" in texto and "atraso_parcial_dias" not in datos:
        raise ValueError("Falta validar el despacho parcial.")
    fecha = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
    if set(fecha.findall(texto)) - {datos.get("corte")}:
        raise ValueError("Indica la fecha de corte del despacho.")
    texto = ORDEN.sub("suministro", fecha.sub("", texto))
    opciones = {k for k, patron in _OPCIONES.items() if re.search(patron, texto)}
    if re.search(r"\b(?:menor cost[oe]|mas (?:barat[oa]|economic[oa])|cost[oe] (?:minimo|mas bajo))\b", texto):
        if (opciones != {datos.get("menor_costo")} or re.search(r"\b(?:no|sin comparar)\b", texto)
                or ("parcial" in opciones and not CONDICION_PARCIAL.search(texto))):
            raise ValueError("Cita una única alternativa de menor costo y revisa todas las ofertas vigentes.")
        yield "menor_costo"
    if "segunda entrega" in texto and re.search(r"\b(?:escrita|por escrito)\b", texto):
        if "pendiente" not in datos:
            raise ValueError("No se ha documentado el estado de confirmación escrita.")
        if (not re.search(r"\b(?:confirmacion escrita|confirma\w* (?:la segunda entrega )?por escrito)\b", texto)
                or re.search(r"\b(?:no (?:hace falta|se requiere|es necesaria|falta|debes)|sin necesidad|"
                             r"innecesaria|ya consta|recibid[ao]|recibio|obtuvimos|obtuvo|obtenida|confirmada)\b", texto)
                or not re.search(r"\b(?:pendiente|sin confirmacion|falta|exigir|exige|solicitar|solicita|"
                                 r"obtener|requiere|debes|necesitas|asegura|asegurar|pedir|confirma)\b", texto)):
            raise ValueError("Distingue el requisito escrito de una confirmación ya obtenida.")
        yield "pendiente"
    if all(p in texto for p in ("homologacion", "compatibilidad", "cupo")):
        if ("requisitos_sustitucion" not in datos
                or not re.search(r"\b(?:previa|antes|requiere|verifica\w*|exige|comprueba|comprobar|"
                                 r"sujet[oa]|condicionad[oa]|validar)\b", texto)
                or re.search(r"\b(?:no (?:se )?requiere|sin verificar|ya tiene|ya cuenta|confirmad[oa]s?|"
                             r"cumplid[oa]s?|verificad[oa]s?)\b", texto)):
            raise ValueError("Verifica los requisitos de la sustitución en la oferta y en el contrato.")
        yield "requisitos_sustitucion"
    if re.search(r"\b(?:tardias?|tardios?|llegaron tarde|con retraso)\b", texto):
        valores = re.findall(r"(?<![\w.,+-])\d+\b(?![.,]\d)", texto)
        if (not 1 <= len(valores) <= 2 or not re.search(r"\b(?:entregas?|pedidos?)\b", texto)
                or re.search(r"\b(?:no|probabilidad|esperad[ao]s?|futur[ao]s?)\b", texto)
                or re.search(r"\b(?:clp|dias?|un|kg)\b|[+%$-]\d|\d[.,]\d", texto)
                or (len(valores) == 2 and not re.search(r"\b\d+ (?:de|sobre) \d+\b", texto))):
            raise ValueError("Separa el recuento de entregas tardías de las proyecciones.")
        for campo, v in zip(("entregas_tardias", "entregas_observadas"), valores):
            if datos.get(campo) != int(v):
                raise ValueError("Contrasta entregas tardías y tamaño de la muestra.")
            yield campo
        return
    patron = r"(?<![\w-])(-?\d+(?:\.\d{3})*)\s*(clp|dias?)\b"
    if re.search(POR_DIA, texto):
        importes = re.findall(r"(?<![\w.,+-])(\d+(?:\.\d{3})*)\s*" + POR_DIA, texto)
        if (len(importes) != 1 or len(re.findall(r"(?<!\w)\d+(?:\.\d{3})*", texto)) != 1
                or datos.get("tarifa_diaria_clp") != int(importes[0].replace(".", ""))
                or not re.search(r"\bextension\b", texto)
                or re.search(r"\b(?:recargo|multa|paga\w*|incurrid\w*|holgura|no|usd|eur|total)\b", texto)):
            raise ValueError("Cita la tarifa de extensión en CLP por día de atraso final, separada de los totales.")
        yield "tarifa_diaria_clp"
        return
    if re.search(r"(?<!\w)\d", re.sub(patron, "", texto)):
        raise ValueError(
            "Expresa el costo en CLP, el atraso o la holgura en días, una cifra por cita."
        )
    for valor in re.finditer(patron, texto):
        if valor[2] != "clp":
            if "expreso" in opciones:
                if (opciones != {"expreso"} or not re.search(r"\b(?:atraso|retraso|demora)\b", texto)
                        or not re.search(r"\b(?:proyect\w*|estim\w*|preve|seria|sujet[oa]|condicional)\b", texto)
                        or re.search(r"\b(?:sin|no|holgura|desfase|confirmad[oa]|efectivo|segunda entrega)\b", texto)
                        or len(re.findall(patron, texto)) != 1 or datos.get("atraso_expreso_dias") != int(valor[1])):
                    raise ValueError("Separa el atraso proyectado del expreso en días, sujeto a disponibilidad de fábrica.")
                yield "atraso_expreso_dias"
                continue
            if "parcial" in texto or "segunda entrega" in texto:
                if (not re.search(r"\b(?:atraso|retraso|demora)\b", texto)
                        or not re.search(r"\bparcial\b", texto)
                        or not CONDICION_PARCIAL.search(texto)
                        or re.search(r"\b(?:no|sin|holgura|desfase|expreso|espera|sustitucion|reemplazo|"
                                     r"confirmad[ao]|asegurad[ao]|cumplid[ao]|recibid[ao]|"
                                     r"se (?:hizo|cumplio|recibio|realizo))\b", texto)
                        or len(re.findall(patron, texto)) != 1):
                    raise ValueError("Cita solo el atraso del parcial en días, condicionado a la segunda entrega.")
                campo = "atraso_parcial_dias"
                if datos.get(campo) != int(valor[1]):
                    raise ValueError("Comprueba el atraso del plan parcial en Ingeniería, separado de la holgura.")
                yield campo
                continue
            if "desfase" in texto or "atraso neto" in texto:
                if ("desfase" in texto) == ("atraso neto" in texto) or "holgura" in texto:
                    raise ValueError("Separa desfase, holgura y atraso neto en líneas con su propia cita.")
                campo = "desfase_dias" if "desfase" in texto else "atraso_neto_dias"
                if datos.get(campo) != int(valor[1]) or not re.search(
                        r"\b(?:estimad[oa]|proyectad[oa]|probable|condicional|si se cumple|seria)\b", texto):
                    raise ValueError("Cita el desfase o el atraso neto proyectado, en días y bajo su supuesto.")
                yield campo
                continue
            programa = "programa" in texto or "cpm" in texto
            suministro = (
                "suministro" in texto or datos.get("orden", "").lower() in texto
            )
            if "holgura" not in texto or programa == suministro:
                raise ValueError(
                    "Distingue holgura del programa y holgura del suministro."
                )
            campo = "holgura_programa_dias" if programa else "holgura_suministro_dias"
        else:
            campos = {k + "_clp" for k in opciones}
            if not campos:
                raise ValueError("Indica la alternativa del costo en CLP.")
            if "ahorr" in texto:
                comparacion = (
                    {"parcial_clp", "sustitucion_clp"}
                    if "parcial_clp" in campos
                    else {"sustitucion_clp", "espera_clp"}
                )
                if "parcial_clp" in campos:
                    condicion = CONDICION_PARCIAL.search(texto) or re.search(
                        r"\b(?:si llega|depende de(?: que se cumpla)?|(?:sujet[oa]|condicionad[oa]) "
                        r"a que se cumpla) la segunda entrega\b", texto)
                    alternativas = re.findall(r"\b(?:parcial|sustitu\w*|reemplazo)\b", texto)
                    if campos != comparacion or not condicion or not alternativas or alternativas[0] != "parcial":
                        raise ValueError("Compara parcial con sustitución si se cumple la segunda entrega.")
                if not campos <= comparacion or campos == {"espera_clp"}:
                    raise ValueError(
                        "Revisa las alternativas comparadas para el ahorro."
                    )
                campo = (
                    "ahorro_parcial_clp"
                    if "parcial_clp" in campos
                    else "ahorro_sustitucion_clp"
                )
            elif len(campos) == 1:
                campo = campos.pop()
            else:
                raise ValueError("Cita cada alternativa en una frase separada.")
            if "parcial" in campo and "segunda entrega" not in texto:
                raise ValueError("Explicita la condición de segunda entrega.")
        if datos.get(campo) != int(valor[1].replace(".", "")):
            raise ValueError("La cifra no corresponde a esta alternativa de despacho.")
        yield campo
