"""Programación de la red y proyección económica en días corridos."""
from datetime import date, timedelta


DIA = timedelta(days=1)
fecha = date.fromisoformat


def programar(orden, predecesoras, sucesoras, hito, plazos):
    """CPM fin-inicio. Los plazos son pares de inicio mínimo y días de actividad."""
    orden = tuple(orden)
    inicio, fin, duracion, tardio, origen = {}, {}, {}, {}, {}
    for p in orden:
        minimo, dias = plazos[p]
        duracion[p] = max(1, dias)
        primera = max(predecesoras[p], key=fin.get, default=None)
        inicio[p] = minimo
        if primera is not None and fin[primera] + DIA >= minimo:
            inicio[p] = fin[primera] + DIA
            origen[p] = primera
        fin[p] = inicio[p] + (duracion[p] - 1) * DIA
    for p in reversed(orden):
        limite = min((tardio[b] - DIA for b in sucesoras[p]), default=fin[hito])
        tardio[p] = limite - (duracion[p] - 1) * DIA
    holgura = {p: (tardio[p] - inicio[p]).days for p in orden}
    cadena = [hito]
    while cadena[-1] in origen:
        cadena.append(origen[cadena[-1]])
    return inicio, fin, holgura, duracion, list(reversed(cadena))


def proyectar(programa, *, partida, hito, objetivo, venta, presupuesto, costo_base, costo_dia, refuerzo):
    """Calcula la extensión sobre la entrega de la obra, no sobre el fin de la partida."""
    inicio, fin, _, duracion, cadena = programa
    entrega = fin[hito]
    atraso = max(0, (entrega - objetivo).days)
    extension = costo_dia * atraso
    extra = refuerzo + extension
    costo = costo_base + extra
    utilidad = venta - costo
    base_utilidad = venta - presupuesto
    return dict(
        fin=str(fin[partida]), entrega=str(entrega), atraso=atraso, refuerzo=refuerzo,
        extension=extension, extra=extra, costo=costo, utilidad=utilidad,
        margen=round(100 * utilidad / venta, 4) if venta else None,
        conservada=round(100 * utilidad / base_utilidad, 3) if base_utilidad else None,
        ruta=[dict(id=p, desde=str(inicio[p]), hasta=str(fin[p]), dias=duracion[p]) for p in cadena],
    )


# El panel y los consumidores de la API anterior acceden a los datos del cierre por
# nombre. Cargarlos solo aquí permite usar programar y proyectar sin instalar la demo.
def __getattr__(nombre):
    if nombre in {
        "db", "CUT", "OBRA", "NOMBRES", "META", "BASE_COST", "VENTA", "PRES", "DIA_COST", "GG",
        "base", "costos", "prev_date", "prev_cost", "EXTRA", "PRED", "SUCC", "ORDEN",
        "TERMINADAS", "HH", "APU", "PLACA", "PLACA_CONS", "PLACA_APU", "FALTA",
    }:
        import reglas_demo
        return getattr(reglas_demo, nombre)
    raise AttributeError(nombre)


def inicial():
    import reglas_demo
    return reglas_demo.inicial()


def items(state):
    import reglas_demo
    return {k: {**v, **state["cambios"].get(k, {})} for k, v in reglas_demo.base.items()}


def red(filas, n, hh):
    import reglas_demo as demo
    return programar(demo.ORDEN, demo.PRED, demo.SUCC, demo.HITO, demo.plazos(filas, n, hh))


def escenario(opt, filas, hh, eac):
    import reglas_demo as demo
    n = demo.dotacion(opt)
    programa = red(filas, n, hh)
    fila = filas[demo.PARTIDA]
    dias = programa[3][demo.PARTIDA] if fila["avance"] < fila["total"] else 0
    meta, previsto = demo.control(fila, n, hh)
    resultado = proyectar(
        programa, partida=demo.PARTIDA, hito=demo.HITO, objetivo=demo.META, venta=demo.VENTA,
        presupuesto=demo.PRES, costo_base=eac, costo_dia=demo.DIA_COST, refuerzo=demo.refuerzo(opt, dias),
    )
    ruta = resultado.pop("ruta")  # Conserva el orden del JSON original.
    return dict(id=opt["accion_id"], personas=n, dias=dias, **resultado,
                meta=meta, previsto=previsto, ruta=ruta), programa[:4]


def calcular(state):
    import frente_demo
    import reglas_demo as demo
    filas = items(state)
    ac = sum(r["ac"] for r in filas.values())
    etc = sum(r["etc"] for r in filas.values())
    pv = sum(r["pu"] * r["plan"] for r in filas.values())
    ev = sum(r["pu"] * r["avance"] for r in filas.values())
    eac = ac + etc + demo.GG
    opciones = (escenario(opt, filas, state["horas"], eac) for opt in demo.db.ofertas)
    escenarios, seleccionada, programa, optima = demo.seleccionar(opciones, state["personas"])
    ini, fin, holg, dur = programa
    for p, r in filas.items():
        r.update(
            ev=r["avance"] * r["pu"], pv=r["plan"] * r["pu"], cv=r["avance"] * r["pu"] - r["ac"],
            sv=(r["avance"] - r["plan"]) * r["pu"], pres=r["total"] * r["pu"], eac=r["etc"] + r["ac"],
            proyectado=str(fin[p]), desde=str(ini[p]), holgura=holg[p],
            duracion=dur[p] if r["total"] > r["avance"] else 0,
            critica=holg[p] == 0 and r["total"] > r["avance"],
            predecesoras=demo.PRED[p], sucesoras=demo.SUCC[p], modificado=p in state["cambios"],
        )
        r["desvio"] = r["eac"] - r["pres"]
    curva = [dict(r) for r in demo.BASE_COST["curva_s"]]
    next(r for r in curva if r["fecha"] == str(demo.CUT)).update(ev_clp=ev, ac_clp=ac)
    return dict(
        **seleccionada, pv=pv, ev=ev, ac=ac, etc=etc, gg=demo.GG, cv=ev-ac, sv=ev-pv,
        spi=round(ev / pv, 4) if pv else None, cpi=round(ev / ac, 4) if ac else None,
        venta=demo.VENTA, presupuesto=demo.PRES, base=eac, utilidad_inicial=demo.VENTA-demo.PRES,
        nombres=demo.NOMBRES, frente=demo.PARTIDA, dotaciones=list(frente_demo.DOTACIONES),
        control=str(frente_demo.CONTROL), obra=demo.OBRA, corte=str(demo.CUT), objetivo=str(demo.META),
        partidas=list(filas.values()), escenarios=escenarios, curva=curva,
        criticas=[p for p, r in filas.items() if r["critica"]], optima=optima,
        **demo.respaldo(state, filas[demo.PARTIDA], seleccionada["atraso"]),
    )


def resumen(v):
    return {k:v[k] for k in ['utilidad','costo','margen','entrega','atraso','ev','ac','etc','cv','sv','criticas','id','meta','optima','refuerzo','extension']}

def delta(antes,despues):
    return dict(antes=resumen(antes),despues=resumen(despues),
        directo=despues['base']-antes['base'],
        refuerzo=despues['refuerzo']-antes['refuerzo'],
        extension=despues['extension']-antes['extension'],
        utilidad=despues['utilidad']-antes['utilidad'],
        dias=(fecha(despues['entrega'])-fecha(antes['entrega'])).days)
