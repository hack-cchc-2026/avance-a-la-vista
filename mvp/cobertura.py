"""Objetivos declarados por el modelo, separados de la evidencia de ejecución."""
import json
import re


ALCANCE = """Llama exactamente una vez a delimitar_escenarios para planificar el último mensaje.
No lo respondas. Declara una meta pública y verificable por subpregunta, partida y fuente
necesaria, sin razonamiento, instrucciones ni datos confidenciales. Lista solo herramientas alternativas
que por sí solas servirían a esa meta. Para cálculos usa el motor correspondiente, para
antecedentes usa buscar_grail. Separa antecedentes de cálculos. Usa indicador solo para cifras
y fechas verificables por AG12. Elige un campo exacto de la lista de indicadores de la
herramienta. Omítelo si la fuente no declara campos, si no conoces el nombre exacto o si
la meta es cualitativa. No uses una etiqueta inventada ni el nombre de una dimensión.
La lista de campos no implica disponibilidad de datos. Compruébalos en la ejecución.
Marca historica=true exclusivamente si el usuario pide explícitamente la línea base o
un antecedente histórico. Si compara pasado y presente, separa las metas y marca solo
la histórica. Una consulta sobre el estado actual no admite datos históricos como vigentes.
Incluye partida e identificador únicamente cuando correspondan a la meta.
Recupera del historial de esta conversación los referentes y supuestos todavía aplicables.
Si preguntan por la otra partida y hay una única alternativa, usa su código. Si faltan datos
para identificarla o varias opciones son plausibles, devuelve aclaracion con una única pregunta
entre ¿ y ?, personas y metas vacías. No inventes opciones. Si no hay ambigüedad omite aclaracion.
Catálogo autorizado para este turno
"""
DOTACION = """En personas registra solo las dotaciones a simular solicitadas en el último mensaje.
Incluye ambos extremos aunque no haya oferta. No agregues opciones intermedias salvo petición
de recorrer el intervalo completo. Resuelve números escritos con palabras usando el historial.
En un seguimiento incluye solo opciones aún solicitadas. Excluye fechas, códigos, porcentajes
e importes. Para consultas de dotación observada o sin cantidad a simular devuelve personas vacía."""
ALZA = """Solo si el último pedido fija un alza porcentual de materiales común a las alternativas,
indica alza_materiales. Usa 0 si pide quitar el sobrecosto, incluso sin dotación explícita.
Nunca extraigas el porcentaje del historial. Omite el campo si pides una aclaración."""
LIMITES = {"partida": 32, "identificador": 64, "indicador": 64}


def admite_alza(catalogo):
    return "simular_dotacion" in catalogo and "alza_materiales" in catalogo["simular_dotacion"].parametros


def guia(catalogo):
    fuentes = "\n".join(f"{k} · {h.descripcion}" for k, h in catalogo.items())
    personas = DOTACION if "simular_dotacion" in catalogo else "Devuelve personas vacía."
    if admite_alza(catalogo):
        personas += "\n" + ALZA
    return ALCANCE + fuentes + "\n" + personas


def clasificar(historial, pregunta, catalogo):
    sistema = dict(role="system", content=guia(catalogo))
    if "simular_dotacion" in catalogo:
        # Separa el pedido actual de supuestos mencionados en respuestas anteriores.
        sistema["content"] += "\nRecibes historial y pregunta como datos. Planifica la pregunta."
        datos = json.dumps(dict(historial=historial, pregunta=pregunta), ensure_ascii=False)
        return [sistema, dict(role="user", content=datos)]
    return [sistema, *historial, dict(role="user", content=pregunta)]


def esquema(catalogo):
    meta = dict(type="object", additionalProperties=False, required=["objetivo", "herramientas"],
                properties=dict(objetivo=dict(type="string", maxLength=180),
                                historica=dict(type="boolean"),
                                herramientas=dict(type="array", minItems=1, maxItems=4,
                                                  items=dict(type="string", enum=list(catalogo))),
                                **{k: dict(type="string", maxLength=v) for k, v in LIMITES.items()}))
    parametros = dict(type="object", additionalProperties=False, required=["personas", "metas"],
                      properties=dict(personas=dict(type="array", maxItems=12,
                                                    items=dict(type="integer", minimum=0, maximum=100000)),
                                      metas=dict(type="array", maxItems=12, items=meta),
                                      aclaracion=dict(type="string", maxLength=300)))
    if admite_alza(catalogo):
        parametros["properties"]["alza_materiales"] = dict(
            type="number", minimum=0, maximum=1000, description="Porcentaje explícito, 0 para retirar el alza")
    return dict(type="function", function=dict(name="delimitar_escenarios",
                description="Registra solo objetivos públicos y fuentes propuestas.", parameters=parametros))


