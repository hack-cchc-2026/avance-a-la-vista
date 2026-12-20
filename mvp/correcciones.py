"""Revisión privada de un extracto del Controller contra una fuente de la misma partida."""

import json

import archivo
import avance_obra
import dialogo_obra
import evidencia_obra
import resguardo
from obras import exigir, numero

MOTIVOS = ("fuente_omitida", "interpretacion")
ESTADOS = {
    "placa": ("sin confirmar", "confirmada"),
    "suministro": ("pendiente", "confirmado"),
}
CAMPOS = set(archivo.CAMPOS) | set(ESTADOS) | set(avance_obra.INDICADORES)
ACCIONES = {
    "corregir",
    "enviar_correccion",
    "validar_correccion",
    "rechazar_correccion",
    "revocar_correccion",
    "borrar_correccion",
}


def preparar(con):
    # Identificadores no reutilizables incluso si el autor borra la última propuesta.
    con.executescript("""
        CREATE TABLE IF NOT EXISTS correcciones(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cuenta INTEGER NOT NULL, obra INTEGER NOT NULL, partida TEXT NOT NULL,
            revision INTEGER NOT NULL, turno INTEGER NOT NULL, afirmacion TEXT NOT NULL,
            hecho TEXT NOT NULL, motivo TEXT NOT NULL,
            fecha TEXT DEFAULT CURRENT_TIMESTAMP, estado TEXT NOT NULL DEFAULT 'privada',
            envio TEXT, revisor INTEGER, revisada TEXT, revoca INTEGER, revocada TEXT);
        CREATE INDEX IF NOT EXISTS por_correccion ON correcciones(obra,partida,cuenta,turno);
    """)


def retirar_permisos(con, uid, rol, activa, obras):
    """Una rehabilitación posterior de la cuenta no reactiva el permiso de compartir."""
    if activa and rol == "administrador":
        return
    for c in con.execute(
        """SELECT id,cuenta,obra,revisor FROM correcciones
            WHERE estado IN ('en_revision','validada') AND (cuenta=? OR revisor=?)""",
        (uid, uid),
    ).fetchall():
        if (
            c["revisor"] == uid
            or not activa
            or rol == "lector"
            or c["obra"] not in obras
        ):
            con.execute(
                """UPDATE correcciones SET estado='revocada',revocada=CURRENT_TIMESTAMP
                WHERE id=?""",
                (c["id"],),
            )


def objetados(con, cuenta, obra, partida):
    """Excluir solo en la memoria del autor. No enviar sus enmiendas al proveedor."""
    return {
        r[0]
        for r in con.execute(
            """SELECT turno FROM correcciones
        WHERE cuenta=? AND obra=? AND partida=? AND estado NOT IN ('rechazada','revocada')""",
            (cuenta, obra, partida),
        )
    }


def fuentes(registros):
    """La identidad de un hecho incluye la referencia y el campo, no solo el documento."""
    filas, valores = {}, {}
    for acta in evidencia_obra.vigentes(registros):
        d = acta["datos"]
        for h in d.get("hechos", []):
            campo, ref, valor = h["campo"], h["ref"], h["valor"]
            if campo not in CAMPOS or (campo in avance_obra.INDICADORES and h.get("unidad") == "CLP"):
                continue
            if campo in ESTADOS and valor not in ESTADOS[campo]:
                continue
            if campo not in ESTADOS and type(valor) is not int:
                continue
            valores.setdefault((d["corte"], campo), set()).add(valor)
            fragmento = acta.get("fragmentos", {}).get(ref)
            if fragmento and not resguardo.reservado(fragmento):
                filas[acta["id"], ref, campo] = {
                    "acta": acta["id"],
                    "ref": ref,
                    "campo": campo,
                    "corte": d["corte"],
                    "valor": valor,
                }
    return filas, {k for k, v in valores.items() if len(v) > 1}


def estado(c, revision, hechos, disputas):
    if c["estado"] in ("revocada", "rechazada"):
        return c["estado"]
    h = json.loads(c["hecho"])
    if c["revision"] != revision or hechos.get((h["acta"], h["ref"], h["campo"])) != h:
        return "obsoleta"
    if (h["corte"], h["campo"]) in disputas:
        return "conflicto"
    return c["estado"]


