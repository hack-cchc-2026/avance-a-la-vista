"""Gateway de solo lectura. La URL, el modelo y la clave los controla el servidor."""
import http.client
import json
import sqlite3
import perfil_ia
from pathlib import Path
import re
import ssl
from urllib.parse import urlsplit

CONFIG = Path(__file__).resolve().parent / ".local" / "proveedores.json"


class NoDisponible(Exception):
    pass


HABILITADO = True


def configuracion():
    if not HABILITADO:
        return {}
    perfiles = archivo().copy()
    try:
        _, activo = perfil_ia.leer()
        if activo:
            perfiles["deepseek"] = activo
        return perfiles
    except (sqlite3.Error, OSError, ValueError):
        raise NoDisponible("Configuración de IA inaccesible.") from None


def archivo():
    if not CONFIG.exists():
        return {}
    try:
        perfiles = json.loads(CONFIG.read_text(encoding="utf-8"))
        if not isinstance(perfiles, dict):
            raise ValueError
        for nombre, p in perfiles.items():
            if not re.fullmatch(r"[a-z0-9_-]{1,32}", nombre) or nombre == "reglas":
                raise ValueError
            url = urlsplit(p["base"])
            if (not url.hostname or url.username is not None or url.query or url.fragment
                    or not url.path.rstrip("/").endswith("/v1")
                    or not isinstance(p["modelo"], str) or not p["modelo"].strip()
                    or not 1 <= int(p.get("timeout", 25)) <= 90):
                raise ValueError
            if url.scheme != "https" and not (url.scheme == "http" and local(url)):
                raise ValueError
            _ = url.port
            if "clave_env" in p and not re.fullmatch("[A-Z][A-Z0-9_]+", p["clave_env"]):
                raise ValueError
        return perfiles
    except (OSError, ValueError, AttributeError, KeyError, TypeError, OverflowError):
        raise NoDisponible("Configuración del servicio inválida.") from None


def local(url):
    return url.hostname in ("127.0.0.1", "localhost", "::1")


def nombre_modelo(llamadas):
    modelo = llamadas[-1].get("modelo") if llamadas else None
    return "DeepSeek Flash" if modelo == "deepseek-flash" else modelo or "Servicio externo"


def opciones():
    try:
        return [dict(id=k, modelo=p["modelo"], externo=not local(urlsplit(p["base"])))
                for k, p in configuracion().items()]
    except NoDisponible:
        return []


def solicitar(nombre, instrucciones, pregunta, esquema, *, registro=None):
    p = configuracion().get(nombre)
    if not p:
        raise NoDisponible("Servicio sin configurar.")
    try:
        clave = perfil_ia.clave(p)
    except ValueError:
        raise NoDisponible("No se pudo leer la credencial del proveedor.") from None
    return completar(p, clave, instrucciones, pregunta, esquema, registro=registro)


def cabeceras(clave):
    headers = {"Content-Type": "application/json"}
    if clave:
        headers["Authorization"] = "Bearer " + clave
    return headers


def modelos(p, clave):
    url = urlsplit(p["base"])
    try:
        args = dict(host=url.hostname, port=url.port, timeout=12)
        conexion = (http.client.HTTPSConnection(**args, context=ssl.create_default_context())
                    if url.scheme == "https" else http.client.HTTPConnection(**args))
        try:
            conexion.request("GET", url.path.rstrip("/")+"/models", headers=cabeceras(clave))
            res = conexion.getresponse()
            if res.status != 200:
                raise NoDisponible(f"No se pudo listar modelos (HTTP {res.status}). Puedes escribir el ID.")
            raw = res.read(2097153)
        finally:
            conexion.close()
        if len(raw)>2097152:
            raise ValueError
        ids = sorted({x["id"] for x in json.loads(raw)["data"] if isinstance(x,dict)
                      and isinstance(x.get("id"),str) and x["id"] != clave
                      and re.fullmatch(r"[a-zA-Z0-9._:/@+-]{1,180}", x["id"])})
        if not ids:
            raise ValueError
        return ids
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, RecursionError):
        raise NoDisponible("Catálogo no disponible. Puedes escribir el ID del modelo.") from None


def completar(p, clave, instrucciones, pregunta, esquema, *, registro=None):
    url = urlsplit(p["base"])
    if ("clave_env" in p or "cifrado" in p) and not clave:
        raise NoDisponible("Falta la credencial del proveedor.")
    headers = cabeceras(clave)
    cuerpo = dict(model=p["modelo"], stream=False, messages=[
        dict(role="system", content=instrucciones), dict(role="user", content=pregunta)])
    if p.get("esquema", False):
        cuerpo["response_format"] = {"type": "json_schema", "json_schema": {
            "name": "consulta_obra", "strict": True, "schema": esquema}}
    elif p.get("json", True):
        cuerpo["response_format"] = {"type": "json_object"}
    if p.get("thinking") == "disabled":
        cuerpo["thinking"] = {"type": "disabled"}
    if p.get("limitar_tokens", True):
        cuerpo["max_tokens"] = 768 if registro is not None else 192
    try:
        args = dict(host=url.hostname, port=url.port, timeout=int(p.get("timeout", 25)))
        conexion = (http.client.HTTPSConnection(**args, context=ssl.create_default_context())
                    if url.scheme == "https" else http.client.HTTPConnection(**args))
        try:
            conexion.request("POST", url.path.rstrip("/") + "/chat/completions",
                             json.dumps(cuerpo).encode(), headers)
            res = conexion.getresponse()
            if res.status != 200:
                raise NoDisponible("Servicio no disponible.")
            raw = res.read(65537)
        finally:
            conexion.close()
        if len(raw) > 65536:
            raise ValueError
        respuesta = json.loads(raw)
        mensaje = respuesta["choices"][0]["message"]["content"]
        if not isinstance(mensaje, str):
            raise ValueError
        resultado = json.loads(mensaje)
        if registro is not None:
            registro.append(dict(id=respuesta.get("id"), modelo=respuesta.get("model", p["modelo"]),
                                 tokens=respuesta.get("usage", {}).get("total_tokens")))
        return resultado
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, AttributeError,
            TypeError, RecursionError, OverflowError):
        raise NoDisponible("El servicio no respondió con un plan válido.") from None
