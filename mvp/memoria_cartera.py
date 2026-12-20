"""Memorias de cartera. Solo la bitácora estructurada se proyecta en GRAIL."""

import json

import correcciones
import evidencia_obra
import memoria_temporal
from obras import exigir, numero

FILTROS = {"fecha_hecho", "hasta_evento", "conocido_hasta", "al_emitir"}


def preparar(con):
    con.executescript("""
        CREATE TABLE IF NOT EXISTS preferencias_privadas(
            cuenta INTEGER NOT NULL, obra INTEGER NOT NULL, partida TEXT NOT NULL,
            version INTEGER NOT NULL, formato TEXT NOT NULL, vence TEXT NOT NULL,
            PRIMARY KEY(cuenta,obra,partida));
        CREATE TABLE IF NOT EXISTS procedimientos_validados(
            id INTEGER PRIMARY KEY, obra INTEGER NOT NULL, partida TEXT NOT NULL,
            fuente INTEGER NOT NULL, revision INTEGER NOT NULL, valida INTEGER NOT NULL,
            fecha TEXT DEFAULT CURRENT_TIMESTAMP, vence TEXT NOT NULL,
            revoca INTEGER, revocado TEXT);
        CREATE INDEX IF NOT EXISTS por_procedimiento ON procedimientos_validados(obra,partida,fuente);
    """)


def trabajo(con, cuenta, obra, partida, revision, cursor):
    """El archivo del usuario puede conservar otros turnos. Solo estos siguen en contexto."""
    filas = con.execute(
        """SELECT id,turno FROM dialogos WHERE obra=? AND cuenta=? AND partida=?
           ORDER BY id DESC LIMIT 4""",
        (obra, cuenta, partida),
    )
    objetados = correcciones.objetados(con, cuenta, obra, partida)
    turnos = []
    for evento, texto in filas:
        t = json.loads(texto)
        if (
            evento not in objetados
            and t.get("nativo")
            and not t.get("compartir_texto")
            and t["revision"] == revision
            and t["cursor"] == cursor
            and not t.get("parcial")
            and not t.get("aclaracion")
            and all(m.get("estado") == "confirmada" for m in t.get("suficiencia", []))
        ):
            turnos.append(
                {
                    "fuente": f"dialogos:{evento}",
                    "version": revision,
                    "cursor": cursor,
                    "pregunta": t["pregunta"],
                    "respuesta": t["conclusion"],
                }
            )
    return list(reversed(turnos))


def preferencia(con, cuenta, obra, partida):
    fila = con.execute(
        """SELECT version,formato,vence FROM preferencias_privadas
           WHERE cuenta=? AND obra=? AND partida=? AND vence>CURRENT_TIMESTAMP""",
        (cuenta, obra, partida),
    ).fetchone()
    return {"fuente": "usuario", **dict(fila)} if fila else None


def cambiar_preferencia(con, ambito, formato):
    if formato is None:
        con.execute("PRAGMA secure_delete=ON")
        con.execute("DELETE FROM preferencias_privadas WHERE cuenta=? AND obra=? AND partida=?", ambito)
        return
    exigir(formato in ("breve", "detallado"), "Elige un formato de respuesta.")
    con.execute(
        """INSERT INTO preferencias_privadas VALUES(?,?,?,1,?,datetime('now','+90 days'))
           ON CONFLICT(cuenta,obra,partida) DO UPDATE SET
           version=version+1,formato=excluded.formato,vence=excluded.vence""",
        (*ambito, formato),
    )


def procedimientos(con, obra, partida, registros):
    """Una resolución humana avalada puede orientar una revisión. No otorga permisos."""
    resoluciones = {r["id"]: r["datos"] for r in registros if r["tipo"] == "resolucion"}
    retiradas = evidencia_obra.reemplazos(registros)
    filas = con.execute(
        """SELECT id,fuente,fecha,revision,vence FROM procedimientos_validados
           WHERE obra=? AND partida=? AND revocado IS NULL AND vence>CURRENT_TIMESTAMP ORDER BY id DESC""",
        (obra, partida),
    )
    activos = []
    for f in filas:
        d = resoluciones.get(f["fuente"])
        if d and not any(x in retiradas for x in d["fuentes"]):
            activos.append(
                {
                    "id": f["id"],
                    "fuente": f["fuente"],
                    "version": f["revision"],
                    "campo": d["campo"],
                    "solicitud": d["solicitud"],
                    "actas": d["fuentes"],
                    "vence": f["vence"],
                    "validado_en": memoria_temporal.instante(f["fecha"]),
                }
            )
    return activos


