"""Preferencia de inferencia por instalación. Nunca se incluye en la cartera exportable."""
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit


def rutas():
    base = Path(os.getenv("OBRA_DB", str(Path(__file__).with_name("ensayos.sqlite3"))))
    carpeta = base.parent / ".local"
    return carpeta / (base.name + ".ia.sqlite3"), carpeta / (base.name + ".ia.key")


def cifrador(crear=False):
    try:
        from cryptography.fernet import Fernet
    except ImportError:
        raise ValueError("Instala los requisitos de cifrado para guardar un bearer.") from None
    _, ruta = rutas()
    if crear and not ruta.exists():
        with os.fdopen(os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(Fernet.generate_key())
    return Fernet(ruta.read_bytes())


def leer():
    ruta, _ = rutas()
    if not ruta.exists():
        return 0, None
    with closing(sqlite3.connect(ruta)) as con:
        fila = con.execute("SELECT revision, perfil FROM activo WHERE id=1").fetchone()
    return (fila[0], json.loads(fila[1])) if fila else (0, None)


def guardar(revision, perfil):
    ruta, _ = rutas()
    ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(ruta)) as con, con:
        os.chmod(ruta, 0o600)
        con.execute("BEGIN IMMEDIATE")
        con.execute("CREATE TABLE IF NOT EXISTS activo(id INTEGER PRIMARY KEY, revision INTEGER, perfil TEXT)")
        fila = con.execute("SELECT revision FROM activo WHERE id=1").fetchone()
        if revision != (fila[0] if fila else 0):
            raise ValueError("La configuración cambió. Recarga la página.")
        con.execute("INSERT OR REPLACE INTO activo VALUES(1,?,?)", (revision+1, json.dumps(perfil)))


def direccion(valor):
    if not isinstance(valor, str) or not re.fullmatch(r"https?://[a-zA-Z0-9.\[\]:_-]+(?:/[a-zA-Z0-9._~-]+)*/?", valor) or len(valor)>512:
        raise ValueError("Revisa la URL base de la API, sin parámetros ni credenciales.")
    u = urlsplit(valor)
    if not u.hostname or u.port == 0 or (u.scheme != "https" and u.hostname not in ("localhost","127.0.0.1","::1")):
        raise ValueError("Usa HTTPS o una API local en este equipo.")
    if any(x in (".", "..") for x in u.path.split("/")):
        raise ValueError("Ruta de API inválida.")
    base = valor.rstrip("/")
    if base.endswith("/chat/completions"):
        base = base[:-len("/chat/completions")]
    if not base.endswith("/v1"):
        base += "/v1"
    return base


def clave(p):
    if p.get("cifrado"):
        try:
            from cryptography.fernet import InvalidToken
            datos = json.loads(cifrador().decrypt(p["cifrado"].encode()))
            if datos["base"] != p["base"]:
                raise ValueError
            return datos["token"]
        except ImportError:
            raise ValueError("Falta la dependencia de cifrado.") from None
        except (InvalidToken, ValueError, KeyError, OSError):
            raise ValueError("No se pudo abrir la credencial. Revisa la clave local.") from None
    return os.environ.get(p.get("clave_env",""), "").strip()


def publico(revision, perfil, inicial):
    p = perfil or inicial
    origen = "SQLite cifrado" if p.get("cifrado") else p.get("clave_env", "")
    return dict(revision=revision, base=p.get("base",""), modelo=p.get("modelo",""),
                personalizada=bool(perfil), origen=origen, configurada=bool(p.get("cifrado") or clave(p)),
                json=p.get("json", True), limitar_tokens=p.get("limitar_tokens", True))


def operar(b):
    import gateway
    if not isinstance(b,dict):
        raise ValueError("Datos inválidos.")
    if not gateway.HABILITADO:
        return dict(habilitado=False)
    try:
        inicial = gateway.archivo().get("deepseek", {})
        revision, perfil = leer()
        accion = b.get("accion")
        if accion == "ver":
            return dict(habilitado=True, **publico(revision, perfil, inicial))
        if type(b.get("revision")) is not int or b["revision"] != revision:
            raise ValueError("La configuración cambió. Recarga la página.")
        if accion == "restaurar":
            guardar(revision, None)
            return dict(habilitado=True, **publico(revision+1, None, inicial))
        base = direccion(b.get("base"))
        previo = perfil or inicial
        mismo = base == previo.get("base","").rstrip("/")
        p = dict(previo) if mismo else dict(base=base, timeout=25)
        p["base"] = base
        token = b.get("bearer","")
        if not isinstance(token,str):
            raise ValueError("Bearer inválido.")
        token = re.sub(r"^Bearer\s+", "", token.strip(), flags=re.I)
        if token and not re.fullmatch(r"[!-~]{1,4096}", token):
            raise ValueError("Revisa el bearer, sin espacios ni saltos de línea.")
        if token:
            p.pop("clave_env", None)
            p.pop("cifrado", None)
        secreto = token or clave(p)
        if not secreto and not gateway.local(urlsplit(base)):
            raise ValueError("Introduce un bearer para esta URL. Las claves se conservan solo en su API original.")
        if accion == "modelos":
            return dict(modelos=gateway.modelos(p, secreto))
        modelo = b.get("modelo")
        if not isinstance(modelo,str) or not re.fullmatch(r"[a-zA-Z0-9._:/@+-]{1,180}", modelo):
            raise ValueError("Selecciona o escribe un modelo válido.")
        p["modelo"] = modelo
        for campo in ("json", "limitar_tokens"):
            if type(b.get(campo, True)) is not bool:
                raise ValueError("Opciones inválidas.")
            p[campo] = b.get(campo, True)
        if not p["json"]:
            p.pop("esquema",None)
        if modelo != inicial.get("modelo"):
            p.pop("thinking",None)
        elif base == inicial.get("base") and inicial.get("thinking") == "disabled":
            p["thinking"] = "disabled"
        if accion == "probar":
            registro = []
            resultado = gateway.completar(p, secreto, 'Responde únicamente con el JSON {"ok":true}.',
                                           "Prueba de conexión", {"type":"object"}, registro=registro)
            if not isinstance(resultado,dict) or resultado.get("ok") is not True:
                raise ValueError("La API respondió, pero el modelo no devolvió el JSON esperado.")
            return dict(ok=True, modelo=modelo)
        if accion != "guardar":
            raise ValueError("Operación inválida.")
        if token:
            rutas()[0].parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            p["cifrado"] = cifrador(True).encrypt(json.dumps(dict(base=base,token=token)).encode()).decode()
        guardar(revision, p)
        return dict(habilitado=True, **publico(revision+1, p, inicial))
    except gateway.NoDisponible as e:
        raise ValueError(str(e)) from None
    except (sqlite3.Error, OSError, json.JSONDecodeError):
        raise ValueError("No se pudo leer o guardar la configuración de IA.") from None
