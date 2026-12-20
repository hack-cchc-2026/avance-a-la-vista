"""Separar lo que el agente opina de lo que afirma con datos.

Los hechos llevan cita y se comprueban. La lectura es criterio del agente: se muestra rotulada
y no puede contener cifras, fechas, citas ni estados que parezcan un dato comprobado.
"""
import re

import afirmaciones

ROTULO = "Lectura del agente:"
GUIA = f"""
Responde primero lo que se pregunta. Abre con una línea «{ROTULO}» de una a tres frases: qué priorizarías,
por qué y qué harías después, relacionando los resultados entre sí. Es tu criterio, no un dato: escríbela sin cifras,
fechas, citas ni estados como aprobado o confirmado. Nombra las partidas por su nombre. Si la evidencia no alcanza
para opinar, dilo. Después entrega los hechos que la sostienen, cada uno con su cita."""
_LINEA = re.compile(rf"^[ \t*_-]*{re.escape(ROTULO[:-1])}[*_]*:[*_]*[ \t]*(.+?)(?=\n|$)", re.I | re.M)
_PROHIBIDO = re.compile(r"\d|\[E|%|\$")


def separar(texto, contradice=None):
    """Devuelve los hechos por verificar y la lectura admisible, o una cadena vacía.

    `contradice` reconoce frases que niegan un resultado del motor.
    """
    if not isinstance(texto, str) or not (m := _LINEA.search(texto)):
        return texto, ""
    hechos = re.sub(r"\n{3,}", "\n\n", texto[:m.start()] + texto[m.end():]).strip()
    lectura = " ".join(m[1].split())
    # Retirar solo la frase que se presente como un dato.
    frases = [f for f in re.split(r"(?<=[.!?])\s+", lectura)
              if f and not _PROHIBIDO.search(f) and not (contradice and contradice.search(f)) and not afirmaciones.ESTADO.search(afirmaciones.normalizar(f))]
    return hechos, " ".join(frases)[:600]


def unir(hechos, lectura):
    return f"{ROTULO} {lectura}\n\n{hechos}" if lectura else hechos
