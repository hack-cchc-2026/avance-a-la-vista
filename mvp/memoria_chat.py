"""Historial privado del agente. Los permisos y el cierre los fija el servidor."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import resguardo
import sqlite3
from uuid import UUID


TURNOS_HILO = 20
TURNOS_CUENTA = 200
CARACTERES_CONTEXTO = 24000
_AMBITO = "usuario=? AND obra=? AND ensayo=? AND version=? AND hilo=?"

def _ambito(usuario, obra, ensayo, version, hilo):
    if (any(type(n) is not int or not 0 <= n < 2**63 for n in (usuario, obra, ensayo, version))
            or not usuario or not isinstance(hilo, str) or len(hilo) not in (32, 36)):
        raise ValueError("Identificación del diálogo inválida.")
    try:
        uid = UUID(hilo)
    except ValueError:
        raise ValueError("Identificación del diálogo inválida.") from None
    if not uid.int or hilo.lower() not in (uid.hex, str(uid)):
        raise ValueError("Identificación del diálogo inválida.")
    return usuario, obra, ensayo, version, uid.hex


@contextmanager
def _conexion(db, crear=False):
    # Separar del registro de eventos evita exportar el diálogo con la obra.
    base = Path(db)
    ruta = base.parent / ".local" / (base.name + ".chat.sqlite3")
    if ruta.parent.is_symlink() or ruta.is_symlink():
        raise ValueError("Ruta del historial inválida.")
    if not crear and not ruta.exists():
        yield None
        return
    if crear:
        ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(ruta, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
        os.close(fd)
    with closing(sqlite3.connect(ruta, timeout=5)) as con, con:
        con.execute("PRAGMA secure_delete=ON")
        con.execute("""CREATE TABLE IF NOT EXISTS turnos(
            id INTEGER PRIMARY KEY, usuario INTEGER NOT NULL, obra INTEGER NOT NULL,
            ensayo INTEGER NOT NULL, version INTEGER NOT NULL, hilo TEXT NOT NULL,
            pregunta TEXT NOT NULL, respuesta TEXT NOT NULL,
            supuestos TEXT NOT NULL, referencias TEXT NOT NULL)""")
        con.execute("CREATE INDEX IF NOT EXISTS por_hilo ON turnos(usuario,obra,ensayo,version,hilo,id)")
        con.execute("CREATE INDEX IF NOT EXISTS por_cuenta ON turnos(usuario,id)")
        yield con


def _texto(valor, maximo):
    return (isinstance(valor, str) and 0 < len(valor) <= maximo and valor.strip()
            and not any("\ud800" <= c <= "\udfff" for c in valor)
            and "\x00" not in valor and not resguardo.reservado(valor))


def _contexto(respuesta, supuestos, referencias):
    if not supuestos and not referencias:
        return respuesta
    datos = json.dumps(dict(supuestos=supuestos, referencias=referencias), ensure_ascii=False)
    return respuesta + "\n\nContexto del turno anterior, sujeto a verificación\n" + datos


def _contenido_valido(pregunta, respuesta, supuestos, referencias):
    """Aplicar el mismo contrato al guardar y al recuperar bases anteriores."""
    if not (_texto(pregunta, 800) and _texto(respuesta, 12000)
            and isinstance(supuestos, list) and len(supuestos) <= 24
            and isinstance(referencias, list) and len(referencias) <= 64
            and all(_texto(s, 512) for s in supuestos)
            and all(_texto(r, 256) for r in referencias)):
        return None
    contenido = _contexto(respuesta, supuestos, referencias)
    if len(pregunta) + len(contenido) > CARACTERES_CONTEXTO:
        return None
    return contenido


def guardar(db, *, usuario, obra, ensayo, version, hilo, pregunta, respuesta, supuestos, referencias):
    """Solo para turnos finales autorizados. Un turno no apto se omite entero."""
    clave = _ambito(usuario, obra, ensayo, version, hilo)
    if _contenido_valido(pregunta, respuesta, supuestos, referencias) is None:
        return False
    with _conexion(db, crear=True) as con:
        con.execute("""INSERT INTO turnos(usuario,obra,ensayo,version,hilo,pregunta,respuesta,supuestos,referencias)
                       VALUES(?,?,?,?,?,?,?,?,?)""",
                    (*clave, pregunta, respuesta, json.dumps(supuestos), json.dumps(referencias)))
        # Inserción y retención se confirman juntas, aun con varias pestañas.
        con.execute(f"""DELETE FROM turnos WHERE id IN
                        (SELECT id FROM turnos WHERE {_AMBITO} ORDER BY id DESC LIMIT -1 OFFSET ?)""",
                    (*clave, TURNOS_HILO))
        con.execute("""DELETE FROM turnos WHERE id IN
                       (SELECT id FROM turnos WHERE usuario=? ORDER BY id DESC LIMIT -1 OFFSET ?)""",
                    (usuario, TURNOS_CUENTA))
    return True


def leer(db, *, usuario, obra, ensayo, version, hilo, ultimos_supuestos=None):
    """Recupera los pares completos más recientes en orden cronológico."""
    clave = _ambito(usuario, obra, ensayo, version, hilo)
    if ultimos_supuestos is not None:
        ultimos_supuestos.clear()
    pares = []
    libre = CARACTERES_CONTEXTO
    with _conexion(db) as con:
        if con is None:
            return []
        filas = con.execute(f"""SELECT pregunta,respuesta,supuestos,referencias FROM turnos
                                WHERE {_AMBITO} ORDER BY id DESC LIMIT ?""", (*clave, TURNOS_HILO))
        for pregunta, respuesta, supuestos, referencias in filas:
            try:
                supuestos, referencias = json.loads(supuestos), json.loads(referencias)
            except (ValueError, TypeError, RecursionError):
                continue
            contenido = _contenido_valido(pregunta, respuesta, supuestos, referencias)
            if contenido is None:
                continue
            libre -= len(pregunta) + len(contenido)
            if libre < 0:
                break
            if ultimos_supuestos is not None and not ultimos_supuestos:
                ultimos_supuestos.extend(supuestos)
            pares.append((dict(role="user", content=pregunta), dict(role="assistant", content=contenido)))
    return [mensaje for par in reversed(pares) for mensaje in par]


def borrar(db, *, usuario, obra, ensayo, version, hilo):
    """Elimina exclusivamente el diálogo del usuario en este cierre."""
    clave = _ambito(usuario, obra, ensayo, version, hilo)
    with _conexion(db) as con:
        if con is None:
            return 0
        return con.execute(f"DELETE FROM turnos WHERE {_AMBITO}", clave).rowcount
