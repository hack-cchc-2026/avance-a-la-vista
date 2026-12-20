"""Gateway de solo lectura. La URL, el modelo y la clave los controla el servidor."""
from dataclasses import dataclass
import http.client
import json
import math
import sqlite3
import contexto_agente
import observabilidad
import perfil_ia
import resguardo
from pathlib import Path
import re
import ssl
import time
from urllib.parse import urlsplit

CONFIG = Path(__file__).resolve().parent / ".local" / "proveedores.json"


class NoDisponible(Exception):
    pass


@dataclass(frozen=True)
class PerfilAutorizado:
    """Datos públicos que vio la persona al autorizar una consulta de obra."""
    id: str
    modelo: str
    externo: bool


class PerfilCambiado(Exception):
    """El destino ya no coincide con la autorización de este turno."""


class InterrupcionProveedor(NoDisponible):
    """Transporte interrumpido. No repetir automáticamente el POST."""


class LimiteProveedor(InterrupcionProveedor):
    """El proveedor rechazó la llamada por cuota o frecuencia."""


class RechazoProveedor(NoDisponible):
    """La API rechazó la solicitud sin indicar un fallo transitorio."""


def _estado_http(estado, mensaje):
    if estado == 429:
        raise LimiteProveedor("El proveedor limitó las consultas.")
    if estado == 408 or 500 <= estado < 600:
        raise InterrupcionProveedor("Servicio temporalmente interrumpido.")
    if estado != 200:
        raise RechazoProveedor(mensaje)


HABILITADO = True
# Planificar, elegir una herramienta y redactar cifras ya calculadas no exige razonamiento extenso.
RAZONADOR = re.compile(r"(?:.*/)?gpt-[5-9](?:[.-]|$)", re.I)
_sin_esfuerzo = set()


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


def _perfil(nombre):
    if isinstance(nombre, PerfilAutorizado):
        # Comprobar la misma configuración que se usará para enviar cada solicitud.
        p = configuracion().get(nombre.id)
        if (not p or nombre.modelo != p["modelo"]
                or nombre.externo != (not local(urlsplit(p["base"])))):
            raise PerfilCambiado()
    else:
        p = configuracion().get(nombre)
    if not p:
        raise NoDisponible("Servicio sin configurar.")
    try:
        clave = perfil_ia.clave(p)
    except ValueError:
        raise NoDisponible("No se pudo leer la credencial del proveedor.") from None
    if ("clave_env" in p or "cifrado" in p) and not clave:
        raise NoDisponible("Falta la credencial del proveedor.")
    return p, clave


def solicitar(nombre, instrucciones, pregunta, esquema, *, registro=None):
    p, clave = _perfil(nombre)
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
            _estado_http(res.status, f"No se pudo listar modelos (HTTP {res.status}). Puedes escribir el ID.")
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
    except (OSError, http.client.HTTPException):
        raise InterrupcionProveedor("Catálogo temporalmente inaccesible.") from None
    except (ValueError, KeyError, TypeError, RecursionError):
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
        respuesta = _enviar(url, headers, json.dumps(cuerpo).encode(), int(p.get("timeout", 25)))
        mensaje = respuesta["choices"][0]["message"]["content"]
        if not isinstance(mensaje, str):
            raise ValueError
        resultado = json.loads(mensaje)
        if registro is not None:
            _registrar(registro, respuesta, p, clave)
        return resultado
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, AttributeError,
            TypeError, RecursionError, OverflowError):
        raise NoDisponible("El servicio no respondió con un plan válido.") from None


