"""Objetivos declarados por el modelo, separados de la evidencia de ejecución."""
import json
import re

import alcance_obra
import contrato_escenario
import dialogo_obra
import frente_demo
import resguardo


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
DOTACION = """Si el usuario responde a tu aclaración, completa el encargo pendiente con su respuesta.
Recupera las alternativas y medidas de la pregunta original. La aclaración no es evidencia.
En personas registra solo las dotaciones a simular solicitadas en el encargo vigente.
Incluye ambos extremos aunque no haya oferta. No agregues opciones intermedias salvo petición
de recorrer el intervalo completo. Resuelve números escritos con palabras usando el historial.
En un seguimiento incluye solo opciones aún solicitadas. Excluye fechas, códigos, porcentajes
e importes. Para consultas de dotación observada o sin cantidad a simular devuelve personas vacía."""
LIMITES = {"partida": 32, "identificador": 64, "indicador": 64}


def comparacion_abierta(catalogo):
    """Una comparación sin opciones explícitas abarca todas las dotaciones cotizadas."""
    h = catalogo.get("simular_dotacion")
    admitidas = h.parametros["personas"].get("enum", []) if h else []
    opciones = [n for n in frente_demo.DOTACIONES if n in admitidas]
    if len(opciones) < 2:
        return ""
    lista = ", ".join(map(str, opciones))
    return (
        "\nSi el usuario pide comparar escenarios, cuadrillas, dotaciones o alternativas sin decir cuáles, "
        f"no hay ambigüedad. Se comparan todas las dotaciones cotizadas ({lista} personas) en utilidad y entrega "
        "de la obra, con una meta por indicador. No pidas aclaración ni agregues condiciones de turnos anteriores.")


class SinObjetivos(ValueError):
    """Borrador vacío que el planificador puede rehacer sin ampliar el catálogo."""


def guia(catalogo):
    fuentes = "\n".join(f"{k} · {h.descripcion}" for k, h in catalogo.items())
    personas = (DOTACION + comparacion_abierta(catalogo) if "simular_dotacion" in catalogo
                else "Devuelve personas vacía.")
    if contrato_escenario.habilitado(catalogo):
        personas += "\n" + contrato_escenario.GUIA
    if "simular_programa" in catalogo:
        personas += "\n" + alcance_obra.GUIA
    if "memoria_partida" in catalogo:
        personas += "\n" + dialogo_obra.GUIA
    if "evaluar_promesa" in catalogo:
        if "partida" in catalogo["evaluar_promesa"].parametros:
            personas += (
                "\nPara contrastar una promesa de término de partida usa evaluar_promesa con indicador "
                "fin y la partida. La fecha indicada es una hipótesis del usuario. Si además se pregunta "
                "por la entrega de la obra, usa otra meta con indicador entrega.")
        personas += (
            "\nPara evaluar la credibilidad de una promesa de entrega, riesgos y requisitos para aprobar, "
            "usa evaluar_promesa para todas esas metas. Es la fuente del estado vigente, incluidas las "
            "confirmaciones y restricciones. La fecha del usuario es la hipótesis a contrastar. Usa "
            "indicador entrega para la proyección y omite indicador en metas cualitativas. "
            "Solo busca documentos si se pide verificar un acta o su autoría.")
    return ALCANCE + fuentes + "\n" + personas


def esquema(catalogo):
    meta = dict(type="object", additionalProperties=False, required=["objetivo", "herramientas"],
                properties=dict(objetivo=dict(type="string", maxLength=180),
                                historica=dict(type="boolean"),
                                herramientas=dict(type="array", minItems=1, maxItems=4,
                                                  items=dict(type="string", enum=list(catalogo))),
                                **{k: dict(type="string", maxLength=v) for k, v in LIMITES.items()}))
    if "simular_programa" in catalogo:
        meta["properties"].update({k: dict(type="string", maxLength=v) for k,v in alcance_obra.CAMPOS.items()})
        meta["properties"]["programa"] = alcance_obra.PROGRAMA
    if "memoria_partida" in catalogo:
        meta["properties"]["referente"] = dict(type="string", maxLength=64)
    parametros = dict(type="object", additionalProperties=False, required=["personas", "metas"],
                      properties=dict(personas=dict(type="array", maxItems=12,
                                                    items=dict(type="integer", minimum=0, maximum=100000)),
                                      metas=dict(type="array", maxItems=12, items=meta),
                                      aclaracion=dict(type="string", maxLength=300)))
    if contrato_escenario.habilitado(catalogo):
        parametros["properties"].update(contrato_escenario.ESQUEMA)
    return dict(type="function", function=dict(name="delimitar_escenarios",
                description="Registra solo objetivos públicos y fuentes propuestas.", parameters=parametros))


def publico(valor, limite):
    return (isinstance(valor, str) and 0 < len(valor) <= limite and valor.strip() and
            valor.isprintable() and not resguardo.reservado(valor) and not re.search(r"<|>|\b(?:reasoning|analysis|bearer|api_key)\b", valor, re.I))


def aclaracion_valida(texto):
    return bool(publico(texto, 300) and re.fullmatch(r"¿[^¿?]+\?", texto) and not re.search(r"\[E\d+\]", texto))


