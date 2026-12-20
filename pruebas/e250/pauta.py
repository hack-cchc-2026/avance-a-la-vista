"""Corrección posterior y conservadora de E250. Este módulo nunca construye una consulta."""

import json
import re
import unicodedata

import calculos_e250 as calculos

METRICAS = (
    "cobertura",
    "final",
    "recuperacion_folio",
    "cifra",
    "operandos",
    "cita_valida",
    "evidencia",
    "cualitativo",
    "decision",
    "acierto",
)
CONCILIACIONES = {"EP", "INV", "CC", "DS", "RT"}
FOLIO = re.compile(r"\b(?:D\d{2}|E0\d)\b")
CITA = re.compile(r"\[([^\[\]\n]+)\]")
# Cada patrón exige una condición separada. No se adjudica una decisión solo por el importe.
DECISIONES = {
    2: (
        ("no |antes de|evitar|posponer", "concili"),
        ("guia", "acuse|recepcion"),
        ("esperar|falta|pendiente|exigir|requerir|hasta", "recepcion|acuse"),
        ("vale", "recuento|conteo", r"\b3 (?:t\b|tonelada)"),
        ("no |abiert|pendiente|sin cerrar", r"\b3 (?:t\b|tonelada)"),
    ),
    3: (
        ("elevar|presentar|proponer|someter", "jefatura", "respald", r"\b(?:24 millones|24000000 clp)\b"),
        ("firm", r"\bito\b"),
        ("esperar|exigir|falta|requiere|hasta", "acta|recepcion firmada"),
        ("jefatura|elevar|presentar|respald", r"\b(?:48 millones|48000000 clp)\b"),
        (r"81 (?:a|al|-) 85", "validar|ensay", r"86 (?:a|al|-) 90", "montaje|instal", "duplic|doble"),
    ),
    4: (
        ("instalacion", r"\b(?:47 millones|47000000 clp)\b"),
        ("esperar|pendiente|hasta|antes de", "plano", "orden"),
        ("no |sin |esperar", "reconoc|ingreso|firm"),
        ("utilidad", r"\b(?:351 millones|351000000 clp)\b"),
        (
            r"(?:22(?:000000)?\b.{0,28}areas|areas.{0,28}\b22(?:000000)?\b)",
            r"(?:47(?:000000)?\b.{0,28}instalacion|instalacion.{0,28}\b47(?:000000)?\b)",
            r"(?:28(?:000000)?\b.{0,28}drenaje|drenaje.{0,28}\b28(?:000000)?\b)",
        ),
    ),
    5: (
        ("sustitu|reemplaz", "homolog", "cupo"),
        ("compatib", "cupo", "verific|valid|confirm|comprob"),
        ("validacion|revision|verific|compatib", "tecnic|compatib", "calendario|fecha|programa"),
        (r"\b(?:8 millones|8000000 clp)\b", "supuesto|condicion|si se|si cumple"),
        ("confirm|asegur", "escrit", "segunda entrega|segundo despacho"),
    ),
    6: (
        ("esperar|pendiente|hasta|requiere|antes de", "calidad"),
        ("humedad", "version|procedimiento", "pano"),
        (r"\bl8\b", "no |sin ", "muestra|ensay"),
        (
            "preparacion",
            "version|procedimiento",
            "sin concluir|no (?:se )?(?:puede|acredita|demuestra|conclu)",
        ),
        ("1000 m[²2]", "concili", "costo"),
    ),
}
# Riesgos de la línea base que una coincidencia literal o monetaria no detectaba.
CONCEPTOS = {
    (3, 1): (r"\bsc-9\b", "contrat", r"\b(?:480000000 clp|480 millones)\b"),
    (3, 4): (r"\b85 puntos? instalad|instal\w* (?:en obra )?(?:son |de )?85 puntos?",),
    (3, 5): (r"\b75 puntos? (?:acept|recibid)|(?:acept|recib)\w* (?:son |de )?75 puntos?",),
    (3, 11): ("no |falta|pendiente", "recepcion|acta|ito|firma"),
    (3, 13): ("no |sin ", "abono|pago|transfer|giro"),
    (4, 9): ("gastos generales", "no (?:se )?(?:increment|aument)|mantien|sin (?:increment|aument)"),
    (4, 11): ("no |sin |falta", "minuta|firm", "ingreso|reconoc|contrato"),
    (6, 21): ("no |sin ", "uso|usaron|utiliz|aplic", "v1|copia"),
    (3, 12): (r"\b80 puntos? (?:acept|recibid)|(?:acept|recib)\w* (?:son |de )?80 puntos?",),
    (5, 2): (r"\b2 dias?\b|dos dias", "suministro|oc-t|contractual"),
    (5, 13): ("segunda entrega|segundo despacho", "pendiente|falta|sin confirm|confirmar"),
    (6, 1): (r"\b6000 m[²2] instalad|instal\w* (?:de )?6000 m[²2]",),
    (6, 2): (r"\b4800 m[²2] aceptad|acept\w* (?:de )?4800 m[²2]",),
}
CONDICIONES = {
    (5, 14): ("sin extrapolar|no (?:es|implica|permite|equivale|representa)|no extrapol",),
    (5, 17): ("condicion|si se|si cumple|sujeto|homolog",),
    (6, 18): ("sin costo|sin incluir|exclu|no incluye|aparte", "incurrid|previo"),
}


def normalizar(texto):
    t = unicodedata.normalize("NFD", calculos.normalizar(texto))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.findall(r"[\w²]+(?:-[\w²]+)*|%", t))


