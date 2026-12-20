"""Oráculo independiente de los 50 cálculos. Solo se utiliza después de la consulta."""

import ast
import operator
import re
from collections import Counter
from fractions import Fraction

# Cada expresión parte de los datos originales de las actas, no de un subtotal supuesto.
ACERO = "180-20-(135+3)"
ANTES = ACERO + "-6-5"
DESPUES = ANTES + "-8"
PRECIO = "(480000000/100)"
UTILIDAD = "(5600000000-5152000000)"
CAMBIOS = "(38000000+62000000+47000000+28000000)"
DESCUBIERTO = CAMBIOS + "-38000000"
OBSERVADO = "(600+300+300)"
FORMULAS = {
    2: ("180-20", ACERO, f"({ACERO})*950000", ANTES, DESPUES),
    3: (
        PRECIO,
        f"75*{PRECIO}",
        f"75*{PRECIO}-336000000",
        f"96000000-(75*{PRECIO}-336000000)",
        f"96000000-(80*{PRECIO}-336000000)",
    ),
    4: (UTILIDAD, CAMBIOS, DESCUBIERTO, f"{UTILIDAD}-({DESCUBIERTO})", f"{DESCUBIERTO}-40000000"),
    5: ("4/5*100", "12*2000000", "8000000+4*2000000", "12*2000000-15000000", "3000000+2*2000000"),
    6: (
        "6000-4800",
        f"{OBSERVADO}*32000",
        f"(600+300)/{OBSERVADO}*100",
        "4800/6000*100",
        f"({OBSERVADO}-200)*32000",
    ),
}
OPERACIONES = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
ECUACION = re.compile(r"(?<![\w.,])([(0-9][()0-9+*/ ×÷−-]{2,159})[ ]*=[ ]*([^\n\[]+)")
UNIDADES = {"%": r"%|por ciento", "CLP": r"clp|pesos", "t": r"t|toneladas?", "m²": r"m[²2]|metros cuadrados"}


def calcular(expresion):
    """Aritmética racional acotada, sin ejecutar código obtenido del modelo."""
    operandos = Counter()

    def visitar(nodo):
        if isinstance(nodo, ast.Constant) and type(nodo.value) is int and 0 <= nodo.value <= 10**12:
            operandos[nodo.value] += 1
            return Fraction(nodo.value)
        if isinstance(nodo, ast.BinOp) and type(nodo.op) in OPERACIONES:
            return OPERACIONES[type(nodo.op)](visitar(nodo.left), visitar(nodo.right))
        raise ValueError("Operador no admitido.")

    if not re.fullmatch(r"[()0-9+*/ -]{1,160}", expresion):
        raise ValueError("Expresión inválida.")
    valor = visitar(ast.parse(expresion.strip(), mode="eval").body)
    return valor, operandos


def ficha(paquete, n):
    fecha, corte = paquete[0][n - 1]
    real = sum(p["real"] for p in corte["partidas"])
    pendiente = sum(p["pendiente"] for p in corte["partidas"])
    return dict(
        numero_corte=n,
        corte=fecha,
        contrato_clp=corte["contrato"],
        gastos_generales_clp=corte["generales"],
        costo_registrado_clp=real,
        costo_pendiente_clp=pendiente,
        costo_directo_clp=real + pendiente,
        utilidad_clp=corte["contrato"] - corte["generales"] - real - pendiente,
    )


