"""Contrasta declaraciones de suministro con saldos conciliados por recurso.

Se interpreta solo la salida. El modelo elige cómo investigar y qué responder.
Los nombres, el corte y los valores proceden del gemelo, nunca del texto del agente.
"""

import re
from dataclasses import replace
from decimal import Decimal

MEDIDAS = {"disponible", "cuarentena", "requerido", "faltante"}
# El predicado y su negación local definen el operador. Tener existencias
# y tener suficientes para completar una partida son relaciones distintas.
_RELACION = re.compile(
    r"\b(?P<neg>sin\s+|no\s+(?:(?:hay|existen?|se registran?|es|son|se dispone de)\s+)?"
    r"(?:(?:un|una|ningun|ninguna)\s+)?(?:(?:stock|existencias|materiales)\s+)?)?"
    r"(?:(?P<cubre>suficientes?|alcanzan?|bastan?|cubren?\s+(?:la demanda|la necesidad|el saldo|lo requerido|el requerimiento))"
    r"|(?P<falta>insuficientes?|escas[oa]s?|deficit|faltantes?|faltan?|escasez|carencia|desabastecimiento))\b"
    r"(?!\s+(?:confirmar|verificar|comprobar|conciliar|revisar|validar|conocer|cotizar|determinar|informacion|datos|evidencia|de informacion)\b)"
)
_CANTIDAD = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)?\s*(?:m[23]?|l|kg|un|ton)\b")
_MAGNITUD = re.compile(
    r"\b(?:(?P<disponible>disponibles?|disponibilidad)|(?P<cuarentena>cuarentena)|"
    r"(?P<requerido>requerid[oa]s?|necesari[oa]s?)|(?P<faltante>faltantes?|faltan?|deficit))\b"
)
_AGREGADO = re.compile(r"\b(?:materiales|recursos|insumos|suministro)\b")
_AUSENCIA = re.compile(r"\b(?:sin (?:stock|existencias)|no hay (?:stock|existencias)|stock agotado)\b")


def mencion(texto, nombre):
    """El vocabulario de recursos viene de las filas del corte."""
    return re.search(r"(?<!\w)" + re.escape(nombre) + r"s?(?!\w)", texto)


def conclusion(texto):
    return _RELACION.search(texto) or _AUSENCIA.search(texto)


def separar(texto, nombres):
    """Divide predicados con sujetos propios y conserva los sujetos plurales."""
    inicio = 0
    if nombres:
        for m in re.finditer(r",\s+|\s+(?:pero|mientras que|y)\s+", texto):
            izq, der = texto[inicio : m.start()], texto[m.end() :]
            if (
                any(mencion(izq, n) for n in nombres)
                and any(mencion(der, n) for n in nombres)
                and (conclusion(izq) or _CANTIDAD.search(izq))
                and (conclusion(der) or _CANTIDAD.search(der))
            ):
                yield izq
                inicio = m.end()
    yield texto[inicio:]


def polaridad(texto):
    """True exige faltante cero. False exige faltante positivo."""
    for m in _RELACION.finditer(texto):
        # «Faltante de 0 m²» y «faltan 4 m²» se contrastan como cantidades exactas.
        if m["falta"] and not m["neg"] and m["falta"].startswith(("falt", "deficit")):
            sufijo = texto[m.end() :]
            if re.match(r"\s*(?:de |es |al corte |[:·] *)?\d", sufijo):
                continue
            if re.match(r"\s*(?:de |es |[:·] *)?(?:cero|nulo)\b", sufijo):
                yield True
                continue
        yield bool(m["cubre"]) != bool(m["neg"])