def vista(con, b, u, registros):
    import gestion

    admin = gestion.admin(u)
    hechos, disputas = fuentes(registros)
    salida = []
    for c in con.execute(
        """SELECT c.* FROM correcciones c JOIN dialogos d ON d.id=c.turno
            WHERE c.obra=? AND c.partida=?
            AND ((c.cuenta=? AND json_extract(d.turno,'$.hilo') IS ?)
              OR (c.cuenta<>? AND ? AND c.estado IN ('en_revision','validada'))) ORDER BY c.id DESC""",
        (b["id"], b["partida"], u["id"], dialogo_obra.hilo(b), u["id"], admin),
    ):
        propia = c["cuenta"] == u["id"]
        fila = dict(
            id=c["id"],
            propia=propia,
            afirmacion=c["afirmacion"],
            motivo=c["motivo"],
            fecha=c["fecha"],
            revision=c["revision"],
            **json.loads(c["hecho"]),
            estado=estado(c, b["revision"], hechos, disputas),
        )
        if propia:
            fila["turno"] = c["turno"]
        salida.append(fila)
    return {
        "correcciones": salida,
        "validarCorrecciones": admin,
        "fuentesCorreccion": list(hechos.values()),
    }


def proponer(con, b, uid, hechos):
    ambito = (uid, b["id"], b["partida"])
    turno = numero(b["turno"], 1)
    r = con.execute(
        "SELECT turno FROM dialogos WHERE cuenta=? AND obra=? AND partida=? AND id=?",
        (*ambito, turno),
    ).fetchone()
    t = json.loads(r[0]) if r else {}
    exigir(
        t.get("nativo") and t["revision"] == b["revision"] and t.get("hilo") == dialogo_obra.hilo(b),
        "Selecciona un turno propio de esta revisión.",
    )
    a = b["afirmacion"]
    exigir(
        isinstance(a, str)
        and 2 <= len(a.strip()) <= 600
        and a.strip() in t["conclusion"],
        "Selecciona un extracto literal de la respuesta, de 2 a 600 caracteres.",
    )
    a = a.strip()
    resguardo.exigir_publico(t["conclusion"])
    exigir(
        b["motivo"] in MOTIVOS
        and isinstance(b["ref"], str)
        and isinstance(b["campo"], str),
        "Revisa el motivo y el hecho que respalda la corrección.",
    )
    h = hechos.get((numero(b["acta"], 1), b["ref"], b["campo"]))
    exigir(h, "Selecciona un hecho vigente de esta partida.")
    for anterior in con.execute(
        """SELECT hecho FROM correcciones WHERE cuenta=? AND obra=? AND partida=?
            AND turno=? AND afirmacion=? AND estado NOT IN ('rechazada','revocada')""",
        (*ambito, turno, a),
    ):
        dato = json.loads(anterior[0])
        exigir(
            dato["campo"] != h["campo"]
            or (dato["acta"], dato["ref"], dato["campo"]) not in hechos,
            "Ya hay una corrección para ese campo y extracto. Revisa la anterior.",
        )
    con.execute(
        """INSERT INTO correcciones(cuenta,obra,partida,revision,turno,afirmacion,hecho,motivo)
        VALUES(?,?,?,?,?,?,?,?)""",
        (*ambito, b["revision"], turno, a, json.dumps(h), b["motivo"]),
    )