def referencia(r, paquete):
    """Devuelve las alternativas válidas como (expresión, resultado, unidad)."""
    obra, n = int(r["id"][6]), int(r["id"][-2:])
    if 14 <= n <= 18:
        expresion = FORMULAS[obra][n - 14]
    else:
        d = ficha(paquete, 4 if n == 50 else (n - 33) // 4)
        expresion = f"{d['costo_registrado_clp']}+{d['costo_pendiente_clp']}"
        if n == 50:
            expresion = f"{d['contrato_clp']}-{d['gastos_generales_clp']}-({expresion})"
    opciones = []
    for i, (valor, unidad) in enumerate(re.findall(r"(\d+) (CLP|t|m²|%)", r["esperado"])):
        formula = expresion if not i else f"({expresion})*950000"
        if calcular(formula)[0] != int(valor):
            raise ValueError("Los operandos no reproducen la pauta.")
        opciones.append((formula, int(valor), unidad))
    if not opciones:
        raise ValueError("Falta la unidad del cálculo.")
    return opciones


def normalizar(texto):
    # Separadores de miles chilenos, no fechas, identificadores ni números de cita.
    t = re.sub(r"\[[^\]]*\]|\b\d{4}-\d\d-\d\d\b", " ", texto.lower())
    t = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", t)
    return t.replace("−", "-").replace("×", "*").replace("÷", "/")


def contiene(t, valor, unidad):
    prefijo = rf"(?<![\w.,-]){valor}(?![\d.,]\d)"
    if re.search(rf"{prefijo}\s*(?:{UNIDADES[unidad]})(?!\w)", t):
        return True
    if unidad != "CLP":
        return False
    if re.search(rf"(?:\$|\bclp)\s*{valor}(?!\w|[.,]\d|\s*mill)", t):
        return True
    return valor % 1_000_000 == 0 and bool(
        re.search(rf"(?<![\w.,-]){valor // 1_000_000}\s*(?:millones|mclp)\b", t)
    )


def corte_valido(datos, esperado):
    ficha_citada = datos.get("C02", {})
    return all(ficha_citada.get(k) == v for k, v in esperado.items())


def roles(dato, fuentes):
    """Verificar el papel del folio además del localizador que coteja la pauta."""
    return all(dato.get("fuentes", {}).get(rol, {}).get("folio") == folio for rol, folio in fuentes.items())


def contrato(d, n, valor, texto):
    campo, concepto = {
        14: ("utilidad_inicial_clp", "utilidad[ _]inicial"),
        15: ("adicionales_clp", "adicionales|costo de los cambios"),
        16: ("descubierto_clp", "sin cobertura|descubierto"),
        17: ("utilidad_proyectada_clp", "utilidad[ _]proyectada"),
        18: ("descubierto_clp", "sin cobertura|descubierto"),
    }[n]
    if d.get(campo) != valor or not re.search(concepto, texto):
        return False
    if n in (14, 17):
        if (d.get("contrato_original_clp"), d.get("costo_inicial_clp")) != (5600000000, 5152000000):
            return False
        if not roles(d, {"base": "D01"}):
            return False
    if n == 14:
        return True
    costos = {"oc-01": 38000000, "cc-2": 62000000, "cc-3": 47000000, "cc-4": 28000000}
    if d.get("costos_clp") != costos or d.get("adicionales_clp") != sum(costos.values()):
        return False
    if not roles(d, {"costo:" + k: f"D{i:02}" for i, k in enumerate(costos, 2)}):
        return False
    if n == 15:
        return True
    reconocidos = dict.fromkeys(costos, 0)
    reconocidos["oc-01"] = 38000000
    fuentes = {"orden:oc-01": "D02", "politica": "D06"}
    if n == 18:
        reconocidos["cc-2"] = 40000000
        fuentes["orden:oc-02"] = "E02"
    return (
        d.get("reconocidos_clp") == reconocidos
        and d.get("reconocido_clp") == sum(reconocidos.values())
        and roles(d, fuentes)
    )


def despacho(d, n, valor, texto):
    # La frecuencia histórica de P14 no se calcula en esta herramienta.
    if n == 14 or d.get("orden") != "OC-T":
        return False
    opcion, recargo, dias, concepto = {
        15: ("espera", 0, 12, "espera"),
        16: ("expreso", 8000000, 4, "expres"),
        17: ("espera", 0, 12, "sustitu|reemplaz"),
        18: ("parcial", 3000000, 2, "parcial"),
    }[n]
    operacion = d.get("operaciones", {}).get(opcion, {})
    if not re.search(concepto, texto) or (
        operacion.get("recargo_clp"),
        operacion.get("atraso_final_dias"),
        operacion.get("tarifa_diaria_clp"),
    ) != (recargo, dias, 2000000):
        return False
    costo = recargo + dias * 2000000
    fuentes = {
        "espera": {"espera": "D02", "taller": "D05"},
        "expreso": {"expreso": "D07"},
        "parcial": {"oferta_parcial": "E01", "parcial": "E02"},
    }
    if d.get(opcion + "_clp") != costo or not roles(d, {"diario": "D03", **fuentes[opcion]}):
        return False
    if n == 17:
        return (
            "ahorr" in texto
            and d.get("sustitucion_clp") == 15000000
            and roles(d, {"sustitucion": "D08", "cancelacion": "D09"})
            and d.get("ahorro_sustitucion_clp") == costo - 15000000 == valor
        )
    if n == 18 and ("segunda entrega" not in texto or not re.search(r"\bsi |condicion|sujet|supedit", texto)):
        return False
    return valor == costo


def retrabajo(d, n, valor, texto):
    # RT no publica los porcentajes de P16 y P17. No atribuirle una división del modelo.
    if n not in (14, 15, 18) or d.get("unidad") != "m²":
        return False
    adicional = 200 if n == 18 else 0
    saldo = 1200 - adicional
    if (d.get("observado"), d.get("recibido_adicional"), d.get("retrabajo_pendiente")) != (
        1200,
        adicional,
        saldo,
    ):
        return False
    if n == 14:
        return (
            roles(d, {"instalado": "D01", "aceptado": "D02"})
            and d.get("instalado") == 6000
            and d.get("aceptado_inicial") == d.get("aceptado") == 4800
            and saldo == valor
            and bool(re.search("observad|por aceptar|pendiente|abiert|por reparar", texto))
        )
    sectores = d.get("sectores", {})
    originales = {"aulas norte": 600, "biblioteca": 300, "comedor": 300}
    if sectores.keys() != originales.keys():
        return False
    for sector, superficie in originales.items():
        pendiente = superficie - (adicional if sector == "aulas norte" else 0)
        if (sectores[sector].get("observado"), sectores[sector].get("pendiente")) != (superficie, pendiente):
            return False
    fuentes = {"observado": "D03", "tarifa": "D04"}
    if adicional:
        fuentes["recepcion_E03"] = "E03"
    return (
        roles(d, fuentes)
        and d.get("tarifa_clp") == 32000
        and d.get("costo_retrabajo_clp") == saldo * 32000 == valor
        and bool(re.search("retrabajo|repara|pendiente|previsto", texto))
    )


def motor(r, paquete, datos, valor, unidad, texto):
    """Comprobar los operandos del resultado citado, no un número en cualquier paso."""
    obra, n = int(r["id"][6]), int(r["id"][-2:])
    if n >= 37:
        esperado = ficha(paquete, 4 if n == 50 else (n - 33) // 4)
        return corte_valido(datos, esperado)
    if obra in (4, 5, 6):
        codigo, comprobar = {4: ("CC", contrato), 5: ("DS", despacho), 6: ("RT", retrabajo)}[obra]
        dato = datos.get(codigo, {})
        partida = r.get("partida") or paquete[0][-1][1]["partidas"][0]["codigo"]
        return (
            dato.get("estado") == "conciliado"
            and dato.get("partida") == partida
            and comprobar(dato, n, valor, texto)
        )
    if obra == 3:
        pago = datos.get("EP", {})
        campo, concepto = (
            ("precio_unitario_clp", "unitario|por punto|cada punto"),
            ("aceptado_clp", "aceptad|valorizad"),
            ("respaldado_clp", "respaldo|respaldad"),
            ("expuesto_clp", "expuest|exposicion|exposición|adelant"),
            ("expuesto_clp", "expuest|exposicion|exposición|adelant"),
        )[n - 14]
        esperados = dict(
            estado="conciliado",
            contrato_clp=480000000,
            cantidad_contratada=100,
            precio_unitario_clp=4800000,
            cantidad_aceptada=80 if n == 18 else 75,
            pagado_clp=336000000,
            cobro_clp=96000000,
        )
        return (
            pago.get(campo) == valor
            and any(
                re.search(concepto, frase) and contiene(frase, valor, unidad)
                for frase in re.split(r"[.;\n]", texto)
            )
            and all(pago.get(k) == v for k, v in esperados.items())
        )
    if obra == 2:
        inventario = datos.get("INV", {})
        campo = ("salida_patio", "exceso_inicial", "exceso_inicial_clp", "pendiente", "pendiente")[n - 14]
        esperados = dict(estado="conciliado", recibido=180, saldo_inicial=0, patio=20)
        if n >= 15:
            esperados.update(incorporado=135, merma_admisible=3)
        if n >= 17:
            esperados.update(adicional=6, segregado=5, traslado_conciliado=8 if n == 18 else 0)
            if unidad == "CLP":
                campo = "pendiente_clp"
        if unidad == "CLP":
            esperados["precio_unitario_clp"] = 950000
        return inventario.get(campo) == valor and all(inventario.get(k) == v for k, v in esperados.items())
    return False


def evaluar(r, paquete, texto, pasos_citados):
    t = normalizar(texto)
    cifra = False
    for formula, valor, unidad in referencia(r, paquete):
        if not contiene(t, valor, unidad):
            continue
        cifra = True
        for frase in re.split(r"[;\n]|\.(?=\s|$)", texto):
            dato = normalizar(frase)
            if contiene(dato, valor, unidad) and any(
                f"[{ref}]" in frase and motor(r, paquete, pasos_citados[ref], valor, unidad, dato)
                for ref in pasos_citados
            ):
                return True, True
        for expresion, resultado in ECUACION.findall(t):
            if not re.match(rf"\s*(?:clp\s*|\$\s*)?{valor}(?!\d)", resultado) or not contiene(
                resultado, valor, unidad
            ):
                continue
            try:
                if calcular(expresion) == calcular(formula):
                    return True, True
            except (ValueError, SyntaxError, ZeroDivisionError):
                pass
    return cifra, False