def _enviar(url, headers, cuerpo, timeout):
    clave = headers.get("Authorization", "").removeprefix("Bearer ")
    if clave and resguardo.contiene_credencial(json.loads(cuerpo),clave):
        raise ValueError("Credencial en el cuerpo de la solicitud.")
    args = dict(host=url.hostname, port=url.port, timeout=timeout)
    conexion = (http.client.HTTPSConnection(**args, context=ssl.create_default_context())
                if url.scheme == "https" else http.client.HTTPConnection(**args))
    try:
        conexion.request("POST", url.path.rstrip("/") + "/chat/completions", cuerpo, headers)
        res = conexion.getresponse()
        _estado_http(res.status, "Servicio no disponible.")
        raw = res.read(65537)
    except (OSError, http.client.HTTPException):
        raise InterrupcionProveedor("Servicio temporalmente interrumpido.") from None
    finally:
        conexion.close()
    if len(raw) > 65536:
        raise ValueError
    respuesta = json.loads(raw, object_pairs_hook=_objeto)
    if resguardo.contiene_credencial(respuesta.get("choices"),clave):
        raise ValueError("Credencial en el contenido del proveedor.")
    return respuesta


def _registrar(registro, respuesta, perfil, clave):
    """Solo metadatos acotados, nunca argumentos, mensajes ni cuerpos de error."""
    def seguro(valor):
        return (isinstance(valor, str) and re.fullmatch(r"[a-zA-Z0-9._:/@+-]{1,180}", valor)
                and not (clave and clave in valor))

    modelo, identidad = respuesta.get("model"), respuesta.get("id")
    uso = respuesta.get("usage")
    tokens = uso.get("total_tokens") if isinstance(uso, dict) else None
    registro.append(dict(id=identidad if seguro(identidad) else None,
                         modelo=modelo if seguro(modelo) else perfil["modelo"],
                         tokens=tokens if type(tokens) is int and 0 <= tokens < 2**31 else None))


