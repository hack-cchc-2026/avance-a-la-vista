"""Historia de la obra por fecha declarada, independiente del reloj del servidor."""
from datetime import date
import json

import procedencia_obra
import tendencias

from obras import cadena, exigir, numero


def preparar(con):
    con.executescript("""
        CREATE TABLE IF NOT EXISTS fechas_corte(
            obra INTEGER NOT NULL, fecha TEXT NOT NULL, revision INTEGER NOT NULL,
            PRIMARY KEY(obra,fecha), UNIQUE(obra,revision));
        CREATE INDEX IF NOT EXISTS cambios_revision ON cambios(obra,revision);
        CREATE INDEX IF NOT EXISTS fuentes_revision ON memoria_obra(obra,revision,tipo);
    """)
    tendencias.preparar(con,serie)


def marcar(con,oid,rev,valor,obra):
    if valor is None or valor=="":
        return
    fecha = cadena(valor,10,10)
    exigir(date.fromisoformat(fecha).isoformat()==fecha and fecha>=obra["inicio"],
           "Revisa la fecha del corte. Debe ser igual o posterior al inicio.")
    exigir(obra["partidas"],"Para registrar un corte agrega partidas.")
    exigir(not con.execute("SELECT 1 FROM ensayos_semana WHERE obra=?",(oid,)).fetchone(),
           "Carga los cortes del ensayo con su archivo semanal.")
    ultima = con.execute("SELECT MAX(fecha) FROM fechas_corte WHERE obra=?",(oid,)).fetchone()[0]
    exigir(not ultima or fecha>ultima,"La fecha debe ser posterior al último corte de la obra.")
    con.execute("INSERT INTO fechas_corte VALUES(?,?,?)",(oid,fecha,rev))


def indicadores(obra,criticas):
    margen = round(100*obra["utilidad"]/obra["contrato"],2) if obra["contrato"] else None
    return dict(termino=obra["termino"],atraso=obra["atraso"],contrato=obra["contrato"],
                avance=obra["avance_pct"],costo=obra["costo"],utilidad=obra["utilidad"],
                margen=margen,entrega=obra["entrega"],criticas=criticas)


def comparar(actual,previo):
    cambio = {}
    for k in ("avance","margen","costo","utilidad"):
        a,b = actual[k],previo[k]
        cambio[k] = round(a-b,2) if a is not None and b is not None else None
    cambio["dias"] = (date.fromisoformat(actual["entrega"])-date.fromisoformat(previo["entrega"])).days
    ahora,antes = set(actual["criticas"]),set(previo["criticas"])
    cambio.update(entran=sorted(ahora-antes),salen=sorted(antes-ahora))
    return cambio


def serie(con,oid):
    ensayo = con.execute("SELECT historial FROM ensayos_semana WHERE obra=?",(oid,)).fetchone()
    if ensayo:
        # También para ensayos anteriores a A1. Cada CSV avanzaba una revisión desde v1.
        fechas = {h.get("revision",i):h for i,h in enumerate(json.loads(ensayo[0]),2)}
    else:
        fechas = {r["revision"]:dict(fecha=r["fecha"]) for r in con.execute(
            "SELECT * FROM fechas_corte WHERE obra=?",(oid,))}
    cortes = []
    if not fechas:
        return cortes
    fuentes = {}
    for r in con.execute("""SELECT id,revision,tipo,partida,resumen,observacion FROM memoria_obra
            WHERE obra=? AND tipo IN ('programa','acta') ORDER BY id""",(oid,)):
        rev = r["revision"]
        if rev not in fechas:
            continue
        if r["tipo"]=="acta":
            acta = json.loads(r["resumen"])
            if not ensayo or "dotacion_plan" not in acta or acta["corte"]!=fechas[rev]["fecha"]:
                continue
        fuentes.setdefault(rev,[]).append(dict(id=r["id"],partida=r["partida"],grail=bool(r["observacion"])))
    for r in con.execute("SELECT revision,contenido FROM cambios WHERE obra=? ORDER BY revision",(oid,)):
        rev = r["revision"]
        if rev not in fechas:
            continue
        h = fechas[rev]
        obra = json.loads(r["contenido"])
        criticas = h["criticas"] if ensayo else [p["codigo"] for p in obra["partidas"] if not p["holgura"]]
        cortes.append(dict(fecha=h["fecha"],revision=rev,fuentes=fuentes.get(rev,[]),
                           origen="CSV semanal" if ensayo else "Ficha de obra",
                           **indicadores(obra,criticas)))
    por_revision = {c["revision"]:c for c in cortes}
    for r in con.execute("SELECT id,revision,datos FROM analisis_cortes WHERE obra=?",(oid,)):
        if r["revision"] in por_revision:
            por_revision[r["revision"]]["analisis"] = dict(json.loads(r["datos"]),id=r["id"])
    cortes.sort(key=lambda x:x["fecha"])
    for anterior,actual in zip(cortes,cortes[1:]):
        actual["cambio"] = comparar(actual,anterior)
    return cortes


def analizar(con,oid):
    tendencias.sincronizar(con,oid,serie(con,oid))


def consultar(con,b,u):
    import gestion
    oid = numero(b.get("id"),1)
    gestion.permitir(gestion.acceso(u,oid))
    r = con.execute("SELECT revision FROM proyectos WHERE id=? AND archivada=0",(oid,)).fetchone()
    gestion.permitir(r and r["revision"]==numero(b.get("revision"),1),"Actualiza la cartera.",409)
    return dict(id=oid,sintetico=procedencia_obra.sintetico(con,oid),cortes=serie(con,oid))