def sanear(respuesta):
    """Quitar defectos de forma del plan sin agregar metas, fuentes ni permisos."""
    try:
        llamada, = respuesta.get("tool_calls") or []
        args = json.loads(llamada["function"]["arguments"])
        metas = args["metas"]
        if llamada["function"]["name"] != "delimitar_escenarios" or not isinstance(metas, list):
            return respuesta
    except (ValueError, KeyError, TypeError):
        return respuesta
    limpio = {k: v for k, v in args.items() if v is not None}
    if metas:
        limpio.pop("aclaracion", None)  # Con metas verificables, la pregunta al usuario es accesoria.
    if isinstance(limpio.get("supuestos"), list):
        limpio["supuestos"] = [f for f in ({k: v for k, v in fila.items() if v is not None}
                                           if isinstance(fila, dict) else fila for fila in limpio["supuestos"]) if f != {}]
    limpio["metas"] = []
    for meta in metas:
        if isinstance(meta, dict):
            meta = {k: v for k, v in meta.items() if v is not None}
            if isinstance(meta.get("objetivo"), str):
                meta["objetivo"] = " ".join(meta["objetivo"].split())[:180]
        limpio["metas"].append(meta)
    if limpio == args:
        return respuesta
    funcion = dict(llamada["function"], arguments=json.dumps(limpio, ensure_ascii=False))
    return dict(respuesta, tool_calls=[dict(llamada, function=funcion)])


def interpretar(respuesta, catalogo):
    llamadas = respuesta.get("tool_calls") or []
    if len(llamadas) != 1 or llamadas[0]["function"]["name"] != "delimitar_escenarios":
        raise ValueError("Falta delimitar los escenarios de la consulta.")
    args = json.loads(llamadas[0]["function"]["arguments"])
    resguardo.exigir_publico(args)
    campos = {"personas", "metas", "aclaracion"}
    if contrato_escenario.habilitado(catalogo):
        campos.update(contrato_escenario.ESQUEMA)
    if not isinstance(args, dict) or not {"personas", "metas"} <= args.keys() <= campos:
        raise ValueError("Falta un plan de investigación válido.")
    opciones, propuestas, aclaracion = args["personas"], args["metas"], args.get("aclaracion", "")
    if (not isinstance(opciones, list) or len(opciones) > 12 or
            (opciones and "simular_dotacion" not in catalogo) or
            any(type(n) is not int or not 0 <= n <= 100000 for n in opciones)):
        raise ValueError("El modelo no identificó un alcance válido para la investigación.")
    contrato_escenario.validar(args)
    if aclaracion != "":
        if opciones or propuestas != [] or not aclaracion_valida(aclaracion):
            raise ValueError("El pedido de aclaración no es válido.")
        return [], [], aclaracion
    if propuestas == []:
        raise SinObjetivos("La consulta requiere al menos un objetivo verificable.")
    if not isinstance(propuestas, list) or not 1 <= len(propuestas) <= 12:
        raise ValueError("Faltan objetivos verificables o se superó el máximo del turno.")
    metas = []
    limites = dict(LIMITES)
    campos_meta = {"objetivo", "herramientas", "historica", *limites}
    if "simular_programa" in catalogo:
        limites.update(alcance_obra.CAMPOS)
        campos_meta.update({"programa", *alcance_obra.CAMPOS})
    if "memoria_partida" in catalogo:
        limites["referente"] = 64
        campos_meta.add("referente")
    for n, m in enumerate(propuestas, 1):
        if (not isinstance(m, dict) or not {"objetivo", "herramientas"} <= m.keys()
                <= campos_meta or not publico(m["objetivo"], 180)):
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
        if "programa" in m:
            if not alcance_obra.sintaxis(m["programa"], publico):
                raise SinObjetivos("Supuestos del programa inválidos.")
            meta["programa"] = m["programa"]
        for k, limite in limites.items():
            if k in m and m[k] != "":
                if not publico(m[k], limite):
                    raise ValueError("Referencia del objetivo inválida.")
                meta[k] = m[k].strip()
        metas.append(meta)
    return list(dict.fromkeys(opciones)), metas, ""


def verificar_escenarios(objetivos, pasos, refs, texto, permitidas):
    if not objetivos or not refs:
        return
    faltantes = []
    for n in objetivos:
        if n not in permitidas:
            raise ValueError(f"El simulador no admite una dotación de {n}. Pide una aclaración.")
        citas = [p["solicitud"]["referencia"] for p in pasos
                 if p["solicitud"]["herramienta"] == "simular_dotacion"
                 and p["datos"]["S05"].get("personas") == n]
        if not citas:
            faltantes.append(f"Ejecuta simular_dotacion para {n} personas.")
        elif not any(ref[1:] in refs for ref in citas) or not re.search(
                rf"(?<![\w.,]){n}(?!\w|[.,]\d|\s*%)", texto):
            faltantes.append(f"Incluye {n} personas en dígitos con su resultado y cita {', '.join(citas)}.")
    if faltantes:
        raise ValueError("Comparación incompleta. " + " ".join(faltantes))
