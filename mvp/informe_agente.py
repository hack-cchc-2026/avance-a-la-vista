"""Investigación de fuentes acotadas y ya autorizadas por cada aplicación."""
import harness
from obras import exigir


def analizar(pregunta, fuentes, revisar, *, proveedor="deepseek"):
    exigir(fuentes, "No hay datos disponibles para investigar.")
    herramienta = harness.Herramienta(
        "Lee una fuente del informe. Puedes pedir varias en paralelo para contrastarlas.",
        dict(clave=dict(type="string",enum=list(fuentes))), ("clave",),
        lambda clave: dict(clave=clave,**fuentes[clave]), "INFORME")
    instruccion = ("Las fuentes disponibles corresponden a esta investigación. Solicita las que "
                   "necesites en paralelo en la primera ronda. Redacta un informe breve con los datos "
                   "obtenidos aunque ya no haya herramientas activas. Cita primero la fuente que priorizas y explica "
                   "la decisión y sus límites. Diferencia indicios de causas comprobadas. " + pregunta)
    eventos = harness.investigar(instruccion,[],{"consultar_evidencia":herramienta},revisar,
                                 rondas=3,max_acciones=16,proveedor=proveedor)
    r = next(e for e in eventos if e["tipo"]=="resultado")
    exigir(not r["aclaracion"],"El agente no obtuvo evidencia suficiente para el informe.")
    traza = {p["solicitud"]["referencia"]:p["datos"]["INFORME"] for p in r["pasos"]}
    orden = [traza[ref]["clave"] for ref in r["referencias"]]
    return dict(texto=r["texto"],orden=orden,evidencias=traza,llamadas=r["llamadas"])
