"""Consultas de lectura sobre una única versión del ensayo."""
from contextlib import closing
import sqlite3

import autonomia
import memoria


class Conflicto(Exception):
    pass


def investigar(db, panel_fn, b, *, autorizar=None):
    if b.get("modo") != "investigar" or "pregunta" in b:
        raise ValueError("Para conversar usa el chat autenticado con hilo y consentimiento.")
    proveedor = b.get("proveedor", "reglas")
    if not isinstance(proveedor, str):
        raise ValueError("Servicio inválido.")
    with closing(sqlite3.connect(db)) as con:
        con.execute("BEGIN")
        panel = panel_fn(con)
        recuerdos = memoria.consultar(con)
    version = panel["version"]
    if type(b.get("version")) is not int or b["version"] != version:
        raise Conflicto
    def vigente():
        if autorizar:
            autorizar()
        with closing(sqlite3.connect(db)) as con:
            if con.execute("SELECT MAX(version) FROM eventos").fetchone()[0] != version:
                raise Conflicto

    if proveedor != "reglas" and b.get("consentimiento") is not True:
        raise ValueError("Autoriza la investigación externa.")
    informe = autonomia.investigar(panel, recuerdos, proveedor, vigente, db=db)
    vigente()
    return informe
