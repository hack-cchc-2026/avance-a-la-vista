"""Mediciones de una partida. El programa registra únicamente el avance validado.

Esta proyección lee las actas vigentes en el servidor. No envía su texto, cambia la
bitácora, suma mediciones ni deduce cantidades de un monto o del precio unitario.
"""
from collections import defaultdict
from dataclasses import asdict, dataclass
import re

import actas_grail
from archivo import normalizar
import evidencia_obra
import resguardo
import lectura_acta
from lectura_acta import ADJETIVO, ENTERO, ETIQUETAS, INDICADORES, concepto

_CONCEPTO = re.compile(
    r"\b(?:" + ADJETIVO + r"|(?:declar|instal|valid|acept|factur|pag)(?:o|aron|acion))\b"
)


@dataclass(frozen=True)
class Medicion:
    indicador: str
    valor: int
    unidad: str
    corte: str | None
    partida: str
    fuente: dict


def _acta(r, p, otras):
    fragmentos = r.get("fragmentos", {})
    if not fragmentos or resguardo.reservado(fragmentos):
        return
    if "dotacion_plan" not in r["datos"] and (
        actas_grail.huella(fragmentos) != r.get("huella")
    ):
        return
    corte = r["datos"]["corte"]
    for h in lectura_acta.leer(fragmentos, p, corte, otras):
        if h.get("sector") or h.get("campo") not in INDICADORES:
            continue
        fuente = dict(tipo="acta", revision=r["revision"], evento=r["id"], ref=h["ref"],
                      firma=h["firma"], estado=h["estado"])
        if h.get("folio"):
            fuente["folio"] = h["folio"]
        yield Medicion(h["campo"], h["valor"], h["unidad"], corte, p["codigo"], fuente)


def desde_grail(fila):
    """Requiere el fragmento original y los metadatos fijados por el servidor."""
    ubicacion = fila.get("ubicacion") or {}
    cantidad = ubicacion.get("cantidad")
    unidad = ubicacion.get("unidad")
    codigo = fila.get("partida")
    if (ubicacion.get("restringida") or not codigo or not unidad or type(cantidad) is not int or not fila.get("fecha_hecho")
            or not ubicacion.get("ref") or fila.get("estado") != "vigente" or fila.get("truncado")
            or ubicacion.get("corte") != fila["fecha_hecho"]):
        return
    p = dict(codigo=codigo, unidad=unidad, cantidad=cantidad)
    texto = normalizar(fila.get("contenido", ""))
    prefijo = rf"(?:{re.escape(fila['fecha_hecho'])} )?{re.escape(codigo.lower())}(?:[.:·|,]\s*|\s+)"
    texto = re.sub("^" + prefijo, "", texto)
    yield from lectura_acta.mediciones(texto, p, normalizar(ubicacion.get("asunto") or ""))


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
_RAZON = re.compile(rf"\s+(?:de|sobre)\s+{ENTERO}\b")
_DOBLE = re.compile(rf"\b(?:{ADJETIVO}) (?:y|e|o) (?:{ADJETIVO})\b")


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
    if re.search(rf"(?<!\w){ENTERO}\s+(?:de|sobre)\s+$", antes):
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
                   if f not in codigos and (f in folios or f.rstrip("0123456789") in prefijos
                                            or re.fullmatch(r"D[0-9]{2,}|E0[0-9]+", f))}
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
    return bool(re.fullmatch(ENTERO, numero)) and numero.replace(".", "") == valor
