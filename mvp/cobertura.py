"""Objetivos declarados por el modelo, separados de la evidencia de ejecución."""
import json
import re


ALCANCE = """Llama una vez a delimitar_escenarios para registrar las dotaciones pedidas en
el último mensaje. Al comparar dos cantidades registra ambos extremos sin inventar
opciones intermedias, salvo que el usuario pida recorrer el intervalo completo.
Conserva las cantidades solicitadas aunque no haya oferta. Resuelve
referencias y números escritos con palabras usando el historial. En un seguimiento
incluye solo opciones aún solicitadas. Excluye fechas, códigos, porcentajes e importes.
Si no hay una cantidad concreta de personas, usa una lista vacía. No respondas al usuario."""

HERRAMIENTA = dict(type="function", function=dict(
    name="delimitar_escenarios", description="Registra las dotaciones que debe cubrir la investigación.",
    parameters=dict(type="object", additionalProperties=False, required=["personas"],
                    properties=dict(personas=dict(type="array",maxItems=12,
                        items=dict(type="integer",minimum=0,maximum=100000))))))


def interpretar(respuesta):
    llamadas = respuesta.get("tool_calls") or []
    if len(llamadas) != 1 or llamadas[0]["function"]["name"] != "delimitar_escenarios":
        raise ValueError("Falta delimitar los escenarios de la consulta.")
    argumentos = json.loads(llamadas[0]["function"]["arguments"])
    opciones = argumentos.get("personas") if isinstance(argumentos,dict) and set(argumentos)=={"personas"} else None
    if (not isinstance(opciones, list) or len(opciones) > 12 or
            any(type(n) is not int or not 0 <= n <= 100000 for n in opciones)):
        raise ValueError("El modelo no identificó un alcance válido para la investigación.")
    return list(dict.fromkeys(opciones))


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