def comprobar(frase, recursos, contexto, vincular, bodega, incompleto):
    """Vincula cada interpretación al valor que permite decidirla."""
    mencionados = {n for n in recursos if mencion(frase, n)}
    # El sujeto puede preceder al adjetivo («no hay madera suficiente»)
    # o seguirlo. Conservar la negación junto a su predicado.
    predicado = frase
    for n in sorted(mencionados, key=len, reverse=True):
        predicado = re.sub(r"\b(?:de\s+)?" + re.escape(n) + r"s?\b", " ", predicado)
    sentidos = set(polaridad(predicado))
    ausencia = not sentidos and (
        _AUSENCIA.search(frase)
        or any(re.search(r"\bno hay\s+$", frase[: mencion(frase, n).start()]) for n in mencionados)
    )
    if not sentidos and not ausencia and not mencionados:
        return contexto
    agregado = not mencionados and _AGREGADO.search(frase)
    if not mencionados and not agregado:
        raise ValueError("Identifica el material de bodega y cita su saldo conciliado.")
    if agregado and incompleto and (True in sentidos or ausencia):
        raise ValueError("La conciliación incompleta no permite concluir sobre todos los materiales.")
    if len(sentidos) > 1:
        raise ValueError("Separa las conclusiones opuestas por material con su propia cita.")
    materiales = [(k, h) for k, h in contexto if k in bodega and h.recurso]
    if mencionados:
        materiales = [(k, h) for k, h in materiales if h.material in mencionados]
    if (
        (sentidos or ausencia or _CANTIDAD.search(frase))
        and any(h.historico for _, h in materiales)
        and not re.search(r"\b(?:original|historico|inicial|anterior|al corte)\b", frase)
    ):
        raise ValueError("El avance cambió. Precisa que se trata del corte original o concilia el saldo.")
    if ausencia:
        campo = "cuarentena" if "en cuarentena" in frase else "disponible"
        contraste(materiales, campo, True, mencionados, vincular)
    if sentidos:
        contraste(materiales, "faltante", sentidos.pop(), mencionados, vincular)
    return [(k, h) for k, h in contexto if not h.recurso] + materiales


def contraste(materiales, campo, cero, mencionados, vincular):
    por_nombre = {}
    for k, h in materiales:
        if h.indicador == campo:
            por_nombre.setdefault(h.material, []).append((k, h))
    if not por_nombre or (mencionados and por_nombre.keys() != mencionados):
        raise ValueError("Falta saldo conciliado para el recurso, partida o corte de la cita.")
    correctos = []
    for opciones in por_nombre.values():
        if len({(h.partida, h.recurso, h.corte, h.unidad, h.valor) for _, h in opciones}) != 1:
            raise ValueError("Acota la partida y el corte. Hay saldos diferentes para el mismo material.")
        k, h = opciones[0]
        if (Decimal(h.valor) == 0) == cero:
            correctos.append((k, replace(h, relacion="igual a cero" if cero else "mayor que cero")))
    # «Faltan materiales» requiere al menos un faltante. Una declaración de
    # suficiencia o sobre sujetos enumerados debe sostenerse para todos.
    if not correctos or (len(correctos) != len(por_nombre) and (mencionados or cero)):
        raise ValueError(
            "La conclusión de suministro contradice el saldo. Compara disponible y requerido sin sumar cuarentena."
        )
    for opcion in correctos:
        vincular([opcion], campo)


def cantidad_exacta(texto, valor):
    # En los saldos físicos el punto del JSON separa decimales. No ofrecer
    # también la interpretación como separador de miles usada en montos CLP.
    return bool(re.fullmatch(r"\d+(?:[.,]\d+)?", texto)) and Decimal(texto.replace(",", ".")) == Decimal(
        valor
    )


def magnitud(texto, inicio, fin, contexto):
    """Evita intercambiar saldos, faltantes y cuarentena aunque coincida una cifra."""
    if not any(h.recurso for _, h in contexto):
        return contexto
    antes = list(_MAGNITUD.finditer(texto[:inicio]))
    sufijo = re.split(r"[,;]|\d|\b(?:pero|y|con)\b", texto[fin:], maxsplit=1)[0]
    campo = _MAGNITUD.search(sufijo) or (antes[-1] if antes else None)
    if campo is None:
        return contexto
    opciones = [(k, h) for k, h in contexto if h.recurso and h.indicador == campo.lastgroup]
    if campo.lastgroup == "faltante":
        return [(k, replace(h, relacion="igual a la cantidad declarada")) for k, h in opciones]
    return opciones
