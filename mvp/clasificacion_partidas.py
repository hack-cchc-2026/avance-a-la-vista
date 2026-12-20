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
