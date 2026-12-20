"""Investigación de fuentes acotadas y ya autorizadas por cada aplicación."""
import harness
from obras import exigir


def analizar(pregunta, fuentes, revisar, *, proveedor="deepseek", grail=None):
    exigir(fuentes, "No hay datos disponibles para investigar.")
    herramienta = harness.Herramienta(
        "Lee una fuente del informe. Puedes pedir varias en paralelo para contrastarlas.",
        dict(clave=dict(type="string",enum=list(fuentes))), ("clave",),
        lambda clave: dict(clave=clave,**fuentes[clave]), "INFORME")
    instruccion = ("Las fuentes disponibles corresponden a esta investigación. Solicita las que "
                   "necesites en paralelo en la primera ronda. Redacta un informe breve con los datos "
                   "obtenidos aunque ya no haya herramientas activas. Cita primero la fuente que priorizas y explica "
                   "la decisión y sus límites. Diferencia indicios de causas comprobadas. " + pregunta)
    catalogo = {"consultar_evidencia": herramienta}
    if grail:
        catalogo["buscar_grail"] = grail
        instruccion += (" Cita al menos una fuente de consultar_evidencia para elegir la prioridad. "
                        "Puedes contrastarla con buscar_grail y citar por separado los antecedentes.")
    eventos = harness.investigar(instruccion,[],catalogo,revisar,
                                 rondas=3,max_acciones=16,proveedor=proveedor)
    r = next(e for e in eventos if e["tipo"]=="resultado")
    exigir(not r["aclaracion"],"El agente no obtuvo evidencia suficiente para el informe.")
    traza = {}
    prioridades = {}
    for paso in r["pasos"]:
        ref = paso["solicitud"]["referencia"]
        if "INFORME" in paso["datos"]:
            traza[ref] = paso["datos"]["INFORME"]
            prioridades[ref] = traza[ref]["clave"]
        else:
            datos = paso["datos"]["GRAIL"]
            traza[ref] = dict(clave=datos.get("clave","GRAIL"), grail=datos)
    orden = [prioridades[ref] for ref in r["referencias"] if ref in prioridades]
    exigir(orden, "El informe debe citar una fuente de prioridad.")
    return dict(texto=r["texto"],orden=orden,evidencias=traza,llamadas=r["llamadas"])
