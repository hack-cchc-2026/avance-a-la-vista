"""Objetivos declarados por el modelo, separados de la evidencia de ejecución."""
import json
import re


ALCANCE = """Identifica las alternativas de dotación solicitadas en el último mensaje.
Devuelve exclusivamente un array JSON de cantidades enteras de personas, sin Markdown.
Incluye ambos extremos de cada cambio solicitado, aun cuando no estén disponibles.
Resuelve referencias y cantidades escritas con palabras usando el historial. En un
seguimiento incluye solo opciones que el usuario sigue pidiendo. No confundas fechas,
códigos, porcentajes o dinero con cantidades de personas. Si no solicita evaluar una
dotación concreta o falta información, devuelve []. No respondas a la consulta."""


def interpretar(texto):
    try:
        opciones = json.loads(texto)
    except (ValueError, TypeError):
        opciones = None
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
