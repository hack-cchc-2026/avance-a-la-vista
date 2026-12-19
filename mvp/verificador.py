"""Verificación de la memoria proyectada para el cierre activo."""


def comprobar_memoria(panel, memoria):
    """Impide citar una proyección incompleta o de otro ensayo como antecedente válido."""
    v = panel["version"]
    ronda = panel["estado"]["ronda"]
    c = panel["calculo"]
    if memoria["version"] != v or memoria["ensayo"] != ronda:
        return False
    filas = memoria["antecedentes"]
    if memoria["pendientes"]:
        return not filas
    if not filas or filas[0]["version"] != v:
        return False
    if any(filas[0][k] != c[k] for k in ("utilidad", "entrega", "criticas")):
        return False
    anterior = v + 1
    for fila in filas:
        categoria = f"{c['obra']}/ensayo-{ronda}/{c['corte']}/v{fila['version']}"
        if (not 0 < fila["version"] < anterior or not fila["observacion"]
                or fila["categoria"] != categoria or fila["obra"] != c["obra"]
                or fila["corte"] != c["corte"]):
            return False
        anterior = fila["version"]
    return True
