"""Llevar a ISO las fechas que el agente escribe en español antes de verificarlas.

El formato no es un error de contenido. Una fecha que no está en las fuentes citadas sí lo es.
"""
import re

MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
_MES = "|".join(MESES) + "|" + "|".join(rf"{m[:3]}\b\.?" for m in MESES)
_FECHA = re.compile(rf"\b(\d{{1,2}})(?: de)? ({_MES})(?!\w)(?:(?: del?)? (\d{{4}}))?", re.I)
_ISO = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def normalizar(texto, origen):
    """`origen` reúne las fuentes del turno. Sin año, solo se acepta una coincidencia única."""
    fuentes, literal = set(_ISO.findall(origen)), origen.lower()

    def cambiar(m):
        mes = next(i for i, n in enumerate(MESES, 1) if n.startswith(m[2].lower()[:3]))
        dia = f"-{mes:02d}-{int(m[1]):02d}"
        posibles = {f for f in fuentes if f.endswith(dia) and (not m[3] or f.startswith(m[3]))}
        if len(posibles) == 1:
            return posibles.pop()
        if m[0].lower() in literal:
            return m[0]
        if posibles:
            raise ValueError(f"La fecha «{m[0]}» coincide con varios años en las fuentes. Indica el año.")
        raise ValueError(f"La fecha «{m[0]}» no aparece en las fuentes consultadas. Usa la fecha de la fuente u omítela.")

    return _FECHA.sub(cambiar, texto)