def operar(con, b, sid):
    import agentes_obra
    import gestion

    clase = b.get("clase")
    accion = b.get("accion", "leer")
    u, _, p, registros = agentes_obra.contexto(con, dict(b, accion="ver"), sid)
    obra, partida, revision = b["id"], p["codigo"], b["revision"]
    ambito = (u["id"], obra, partida)
    cursor = agentes_obra.entrada(registros)
    base = {"clase": clase, "obra": obra, "partida": partida, "revision": revision}
    campos = {"id", "partida", "revision", "clase", "accion"}
    if clase == "hechos":
        campos.update(FILTROS)
    elif clase == "preferencias" and accion == "guardar":
        campos.add("formato")
    elif clase == "procedimientos" and accion in ("validar", "revocar"):
        campos.add("fuente" if accion == "validar" else "procedimiento")
    exigir(b.keys() <= campos, "La operación incluye campos ajenos a su memoria.")
    if clase == "trabajo":
        if accion == "borrar":
            con.execute("PRAGMA secure_delete=ON")
            con.execute("DELETE FROM correcciones WHERE cuenta=? AND obra=? AND partida=?", ambito)
            con.execute("DELETE FROM dialogos WHERE cuenta=? AND obra=? AND partida=?", ambito)
        else:
            exigir(accion == "leer", "Solo se admite consulta o borrado del diálogo propio.")
        return dict(base, turnos=trabajo(con, *ambito, revision, cursor))
    if clase == "preferencias":
        if accion in ("guardar", "borrar"):
            exigir(accion == "borrar" or b.get("formato") is not None, "Elige un formato de respuesta.")
            cambiar_preferencia(con, ambito, b.get("formato"))
        else:
            exigir(accion == "leer", "Acción de preferencias inválida.")
        return dict(base, preferencia=preferencia(con, *ambito))
    if clase == "procedimientos":
        if accion != "leer":
            gestion.permitir(gestion.admin(u))
            gestion.permitir(
                not con.execute("SELECT archivada FROM proyectos WHERE id=?", (obra,)).fetchone()[0]
            )
        if accion == "validar":
            fuente = numero(b.get("fuente"), 1)
            r = next((e for e in registros if e["id"] == fuente and e["tipo"] == "resolucion"), None)
            exigir(
                r
                and r.get("respaldo")
                and not set(r["datos"]["fuentes"]).intersection(evidencia_obra.reemplazos(registros)),
                "Selecciona una resolución con respaldo vigente.",
            )
            exigir(
                not any(f["fuente"] == fuente for f in procedimientos(con, obra, partida, registros)),
                "La resolución ya está validada.",
            )
            con.execute(
                """INSERT INTO procedimientos_validados(obra,partida,fuente,revision,valida,vence)
                   VALUES(?,?,?,?,?,datetime('now','+90 days'))""",
                (obra, partida, fuente, revision, u["id"]),
            )
        elif accion == "revocar":
            n = con.execute(
                """UPDATE procedimientos_validados SET revoca=?,revocado=CURRENT_TIMESTAMP
                   WHERE obra=? AND partida=? AND id=? AND revocado IS NULL""",
                (*ambito, numero(b.get("procedimiento"), 1)),
            ).rowcount
            exigir(n, "Procedimiento desconocido o ya revocado.")
        else:
            exigir(accion == "leer", "Acción de procedimiento inválida.")
        return dict(base, procedimientos=procedimientos(con, obra, partida, registros))
    exigir(accion == "leer", "Los antecedentes compartidos se rectifican en la bitácora de obra.")
    if clase == "hechos":
        return dict(base, **memoria_temporal.reconstruir(registros, **{k: b[k] for k in FILTROS if k in b}))
    if clase == "episodios":
        return dict(
            base,
            episodios=[
                {
                    "fuente": f"memoria_obra:{r['id']}",
                    "version": r["revision"],
                    "evento": r["id"],
                    "tipo": r["tipo"],
                    "conocido_en": memoria_temporal.instante(r["fecha"]),
                    "corte": r["datos"].get("corte"),
                    "sustituye": r["datos"].get("sustituye"),
                }
                for r in registros
            ],
        )
    raise ValueError("Clase de memoria desconocida.")
