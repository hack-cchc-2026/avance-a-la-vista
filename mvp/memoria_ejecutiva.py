"""Cortes diarios por obra y consultas privadas del Controller ejecutivo."""
from contextlib import closing
from datetime import date, timedelta
import json

import procedencia_obra


def preparar(con):
    con.executescript("""
        CREATE TABLE IF NOT EXISTS cortes_ejecutivos(
          obra INTEGER, dia TEXT, actualizado TEXT DEFAULT CURRENT_TIMESTAMP,
          datos TEXT NOT NULL, PRIMARY KEY(obra,dia));
        CREATE TABLE IF NOT EXISTS turnos_ejecutivos(
          id INTEGER PRIMARY KEY AUTOINCREMENT, cuenta INTEGER, fecha TEXT DEFAULT CURRENT_TIMESTAMP,
          alcance TEXT NOT NULL, datos TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS turnos_por_cuenta ON turnos_ejecutivos(cuenta,id);
    """)
    # Al actualizar una instalación, generar también el corte del día en curso.
    con.execute("""UPDATE vigilancia SET procesado=NULL WHERE NOT EXISTS
        (SELECT 1 FROM cortes_ejecutivos WHERE obra=vigilancia.obra AND dia=vigilancia.dia)""")
    con.commit()


def registrar_corte(con,r,hoy,informes):
    import ejecutivo
    obra = ejecutivo.revisar(con,r,hoy,"general",informes)
    datos = {k:obra[k] for k in ("revision","alertas","atraso","desvio","entrega","partidas")}
    a = obra["principal"]
    datos["principal"] = {k:a[k] for k in ("motivo","detalle","paso","partida","fuente")} if a else None
    con.execute("""INSERT INTO cortes_ejecutivos(obra,dia,datos) VALUES(?,?,?)
        ON CONFLICT(obra,dia) DO UPDATE SET actualizado=CURRENT_TIMESTAMP,datos=excluded.datos""",
        (obra["id"],hoy,json.dumps(datos)))
    desde = date.fromisoformat(hoy)-timedelta(days=29)
    con.execute("DELETE FROM cortes_ejecutivos WHERE obra=? AND dia<?",(obra["id"],str(desde)))


def diarios(con,obras,hoy):
    dias = {}
    desde = str(date.fromisoformat(hoy)-timedelta(days=29))
    for o in obras:
        filas = con.execute("""SELECT * FROM cortes_ejecutivos
            WHERE obra=? AND dia BETWEEN ? AND ? ORDER BY dia""",(o["id"],desde,hoy))
        antes = None
        for fila in filas:
            actual = dict(json.loads(fila["datos"]),id=o["id"],nombre=o["nombre"],sintetico=o["sintetico"],
                          actualizado=fila["actualizado"],dia=fila["dia"])
            if antes:
                actual["desde"] = antes["dia"]
                actual["cambio"] = {k:actual[k]-antes[k] for k in ("alertas","atraso","desvio")}
            dias.setdefault(actual["dia"],[]).append(actual)
            antes = actual
    return [dict(dia=d,obras=dias[d],pendientes=sum(bool(o["alertas"]) for o in dias[d]))
            for d in sorted(dias,reverse=True)]


def historial(con,uid,ids):
    filas = con.execute("""SELECT * FROM turnos_ejecutivos WHERE cuenta=? ORDER BY id DESC LIMIT 20""",(uid,))
    return [dict(json.loads(f["datos"]),id=f["id"],fecha=f["fecha"]) for f in filas
            if set(json.loads(f["alcance"])).issubset(ids)]


def retomar(con,u,ids,turno):
    import gestion
    previo = next((t for t in historial(con,u["id"],ids) if t["id"]==turno),None)
    gestion.permitir(previo and previo["obra"] in ids,"La consulta ya no está disponible.",409)
    return previo


def completar(sid,b,r,primera):
    import gestion
    with closing(gestion.conectar()) as con,con:
        guardar = "pregunta" in b or "foco" in b
        con.execute("BEGIN IMMEDIATE" if guardar or b.get("borrar") else "BEGIN")
        u = gestion.actual(con,sid)
        gestion.permitir(u and u["id"]==r["cuenta"],"Inicia sesión.",401)
        ids = {f[0] for f in con.execute("SELECT id FROM proyectos WHERE id>0 AND archivada=0")
               if gestion.acceso(u,f[0]) and procedencia_obra.sintetico(con,f[0]) is r["sintetico"]}
        alcance = [o["id"] for o in r["obras"]]
        gestion.permitir(set(alcance)<=ids,"Actualiza la cartera.",409)
        if b.get("continuar") is not None:
            retomar(con,u,ids,b["continuar"])
        if b.get("borrar"):
            con.execute("DELETE FROM turnos_ejecutivos WHERE cuenta=?",(u["id"],))
        elif guardar and alcance:
            objetivo = primera or (r["obras"][0] if len(alcance)==1 else None)
            a = primera["principal"] if primera else None
            turno = dict(pregunta=r["pregunta"],foco=r["foco"],modo=r["modo"],origen=b.get("continuar"),
                         sintetico=r["sintetico"],
                         obra=objetivo["id"] if objetivo else None,nombre=objetivo["nombre"] if objetivo else None,
                         partida=a["partida"] if a else None,fuente=a["fuente"] if a else None,
                         analisis=r["analisis"],
                         respuesta=r["analisis"].get("texto") or (a["detalle"] if a else "Sin alertas pendientes en este foco."),
                         paso=a["paso"] if a else None)
            con.execute("INSERT INTO turnos_ejecutivos(cuenta,alcance,datos) VALUES(?,?,?)",
                        (u["id"],json.dumps(alcance),json.dumps(turno)))
            con.execute("""DELETE FROM turnos_ejecutivos WHERE cuenta=? AND id NOT IN
                (SELECT id FROM turnos_ejecutivos WHERE cuenta=? ORDER BY id DESC LIMIT 20)""",(u["id"],u["id"]))
        r.update(historial=historial(con,u["id"],ids),diarios=diarios(con,r["obras"],r["fecha"]))
        return r