def _nombre(valor):
    if not isinstance(valor, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", valor):
        raise ValueError
    return valor


def _catalogo(herramientas):
    if not isinstance(herramientas, list) or len(herramientas) > 128:
        raise ValueError
    nombres = set()
    for h in herramientas:
        f = h["function"]
        nombre = _nombre(f["name"])
        if (h["type"] != "function" or nombre in nombres or
                f.get("parameters", {"type": "object"}).get("type") != "object"):
            raise ValueError
        nombres.add(nombre)
    return nombres


def _objeto(pares):
    # Evita que dos intérpretes usen valores distintos para un argumento repetido.
    datos = dict(pares)
    if len(datos) != len(pares):
        raise ValueError
    return datos


def _asistente(mensaje, usados, disponibles=None):
    texto = mensaje.get("content")
    llamadas = mensaje.get("tool_calls")
    if (mensaje.get("role") != "assistant" or mensaje.get("refusal")
            or (texto is not None and not isinstance(texto, str))):
        raise ValueError
    normalizado = dict(role="assistant", content=texto)
    if llamadas is None or llamadas == []:
        if not texto or not texto.strip():
            raise ValueError
        return normalizado
    if not isinstance(llamadas, list) or len(llamadas) > 32:
        raise ValueError
    normalizado["tool_calls"] = []
    for llamada in llamadas:
        identidad = llamada["id"]
        f = llamada["function"]
        nombre = _nombre(f["name"])
        argumentos = f["arguments"]
        if (llamada["type"] != "function" or not isinstance(identidad, str)
                or not re.fullmatch(r"[a-zA-Z0-9._:-]{1,256}", identidad) or identidad in usados
                or (disponibles is not None and nombre not in disponibles)
                or not isinstance(argumentos, str) or len(argumentos.encode()) > 16384):
            raise ValueError
        datos = json.loads(argumentos, object_pairs_hook=_objeto)
        if not isinstance(datos, dict):
            raise ValueError
        resguardo.exigir_publico(datos)
        json.dumps(datos, allow_nan=False)
        usados.add(identidad)
        normalizado["tool_calls"].append(dict(id=identidad, type="function",
                                               function=dict(name=nombre, arguments=argumentos)))
    return normalizado


def _historial(mensajes):
    if not isinstance(mensajes, list) or not 1 <= len(mensajes) <= 256:
        raise ValueError
    pendientes, usados, historial = set(), set(), []
    for m in mensajes:
        rol = m["role"]
        # Un mensaje que excede el techo del transporte nunca es elegible para compactación.
        if isinstance(m.get("content"), str) and len(m["content"].encode()) > 524288:
            raise ValueError
        if rol == "tool":
            identidad = m["tool_call_id"]
            if identidad not in pendientes or not isinstance(m["content"], str):
                raise ValueError
            pendientes.remove(identidad)
            historial.append(dict(role=rol, tool_call_id=identidad, content=m["content"]))
            continue
        if pendientes:
            raise ValueError
        if rol == "assistant":
            mensaje = _asistente(m, usados)
            pendientes.update(x["id"] for x in mensaje.get("tool_calls", []))
        elif rol in ("system", "developer", "user") and isinstance(m["content"], str):
            mensaje = dict(role=rol, content=m["content"])
        else:
            raise ValueError
        historial.append(mensaje)
    if pendientes:
        raise ValueError
    return historial, usados


def turno(nombre, mensajes, herramientas, *, registro=None, timeout=25, archivo=None):
    """Realiza un turno nativo de Chat Completions. El harness decide y ejecuta las herramientas."""
    p, fase = {}, "configuracion"
    inicial = len(registro) if registro is not None else 0

    def fallo():
        if registro is None:
            return
        if len(registro) == inicial:
            registro.append(dict(id=None, modelo=p.get("modelo"), tokens=None))
        registro[-1]["error"] = fase

    try:
        p, clave = _perfil(nombre)
        fase = "solicitud"
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError
        disponibles = _catalogo(herramientas)
        historial, usados = _historial(mensajes)
        cuerpo = dict(model=p["modelo"], messages=historial, stream=False)
        if herramientas:
            cuerpo.update(tools=herramientas, tool_choice="auto")
        if p.get("thinking") == "disabled":
            cuerpo["thinking"] = {"type": "disabled"}
        medidas = contexto_agente.preparar(p, cuerpo, archivo)
        if medidas["abreviadas"]:
            disponibles = _catalogo(cuerpo.get("tools", []))
        raw = contexto_agente.serializar(cuerpo).encode()
        if len(raw) > 524288:
            raise ValueError
        fase = "transporte"
        url, espera = urlsplit(p["base"]), min(timeout, int(p.get("timeout", 25)))
        destino = (p["base"], p["modelo"])
        if RAZONADOR.match(p["modelo"]) and destino not in _sin_esfuerzo:
            inicio = time.monotonic()
            try:
                respuesta = _enviar(url, cabeceras(clave), contexto_agente.serializar(
                    dict(cuerpo, reasoning_effort="low")).encode(), espera)
            except RechazoProveedor:
                # Algunos proveedores compatibles no admiten el parámetro. Seguir sin él desde ahora.
                espera = max(1, espera - (time.monotonic() - inicio))
                respuesta = _enviar(url, cabeceras(clave), raw, espera)
                _sin_esfuerzo.add(destino)
        else:
            respuesta = _enviar(url, cabeceras(clave), raw, espera)
        fase = "respuesta"
        observabilidad.presupuesto(medidas, respuesta.get("usage"))
        if registro is not None:
            _registrar(registro, respuesta, p, clave)
        opciones = respuesta["choices"]
        if not isinstance(opciones, list) or len(opciones) != 1:
            raise ValueError
        opcion = opciones[0]
        mensaje = _asistente(opcion["message"], usados, disponibles)
        fin = "tool_calls" if "tool_calls" in mensaje else "stop"
        if opcion.get("finish_reason", fin) != fin:
            raise ValueError
        return mensaje
    except (NoDisponible, contexto_agente.SinEspacio):
        fallo()
        raise
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, AttributeError,
            TypeError, RecursionError, OverflowError):
        fallo()
        raise NoDisponible("Turno inválido o incompleto del proveedor.") from None