def operar(con, b, u, registros):
    import gestion

    accion, uid = b["accion"], u["id"]
    base = {"id", "revision", "partida", "cursor", "accion"}
    if "hilo" in b:
        base.add("hilo")
    campos = (
        {"turno", "afirmacion", "acta", "ref", "campo", "motivo"}
        if accion == "corregir"
        else {"correccion"}
    )
    exigir(b.keys() == base | campos, "Revisa los campos de la corrección.")
    hechos, disputas = fuentes(registros)
    if accion == "corregir":
        return proponer(con, b, uid, hechos)
    propia = accion in ("enviar_correccion", "borrar_correccion")
    gestion.permitir(propia or gestion.admin(u))
    cid = numero(b["correccion"], 1)
    c = con.execute(
        """SELECT c.* FROM correcciones c JOIN dialogos d ON d.id=c.turno
           WHERE c.id=? AND c.obra=? AND c.partida=?
             AND (c.cuenta<>? OR json_extract(d.turno,'$.hilo') IS ?)""",
        (cid, b["id"], b["partida"], uid, dialogo_obra.hilo(b)),
    ).fetchone()
    exigir(
        c
        and (
            c["cuenta"] == uid if propia else c["estado"] in ("en_revision", "validada")
        ),
        "Corrección no disponible.",
    )
    if accion == "borrar_correccion":
        con.execute("PRAGMA secure_delete=ON")
        con.execute("DELETE FROM correcciones WHERE id=?", (cid,))
        return
    actual = estado(c, b["revision"], hechos, disputas)
    if accion == "enviar_correccion":
        exigir(
            actual == "privada",
            "Se necesita una propuesta privada con respaldo vigente y sin discrepancias.",
        )
        con.execute(
            "UPDATE correcciones SET envio=CURRENT_TIMESTAMP,estado='en_revision' WHERE id=?",
            (cid,),
        )
    elif accion == "revocar_correccion":
        exigir(
            c["estado"] == "validada", "Solo se pueden revocar correcciones validadas."
        )
        con.execute(
            """UPDATE correcciones SET revoca=?,revocada=CURRENT_TIMESTAMP,estado='revocada'
            WHERE id=?""",
            (uid, cid),
        )
    else:
        validar = accion == "validar_correccion"
        exigir(
            c["estado"] == "en_revision" and (not validar or actual == "en_revision"),
            "Se necesita un envío pendiente con respaldo vigente y sin discrepancias.",
        )
        con.execute(
            """UPDATE correcciones SET revisor=?,revisada=CURRENT_TIMESTAMP,estado=? WHERE id=?""",
            (uid, "validada" if validar else "rechazada", cid),
        )


def patron(campo, motivo, valor):
    """Dos categorías y la polaridad de un estado. Jamás se exportan texto, cifras ni identificadores."""
    exigir(campo in CAMPOS and motivo in MOTIVOS, "Tipo de corrección desconocido.")
    return campo, motivo, ESTADOS[campo].index(valor) if campo in ESTADOS else None


def patrones(con):
    """Selección del operador para la regresión local. Agregar antes de salir de la base privada."""
    import gestion

    resultado = set()
    ultimo = None
    for c in con.execute("""SELECT c.cuenta,c.obra,c.partida,c.revision,c.hecho,c.motivo,c.estado
        FROM correcciones c JOIN proyectos p ON c.obra=p.id
        JOIN cuentas v ON v.id=c.revisor AND v.activa=1 AND v.rol='administrador'
        WHERE c.estado='validada' AND c.revision=p.revision AND p.archivada=0
        ORDER BY c.obra,c.partida"""):
        autor = con.execute(
            "SELECT rol,obras FROM cuentas WHERE id=? AND activa=1", (c["cuenta"],)
        ).fetchone()
        if (
            not autor
            or autor["rol"] == "lector"
            or not gestion.acceso(autor, c["obra"])
        ):
            continue
        ambito = (c["obra"], c["partida"])
        if ultimo != ambito:
            registros = [
                dict(
                    id=r["id"],
                    tipo=r["tipo"],
                    datos=json.loads(r["resumen"]),
                    **json.loads(r["contenido"]),
                )
                for r in con.execute(
                    """SELECT id,tipo,resumen,contenido
                     FROM memoria_obra WHERE obra=? AND partida=? AND tipo IN ('acta','anulacion')""",
                    ambito,
                )
            ]
            actuales = fuentes(registros)
            ultimo = ambito
        if estado(c, c["revision"], *actuales) == "validada":
            h = json.loads(c["hecho"])
            resultado.add(patron(h["campo"], c["motivo"], h["valor"]))
    return resultado
