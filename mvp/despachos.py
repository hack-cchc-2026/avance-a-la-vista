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
INDICADORES = {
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
    "Costos incrementales totales en CLP. Ahorro de sustituir frente a esperar y del parcial frente "
    "a sustituir. Incluye las condiciones de la segunda entrega. Indicadores: "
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
        f["restringida"]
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
    if (
        rol == "administracion"
        and "extension" in texto
        and "por dia" in texto
        and precio
    ):
        yield "diario", precio
    if rol == "transporte" and "recargo" in texto and precio is not None:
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
    if rol == "contrato" and "sin costo de cancelacion" in texto:
        yield "cancelacion", 0
    if (
        rol == "proveedor"
        and "anticipar" in texto
        and "recargo" in texto
        and precio is not None
    ):
        yield "oferta_parcial", precio
    if (
        rol == "ingenieria"
        and "segunda entrega" in texto
        and "se verifico compatibilidad" in texto
    ):
        for dias in medidas["atraso"]:
            yield "parcial", dias
    if rol == "compras" and "ambos viajes" in texto and "segunda entrega" in texto:
        yield "vigencia", (precio, "sin confirmacion escrita" in texto)


def comparar(p, actas):
    r = dict(
        tipo="despachos",
        partida=p["codigo"],
        estado=actas["estado"],
        autorizacion=False,
    )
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
    if "sustitucion" in datos and "cancelacion" in datos:
        r["sustitucion_clp"] = datos["sustitucion"][1]
        r["supuestos"]["sustitucion"] = (
            "Sin atraso ni costo de cancelación. Verificar homologación, compatibilidad y cupo."
        )
    if "diario" not in datos:
        return dict(r, faltantes=["diario"])
    tarifa = datos["diario"]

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
        if (
            "parcial" in datos
            and fuentes["parcial"]["corte"] >= fuentes["oferta_parcial"]["corte"]
        ):
            opcion(
                "parcial",
                precio,
                datos["parcial"],
                "Si se cumple la segunda entrega. No sumar expreso.",
            )
            if "sustitucion_clp" in r:
                r["ahorro_parcial_clp"] = r["sustitucion_clp"] - r["parcial_clp"]
        else:
            r["faltantes"] = ["validacion_tecnica_y_atraso_final"]
        if datos.get("vigencia", (None, False))[1]:
            r["pendiente"] = "Confirmación escrita de la segunda entrega."
    return r


def validar(texto, datos):
    """Vincular cada importe a su alternativa. La misma cifra puede representar costos distintos."""
    texto = normalizar(texto)
    if re.search(
        r"\b(?:garantizado|autoriza|aprobado|homologado|segunda entrega confirmada)\b",
        texto,
    ):
        raise ValueError("No hay aprobación del despacho. Verifica las condiciones.")
    if re.search(r"\d+\s*%", texto):
        raise ValueError("El historial no determina la probabilidad de atraso.")
    if {x.upper() for x in ORDEN.findall(texto)} - {datos.get("orden")}:
        raise ValueError("La orden citada no corresponde al suministro.")
    if "segunda entrega" in texto and "parcial_clp" not in datos:
        raise ValueError("Falta validar el despacho parcial.")
    if "segunda entrega" in texto and "escrita" in texto and "pendiente" not in datos:
        raise ValueError("No se ha documentado el estado de confirmación escrita.")
    fecha = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
    if set(fecha.findall(texto)) - {datos.get("corte")}:
        raise ValueError("Indica la fecha de corte del despacho.")
    texto = ORDEN.sub("suministro", fecha.sub("", texto))
    patron = r"(?<![\w-])(-?\d+(?:\.\d{3})*)\s*(clp|dias?)\b"
    if re.search(r"(?<!\w)\d", re.sub(patron, "", texto)):
        raise ValueError(
            "Expresa el costo en CLP o la holgura en días, una cifra por cita."
        )
    for valor in re.finditer(patron, texto):
        opciones = {
            "espera": "espera_clp",
            "expres": "expreso_clp",
            "sustitu": "sustitucion_clp",
            "reemplazo": "sustitucion_clp",
            "parcial": "parcial_clp",
        }
        if valor[2] != "clp":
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
            campos = {v for k, v in opciones.items() if k in texto}
            if not campos:
                raise ValueError("Indica la alternativa del costo en CLP.")
            if "ahorr" in texto:
                comparacion = (
                    {"parcial_clp", "sustitucion_clp"}
                    if "parcial_clp" in campos
                    else {"sustitucion_clp", "espera_clp"}
                )
                if "parcial_clp" in campos:
                    condicion = re.search(
                        r"\b(?:si se cumple|si se concreta|si llega|sujet[oa]|condicionad[oa]|depende de)\b", texto)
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
