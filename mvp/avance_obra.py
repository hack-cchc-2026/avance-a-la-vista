"""Mediciones de una partida. El programa registra únicamente el avance validado.

Esta proyección lee las actas vigentes en el servidor. No envía su texto, cambia la
bitácora, suma mediciones ni deduce cantidades de un monto o del precio unitario.
"""
from collections import defaultdict
from dataclasses import asdict, dataclass
import hashlib
import json
import re

from archivo import normalizar
import evidencia_obra
import resguardo

INDICADORES = ("declarado", "instalado", "validado", "aceptado", "facturado", "pagado")
ETIQUETAS = {k: "Avance " + k for k in INDICADORES}
ETIQUETAS["avance"] = "Avance registrado"

# Las cantidades de programa y los importes CLP son enteros en el contrato de la obra.
_ENTERO = r"(?:[0-9]{1,3}(?:\.[0-9]{3}){1,4}|[0-9]{1,15})"
_CABECERA = re.compile(r"(?:folio\s*[:#]?\s*)?([a-z0-9][a-z0-9._/-]{0,31})\s*\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*(.*)")
_VINCULO = re.compile(r"partida(?: vinculada)?\s*:\s*([a-z0-9_-]{1,20})")
_PRIVADO = re.compile(
    r"\b(?:privad[ao]s?|reservad[oa]s?|confidencial(?:es)?|notas? internas?|uso interno)\b"
)
_DESCARTAR = re.compile(
    r"\b(?:borrador|preliminar|propuesta|estimad[oa]s?|proyectad[oa]s?|anulad[oa]|"
    r"sin confirmar|sustituid[ao]|pendiente|por confirmar|por validar)\b"
)
_SIN_FIRMA = re.compile(
    r"\b(?:sin firma|no(?: \w+){0,4} (?:firmad[ao]s?|firmo)|falta(?: \w+){0,4} firma\w*|firma pendiente)\b"
)
_CODIGO = re.compile(r"(?<![\w-])[a-zA-Z0-9_-]+(?![\w-])")
_ADJETIVO = "|".join(k[:-1] + "[ao]s?" for k in INDICADORES)
_CONCEPTO = re.compile(
    r"\b(?:" + _ADJETIVO + r"|(?:declar|instal|valid|acept|factur|pag)(?:o|aron|acion))\b"
)


@dataclass(frozen=True)
class Medicion:
    indicador: str
    valor: int
    unidad: str
    corte: str | None
    partida: str
    fuente: dict


def concepto(palabra):
    return next(k for k in INDICADORES if palabra.startswith(k[:-3]))


def _medida(frase, p, firmada):
    """Solo enunciados afirmativos con unidad y magnitud identificables."""
    codigo = re.escape(p["codigo"].lower())
    unidad = re.escape(normalizar(p["unidad"])) + "s?"
    dato = rf"(?P<n>{_ENTERO})\s*(?P<u>{unidad}|clp)"
    # Una secuencia solo representa el acumulado si empieza en uno y el acta lo acredita.
    if firmada and (tramo := re.fullmatch(
        rf"(?:se reciben conformes|quedan aceptad[oa]s) (?:los|las) {unidad} 1 al ({_ENTERO})(?: acumulad[oa]s)?",
        frase,
    )):
        cantidad = int(tramo[1].replace(".", ""))
        if 0 < cantidad <= p["cantidad"]:
            return "aceptado", cantidad, p["unidad"]
        return None
    if _DESCARTAR.search(frase) or re.search(r"\b(?:si|no|durante|adicional\w*|diari[oa]s?)\b|[?%]", frase):
        return None
    for patron in (
        rf"(?:avance |superficie |cantidad |acumulado (?:efectivamente )?)?(?P<tipo>{_ADJETIVO})"
        rf"(?: de {codigo}| a [\w-]+ hasta el estado anterior| sigue siendo)?\s*[:,=]?\s*{dato}",
        rf"se (?P<tipo>(?:declar|instal|valid|acept|factur|pag)(?:o|aron)) {dato}(?: de [a-z ]+)?",
        rf"(?:se contabilizan |se registran )?{dato} (?P<tipo>{_ADJETIVO})",
        rf"(?P<solicitud>solicito valorizar) {dato} acumulad[oa]s",
    ):
        if m := re.fullmatch(patron, frase):
            indicador = concepto(m["tipo"]) if "tipo" in m.groupdict() else "declarado"
            valor = int(m["n"].replace(".", ""))
            if m["u"] == "clp":
                if indicador in ("declarado", "facturado", "pagado"):
                    return indicador, valor, "CLP"
            elif valor <= p["cantidad"]:
                return indicador, valor, p["unidad"]
    return None