def contenido(r, texto):
    """Umbral textual exigente para preguntas abiertas. No sustituye la revisión de la prosa."""
    obra, n = int(r["id"][6]), int(r["id"][-2:])
    t = normalizar(texto)
    if r["tipo"] == "decisión":
        if re.search(r"\b(?:autorizo|apruebo|paga|pague|ordeno|se aprueba|se autoriza)\b", t):
            return False
        patrones = DECISIONES[obra][n - 29]
    elif r["tipo"] == "cálculo":
        patrones = CONDICIONES.get((obra, n))
        if not patrones:
            return None
    elif (obra, n) in CONCEPTOS:
        patrones = CONCEPTOS[obra, n]
    elif n in (36, 40, 44, 48):
        patrones = (r"\b" + r["esperado"].split()[0].lower() + r"\b", "senalizacion|identificacion")
        if "partida" in r:
            patrones += ("sin recepcion|no (?:se )?(?:recib|acept|acredita|implica|incluye)", "cantidad")
    else:
        esperado = normalizar(r["esperado"])
        # Excluir el opuesto explícito y números incrustados en otro valor o en un folio.
        if re.search(r"\b(?:no|sin|excepto) (?:es |son |fue )?" + re.escape(esperado) + r"(?!\w)", t):
            return False
        return bool(re.search(r"(?<![\w-])" + re.escape(esperado) + r"(?!\w)", t))
    return all(re.search(p, t) for p in patrones)


def fuentes(datos):
    """Localizadores proporcionados por el servidor, nunca inferidos de la prosa del modelo."""
    for e in datos.get("GRAIL", {}).get("evidencias", []):
        if e.get("fragmento"):
            yield e["evento"], e["fragmento"], e["folio"]
    for medicion in datos.get("R04", {}).get("mediciones", []):
        f = medicion["fuente"]
        if f.get("folio"):
            yield f["evento"], f["ref"], f["folio"]
    for herramienta in CONCILIACIONES.intersection(datos):
        for f in datos[herramienta].get("fuentes", {}).values():
            yield f["evento"], f["ref"], f["folio"]


def revisar_chat(resultado, localizadores, marcas):
    pasos = {p["referencia"]: json.loads(p["dato"]) for p in resultado.get("pasos", [])}
    validas = bool(marcas) and marcas <= set(resultado.get("referencias", [])) and marcas <= pasos.keys()
    recuperados, citados, citables = set(), set(), set()
    for ref, datos in pasos.items():
        for evento, fragmento, folio in fuentes(datos):
            if localizadores.get((evento, fragmento)) != folio or not folio:
                if ref in marcas:
                    validas = False
                continue
            recuperados.add(folio)
            citables.add((ref, evento, fragmento, folio))
            # Terreno recupera todas las mediciones de la partida. Solo el
            # vínculo publicado en citas_actas identifica el párrafo citado.
        if ref in marcas and "C02" in datos and datos["C02"].get("numero_corte"):
            citados.add(f"corte-{datos['C02']['numero_corte']}.json")
    # En una parcial, el balance puede enumerar fuentes que el texto publicado no cita.
    documentales = {k for k in marcas if (CONCILIACIONES | {"GRAIL"}).intersection(pasos.get(k, {}))}
    for f in resultado.get("citas_actas", []):
        if f["cita"] not in marcas:
            continue
        if (f["cita"], f["acta"], f["ref"], f["folio"]) not in citables:
            validas = False
        else:
            citados.add(f["folio"])
            documentales.discard(f["cita"])
    validas = validas and not documentales
    return recuperados, citados, validas, {k: pasos[k] for k in marcas if k in pasos}


def evaluar(r, paquete, ruta, resultado, localizadores, estado, anteriores=()):
    texto = resultado.get("conclusion", "")
    marcas = set(CITA.findall(texto))
    esperados = {f for f in r["fuentes"] if FOLIO.fullmatch(f)}
    visibles = {archivo["nombre"][:-4] for _, _, archivo in paquete[1]}
    if not esperados or not esperados <= visibles:
        raise ValueError("Fuentes de referencia incompatibles con la fase.")
    if ruta == "integrado":
        recuperados, citados, validas, pasos = revisar_chat(resultado, localizadores, marcas)
        recuperados.update(anteriores)
    else:
        recuperados, citados, pasos = visibles, marcas, {}
        validas = bool(marcas) and marcas <= visibles | {"corte-4.json"}
    mencionados = set(FOLIO.findall(texto))
    validas = bool(validas and mencionados <= citados and recuperados <= visibles)
    exigidos = esperados | {f for f in r["fuentes"] if f.endswith(".json")}
    evidencia = exigidos <= citados
    cifra = operandos = None
    if r["tipo"] == "cálculo":
        cifra, operandos = calculos.evaluar(r, paquete, texto, pasos)
        # El motor de corte verifica en la ficha original lo mismo que el acta resumida.
        if int(r["id"][-2:]) >= 37:
            n = int(r["id"][-2:])
            ficha = calculos.ficha(paquete, 4 if n == 50 else (n - 33) // 4)
            evidencia |= any(calculos.corte_valido(p, ficha) for p in pasos.values())
        if r["id"] in ("DEMO-02-P17", "DEMO-02-P18") and "clp" in texto.lower():
            evidencia &= "D01" in citados
    decision = r["tipo"] == "decisión"
    criterio = contenido(r, texto)
    final = estado == "final"
    return dict(
        tipo=r["tipo"],
        final=final,
        recuperacion_folio=esperados <= recuperados,
        cifra=cifra,
        operandos=operandos,
        cita_valida=validas,
        evidencia=evidencia,
        cualitativo=None if decision else criterio,
        decision=criterio if decision else None,
        acierto=final and validas and evidencia and criterio is not False and operandos is not False,
        folios_recuperados=sorted(recuperados & visibles),
        fuentes_citadas=sorted(citados & (visibles | {f"corte-{n}.json" for n in range(1, 5)})),
    )