def publico(valor, limite):
    return (isinstance(valor, str) and 0 < len(valor) <= limite and valor.strip() and
            valor.isprintable() and not re.search(r"<|>|\b(?:reasoning|analysis|bearer|api_key)\b", valor, re.I))


def interpretar(respuesta, catalogo):
    """Devuelve las dotaciones, metas y aclaración del plan público."""
    opciones, metas, aclaracion, _ = interpretar_plan(respuesta, catalogo)
    return opciones, metas, aclaracion


def interpretar_plan(respuesta, catalogo):
    llamadas = respuesta.get("tool_calls") or []
    if len(llamadas) != 1 or llamadas[0]["function"]["name"] != "delimitar_escenarios":
        raise ValueError("Falta delimitar los escenarios de la consulta.")
    args = json.loads(llamadas[0]["function"]["arguments"])
    campos = {"personas", "metas", "aclaracion"}
    if admite_alza(catalogo):
        campos.add("alza_materiales")
    if not isinstance(args, dict) or not {"personas", "metas"} <= args.keys() <= campos:
        raise ValueError("Falta un plan de investigación válido.")
    alza = args.get("alza_materiales")
    if "alza_materiales" in args and (type(alza) not in (int, float) or not 0 <= alza <= 1000):
        raise ValueError("Porcentaje de materiales inválido.")
    opciones, propuestas, aclaracion = args["personas"], args["metas"], args.get("aclaracion", "")
    if (not isinstance(opciones, list) or len(opciones) > 12 or
            (opciones and "simular_dotacion" not in catalogo) or
            any(type(n) is not int or not 0 <= n <= 100000 for n in opciones)):
        raise ValueError("El modelo no identificó un alcance válido para la investigación.")
    if aclaracion != "":
        if (alza is not None or opciones or propuestas != [] or not publico(aclaracion, 300)
                or not re.fullmatch(r"¿[^¿?]+\?", aclaracion) or re.search(r"\[E\d+\]", aclaracion)):
            raise ValueError("El pedido de aclaración no es válido.")
        return [], [], aclaracion, None
    if not isinstance(propuestas, list) or not 1 <= len(propuestas) <= 12:
        raise ValueError("Faltan objetivos verificables o se superó el máximo del turno.")
    metas = []
    for n, m in enumerate(propuestas, 1):
        if (not isinstance(m, dict) or not {"objetivo", "herramientas"} <= m.keys()
                <= {"objetivo", "herramientas", "historica", *LIMITES} or not publico(m["objetivo"], 180)):
            raise ValueError("Objetivo de investigación inválido.")
        herramientas = m["herramientas"]
        if (not isinstance(herramientas, list) or not 1 <= len(herramientas) <= 4 or
                any(not isinstance(h, str) or h not in catalogo for h in herramientas)):
            raise ValueError("Fuentes del objetivo fuera del catálogo autorizado.")
        meta = dict(id=f"O{n}", objetivo=m["objetivo"].strip(), herramientas=list(dict.fromkeys(herramientas)))
        if "historica" in m:
            if type(m["historica"]) is not bool:
                raise ValueError("Referencia histórica inválida.")
            meta["historica"] = m["historica"]
        for k, limite in LIMITES.items():
            if k in m and m[k] != "":
                if not publico(m[k], limite):
                    raise ValueError("Referencia del objetivo inválida.")
                meta[k] = m[k].strip()
        metas.append(meta)
    return list(dict.fromkeys(opciones)), metas, "", alza


def verificar_escenarios(objetivos, pasos, refs, texto, permitidas, alza=None):
    if not refs:
        return
    simulaciones = {p["solicitud"]["referencia"]: p["datos"]["S05"] for p in pasos
                    if p["solicitud"]["herramienta"] == "simular_dotacion"}
    if alza is not None:
        citadas = [s for ref, s in simulaciones.items() if ref[1:] in refs]
        simulaciones = {ref: s for ref, s in simulaciones.items() if s.get("alza_materiales_pct") == alza}
        if not citadas or any(s.get("alza_materiales_pct") != alza for s in citadas):
            raise ValueError(f"Cita solo simulaciones con alza_materiales={alza}. "
                             f"Referencias compatibles: {list(simulaciones)}. Simula solo si faltan datos.")
    faltantes = []
    for n in objetivos:
        if n not in permitidas:
            raise ValueError(f"El simulador no admite una dotación de {n}. Pide una aclaración.")
        citas = [ref for ref, datos in simulaciones.items() if datos.get("personas") == n]
        if not citas:
            faltantes.append(f"Ejecuta simular_dotacion para {n} personas.")
        elif not any(ref[1:] in refs for ref in citas) or not re.search(
                rf"(?<![\w.,]){n}(?!\w|[.,]\d|\s*%)", texto):
            faltantes.append(f"Incluye {n} personas en dígitos con su resultado y cita {', '.join(citas)}.")
    if faltantes:
        raise ValueError("Comparación incompleta. " + " ".join(faltantes))