def explicito(frase, p, ref):
    """El formato explícito puede alimentar controles sin convertir instalación en aceptación."""
    dato = _medida(frase, p, False)
    if dato and dato[2] == p["unidad"]:
        indicador, valor, unidad = dato
        return dict(campo=indicador, valor=valor, unidad=unidad, ref=ref)


def _fragmento(texto, p, asunto=""):
    """Proyección común a la ficha de Terreno y al fragmento autorizado de GRAIL."""
    if _PRIVADO.search(texto) or _DESCARTAR.search(asunto) or _SIN_FIRMA.search(asunto):
        return
    firmada = bool(re.search(r"\bfirmada\b", asunto) or re.match(
        r"^(?:medicion|acta|recepcion)(?: acumulada)? firmada[.;]", texto
    ))
    for frase in re.split(r"\.\s+|;", texto.rstrip(".")):
        frase = frase.strip()
        if firmada:
            frase = re.sub(r"^en reemplazo del borrador [0-9]+, ", "", frase)
        dato = _medida(frase, p, firmada)
        if dato and (dato[0] == "declarado" or not _SIN_FIRMA.search(texto)):
            yield dato


def alcance(fragmentos, partida, corte):
    """Mismo ámbito para el formato explícito y la lectura de actas ya archivadas."""
    lineas, folio, asunto, vinculada = {}, None, "", False
    for ref, f in fragmentos.items():
        t = normalizar(f["texto"]).strip()
        if _PRIVADO.search(t):
            break
        if re.match(r"partida(?: vinculada)?\s*:", t):
            if not (m := _VINCULO.fullmatch(t)) or m[1].upper() != partida:
                return {}, None, "", False
            vinculada = True
        elif cabecera := _CABECERA.fullmatch(t):
            if folio or cabecera[2] != corte or _DESCARTAR.search(cabecera[3]) or _SIN_FIRMA.search(cabecera[3]):
                return {}, None, "", False
            folio, asunto = cabecera[1].upper(), cabecera[3]
            lineas.clear()
            vinculada = False
        else:
            lineas[ref] = t
    return lineas, folio, asunto, vinculada


def _acta(r, p, otras):
    fragmentos = r.get("fragmentos", {})
    if not fragmentos or resguardo.reservado(fragmentos):
        return
    if "dotacion_plan" not in r["datos"] and (
        hashlib.sha256(json.dumps(fragmentos).encode()).hexdigest() != r.get("huella")
    ):
        return
    corte = r["datos"]["corte"]
    codigo = p["codigo"].lower()
    lineas, folio, asunto, vinculada = alcance(fragmentos, p["codigo"], corte)
    prefijo = re.compile(rf"(?:{re.escape(corte)} )?{re.escape(codigo)}(?:[.:·|,]\s*|\s+)")
    for ref, t in lineas.items():
        inicio = prefijo.match(t)
        if not inicio and not vinculada:
            continue
        if any((c if len(c) == 1 else c.upper()) in otras for c in _CODIGO.findall(fragmentos[ref]["texto"])):
            continue
        if inicio:
            t = t[inicio.end():]
        for dato in _fragmento(t, p, asunto):
            fuente = dict(tipo="acta", revision=r["revision"], evento=r["id"], ref=ref)
            if folio:
                fuente["folio"] = folio
            yield Medicion(*dato, corte, p["codigo"], fuente)


def desde_grail(fila):
    """Requiere el fragmento original y los metadatos fijados por el servidor."""
    ubicacion = fila.get("ubicacion") or {}
    cantidad = ubicacion.get("cantidad")
    unidad = ubicacion.get("unidad")
    codigo = fila.get("partida")
    if (not codigo or not unidad or type(cantidad) is not int or not fila.get("fecha_hecho")
            or not ubicacion.get("ref") or fila.get("estado") != "vigente" or fila.get("truncado")
            or ubicacion.get("corte") != fila["fecha_hecho"]):
        return
    p = dict(codigo=codigo, unidad=unidad, cantidad=cantidad)
    texto = normalizar(fila.get("contenido", ""))
    prefijo = rf"(?:{re.escape(fila['fecha_hecho'])} )?{re.escape(codigo.lower())}(?:[.:·|,]\s*|\s+)"
    texto = re.sub("^" + prefijo, "", texto)
    yield from _fragmento(texto, p, normalizar(ubicacion.get("asunto") or ""))


