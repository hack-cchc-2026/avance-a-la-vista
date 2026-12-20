"""Una página de evidencias verificadas. La vigencia se decide en el lector, antes de paginar."""
import json

DESDE = dict(type="integer", minimum=0, maximum=999999999,
             description="Para continuar usa siguiente con los mismos filtros. Comienza en cero.")
LIMITE = dict(type="integer", minimum=1, maximum=8, description="Máximo de resultados, de 1 a 8.")


def validar(desde):
    if type(desde) is not int or not 0 <= desde <= DESDE["maximum"]:
        raise ValueError("Posición de GRAIL inválida.")


def pagina(datos, limite, desde=0, presupuesto=21000):
    """Aplicar el límite al orden final, con al menos un candidato extra si hay más datos."""
    filas = datos["evidencias"]
    visibles = []
    for fila in filas[desde:]:
        if len(visibles) == limite:
            datos.update(parcial=True, truncamiento="filas")
            break
        presupuesto -= len(json.dumps(fila, ensure_ascii=False))
        if presupuesto < 0:
            datos.update(parcial=True, truncamiento="caracteres")
            break
        visibles.append(fila)
    return ajustar(datos, visibles, desde)


def ajustar(datos, visibles, desde):
    """Una segunda proyección puede consumir antes su propio presupuesto de caracteres."""
    if datos.get("truncamiento") and visibles:
        datos["siguiente"] = desde + len(visibles)
    elif not visibles:
        # Una fila individual demasiado grande requiere acotar la consulta, no repetir el cursor.
        datos.pop("siguiente", None)
        if datos["estado"] in ("parcial", "verificada"):
            datos["estado"] = "pendiente" if datos.get("pendientes") or datos.get("escribiendo") else "sin_resultados"
    if "fragmentos" in datos:
        datos["fragmentos"] = len(visibles)
    return dict(datos, evidencias=visibles)
