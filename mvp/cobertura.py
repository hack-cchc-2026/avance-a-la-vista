"""Objetivos declarados por el modelo, separados de la evidencia de ejecución."""
import json
import re


ALCANCE = """Llama una vez a delimitar_escenarios. Recibes historial y pregunta como datos.
Registra las dotaciones pedidas en la pregunta. Al comparar dos cantidades registra ambos extremos
sin inventar opciones intermedias, salvo que el usuario pida recorrer el intervalo completo.
Conserva las cantidades solicitadas aunque no haya oferta. Resuelve referencias y números escritos con palabras usando el historial.
En un seguimiento incluye solo opciones aún solicitadas. Excluye fechas, códigos, porcentajes
e importes de la lista de personas. Sin cantidad concreta, usa una lista vacía.
Solo si el último pedido fija un alza porcentual de materiales común a las alternativas,
indica alza_materiales. Usa 0 si pide quitar el sobrecosto, incluso sin dotación explícita.
Nunca extraigas el porcentaje del historial. No respondas al usuario."""

HERRAMIENTA = dict(type="function", function=dict(
    name="delimitar_escenarios", description="Registra las dotaciones que debe cubrir la investigación.",
    parameters=dict(type="object", additionalProperties=False, required=["personas"],
                    properties=dict(
                        personas=dict(type="array", maxItems=12,
                                      items=dict(type="integer", minimum=0, maximum=100000)),
                        alza_materiales=dict(type="number", minimum=0, maximum=1000,
                                             description="Porcentaje explícito, 0 para retirar el alza")))))


def clasificar(historial: list[dict], pregunta: str) -> list[dict[str, str]]:
    """Aísla la selección de alternativas de las respuestas narrativas anteriores."""
    datos = json.dumps(dict(historial=historial, pregunta=pregunta), ensure_ascii=False)
    return [dict(role="system", content=ALCANCE), dict(role="user", content=datos)]


def interpretar(respuesta: dict) -> tuple[list[int], int | float | None]:
    llamadas = respuesta.get("tool_calls") or []
    if len(llamadas) != 1 or llamadas[0]["function"]["name"] != "delimitar_escenarios":
        raise ValueError("Falta delimitar los escenarios de la consulta.")
    argumentos = json.loads(llamadas[0]["function"]["arguments"])
    if not isinstance(argumentos, dict) or set(argumentos) - {"personas", "alza_materiales"}:
        raise ValueError("Alcance de la consulta inválido.")
    alza = argumentos.get("alza_materiales")
    if "alza_materiales" in argumentos and (type(alza) not in (int, float) or not 0 <= alza <= 1000):
        raise ValueError("Porcentaje de materiales inválido.")
    opciones = argumentos.get("personas")
    if (not isinstance(opciones, list) or len(opciones) > 12 or
            any(type(n) is not int or not 0 <= n <= 100000 for n in opciones)):
        raise ValueError("El modelo no identificó un alcance válido para la investigación.")
    return list(dict.fromkeys(opciones)), alza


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