def proyectar(p, registros, revision, corte, otras):
    """Última medición por concepto y unidad, sin sustituir ni sumar conceptos."""
    programa = next(r for r in registros if r["tipo"] == "programa" and r["revision"] == revision)
    fuente = dict(tipo="programa", revision=revision, evento=programa["id"])
    medidas = [Medicion("validado", p["avance"], p["unidad"], corte, p["codigo"], fuente)]
    for r in evidencia_obra.vigentes(registros):
        if r["revision"] == revision:
            medidas.extend(_acta(r, p, otras))
    grupos = defaultdict(list)
    for m in medidas:
        grupos[m.indicador, m.unidad].append(m)
    actuales, conflictos = [], []
    for (campo, unidad), filas in grupos.items():
        ultimo = max(f.corte or "" for f in filas)
        vigentes = [f for f in filas if (f.corte or "") == ultimo]
        if len({f.valor for f in vigentes}) > 1:
            conflictos.append(dict(indicador=campo, unidad=unidad, corte=ultimo))
        else:
            actuales.append(asdict(vigentes[0]))
    presentes = {m["indicador"] for m in actuales}
    return dict(mediciones=actuales, sin_respaldo=[k for k in INDICADORES if k not in presentes],
                conflictos_medicion=conflictos)


# Se evalúa la salida contra las magnitudes consultadas. Esto no selecciona
# herramientas, interpreta la pregunta ni genera respuestas.
_LIMITE = re.compile(r"[,;]|\b(?:y|e|pero|frente a|mientras que|de un total de)\b|(?<!\w)\d+(?:[.,]\d+)*(?!\w)")
_FOLIO = re.compile(r"\b[A-Z]{1,8}-?\d{1,8}\b")
_RAZON = re.compile(rf"\s+(?:de|sobre)\s+{_ENTERO}\b")
_DOBLE = re.compile(rf"\b(?:{_ADJETIVO}) (?:y|e|o) (?:{_ADJETIVO})\b")


def afirmadas(frase):
    """Detecta una instalación o pago afirmados incluso si se omite la cantidad."""
    resultado = set()
    for tramo in re.split(r"[.;\n]|,\s+|\b(?:pero|aunque)\b", frase):
        if re.search(r"\b(?:no|sin|falta\w*|desconoc\w*|pendiente\w*|verificar|confirmar)\b|[?¿]", tramo):
            continue
        for m in re.finditer(r"\b(?:instal|pag)(?:ad[ao]s?|aron|o)\b", tramo):
            # «El pago» o «estado de pago» puede ser solo un sustantivo.
            if m[0] != "pago" or re.search(r"\b(?:se|ya)\s+$", tramo[:m.start()]):
                resultado.add(concepto(m[0]))
    return resultado


def magnitud(frase, inicio, fin):
    """Asocia verbos y adjetivos a la cantidad, no al total de «x de y unidades»."""
    antes, despues = frase[:inicio], frase[fin:]
    if re.search(rf"(?<!\w){_ENTERO}\s+(?:de|sobre)\s+$", antes):
        return ""
    despues = _RAZON.sub("", despues, count=1) if _RAZON.match(despues) else despues
    contexto = _LIMITE.split(antes)[-1] + " " + _LIMITE.split(despues, maxsplit=1)[0]
    etiquetas = {concepto(m[0]) for m in _CONCEPTO.finditer(contexto)}
    if len(etiquetas) > 1 or _DOBLE.search(frase):
        raise ValueError("Separa las cantidades por concepto y cita cada medición.")
    return next(iter(etiquetas), "")


def contrastar(frase, campo, contexto):
    """Un valor igual en otra columna o acta no prueba el concepto enunciado."""
    candidatas = [(k, h) for k, h in contexto if h.indicador == campo]
    folios = {h.folio.upper() for _, h in contexto if h.folio}
    codigos = {h.partida.upper() for _, h in contexto} | {"M2", "M3"}
    prefijos = {f.rstrip("0123456789") for f in folios}
    mencionados = {f for f in _FOLIO.findall(frase.upper())
                   if f not in codigos and (f in folios or f.rstrip("0123456789") in prefijos)}
    if len(mencionados) > 1:
        raise ValueError("Separa las mediciones de cada folio con su propia cita.")
    if mencionados:
        candidatas = [(k, h) for k, h in candidatas if h.folio and h.folio.upper() in mencionados]
    if not candidatas:
        raise ValueError(f"Falta una medición de {campo} en esa fuente. Consulta Terreno o precisa la ausencia.")
    return candidatas


def cantidad_exacta(texto, valor):
    """En las cantidades enteras, 3.000 significa tres mil incluso si también hay un 3."""
    numero = texto.removeprefix("$")
    return bool(re.fullmatch(_ENTERO, numero)) and numero.replace(".", "") == valor
