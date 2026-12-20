"""Separar lo que el agente opina de lo que afirma con datos.

Los hechos llevan cita y se comprueban. La lectura es criterio del agente y se muestra rotulada.
Una frase con cifras, fechas o estados solo se conserva si esos datos se comprueban con una fuente del turno.
"""
import re

import afirmaciones

ROTULO = "Lectura del agente:"
GUIA = f"""
Responde primero lo que se pregunta. Abre con una línea «{ROTULO}» de una a tres frases: qué priorizarías,
por qué y qué harías después, relacionando los resultados entre sí. Si preguntan si algo es creíble, empieza por
«No es creíble» o «Es creíble» y la razón principal. Es tu criterio: escríbela sin citas, con un dato por frase como máximo
y solo si figura en los resultados. No digas que algo está aprobado. Nombra las partidas por su nombre. Si la evidencia no alcanza
para opinar, dilo. Después entrega los hechos que la sostienen, cada uno con su cita."""
_LINEA = re.compile(rf"^[ \t*_-]*{re.escape(ROTULO[:-1])}[*_]*:[*_]*[ \t]*(.+?)(?=\n|$)", re.I | re.M)
_PROHIBIDO = re.compile(r"\d|\[E|%|\$")


def separar(texto, contradice=None, comprobar=None):
    """Devuelve los hechos por verificar y la lectura admisible, o una cadena vacía.

    `contradice` reconoce frases que niegan un resultado del motor. `comprobar` devuelve la frase
    con sus datos verificados, o None si alguna fuente del turno no la respalda.
    """
    if not isinstance(texto, str) or not (m := _LINEA.search(texto)):
        return texto, ""
    hechos = re.sub(r"\n{3,}", "\n\n", texto[:m.start()] + texto[m.end():]).strip()
    lectura = " ".join(m[1].split())
    # Retirar solo la frase que se presente como un dato.
    frases = []
    for f in re.split(r"(?<=[.!?])\s+", lectura):
        if not f or "[E" in f or (contradice and contradice.search(f)):
            continue
        if _PROHIBIDO.search(f) or afirmaciones.ESTADO.search(afirmaciones.normalizar(f)):
            f = comprobar(f) if comprobar else None
        if f:
            frases.append(f)
    return hechos, " ".join(frases)[:600]


def unir(hechos, lectura):
    return f"{ROTULO} {lectura}\n\n{hechos}" if lectura else hechos
