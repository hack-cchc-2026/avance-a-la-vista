"""Costos directos de una partida en el cierre autorizado, en pesos chilenos."""
import re

DESCRIPCION = (
    " Costos de la partida en el cierre vigente, disponibles sin GRAIL. "
    "Indicadores: presupuesto_clp, ac_clp (costo real incurrido), etc_clp (costo pendiente), "
    "eac_clp (costo final proyectado), desvio_clp (proyectado menos presupuesto). "
    "Cita por separado cada concepto y monto en CLP."
)
ALIAS = {
    "presupuesto": "presupuesto_clp",
    "costo_real": "ac_clp", "costo_incurrido": "ac_clp",
    "costo_pendiente": "etc_clp",
    "costo_final": "eac_clp", "costo_proyectado": "eac_clp", "costo_previsto": "eac_clp",
    "desvio": "desvio_clp", "sobrecosto": "desvio_clp",
}


def campos(presupuesto, real, pendiente):
    final = real + pendiente
    return dict(presupuesto_clp=presupuesto, ac_clp=real, etc_clp=pendiente,
                eac_clp=final, desvio_clp=final-presupuesto)


def concepto(prefijo):
    """La diferencia y el presupuesto pueden aparecer juntos antes de la cifra."""
    if re.search(r"\b(?:desvio|sobrecosto|exceso|diferencia|supera|excede)\b", prefijo):
        return "desvio_clp"
    etiquetas = re.findall(r"\b(presupuesto|real|incurrido|pendiente|final|proyectado|previsto|utilidad|refuerzo)\b",
                           prefijo)
    if not etiquetas:
        return ""
    nombre = etiquetas[-1]
    return ALIAS.get("costo_" + nombre, ALIAS.get(nombre, ""))
