"""Clasificación determinista de partidas del cierre autorizado."""
from harness import Herramienta


def ranking(filas, corte, fuente, *, zonas=False):
    parametros = dict(indicador=dict(type="string", enum=["desvio_clp", "etc_clp", "holgura"]),
                      limite=dict(type="integer", minimum=1, maximum=20))
    if zonas:
        parametros["zona"] = dict(type="string", maxLength=40)

    def calcular(indicador, limite=3, zona=None):
        candidatas = [p for p in filas if zona is None or p["zona"] == zona]
        orden = sorted(candidatas, key=lambda p: (-p[indicador], p["partida"]))
        return dict(corte=corte, fuente=fuente, total=len(orden),
                    unidad="días" if indicador == "holgura" else "CLP",
                    partidas=[{"partida": p["partida"], indicador: p[indicador]} for p in orden[:limite]])

    return Herramienta(
        "Clasifica todas las partidas del cierre de mayor a menor. Para el ranking de sobrecostos "
        "usa desvio_clp (costo final proyectado menos presupuesto, solo positivos son sobrecostos). "
        "Otros indicadores: etc_clp (costo pendiente), holgura (días). Desempata por código. "
        "Indica el corte y cita en una línea separada cada partida con código, concepto e importe.",
        parametros, ("indicador",), calcular, "RANK")


def validar_codigos(pregunta, codigos):
    """Solo códigos explícitos de partida. Nunca inferir ausencias desde una página."""
    import re
    solicitados = set(re.findall(r"(?<![\w-])P\d{3,}(?![\w-])", pregunta.upper()))
    return sorted(solicitados.difference(codigos))


def investigar_con_catalogo(investigar, pregunta, historial, catalogo, vigente, ausentes, **opciones):
    if not ausentes:
        yield from investigar(pregunta, historial, catalogo, vigente, **opciones)
        return
    vigente()
    aviso = " ".join(f"{codigo} no existe en esta obra." for codigo in ausentes)
    aviso += " No corresponde atribuirle costos, aumentos de presupuesto ni aprobaciones."
    # El plan y el modelo reciben la ausencia validada antes de buscar otros antecedentes.
    catalogo = dict(verificar_partidas=Herramienta(
        "Validación definitiva del cierre. " + aviso,
        {}, (), lambda: dict(estado="partida_ausente", codigos=ausentes), "CAT"))
    for e in investigar(pregunta, historial, catalogo, vigente, **opciones):
        if e["tipo"] == "resultado":
            vigente()
            e.update(texto=aviso, parcial="partida_ausente", aclaracion=False, referencias=[],
                     cobertura=[], fuentes=[], suficiencia=[dict(id=m["id"], objetivo=m["objetivo"],
                     estado="partida_ausente", detalle=aviso, referencias=[]) for m in e["metas"]])
        yield e
