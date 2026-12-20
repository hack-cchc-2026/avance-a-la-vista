"""Chat de terminal contra la misma API local que usa el navegador."""
import http.client
import json
from getpass import getpass
import sys
from uuid import uuid4


def pedir(cookie,datos=None,ruta=None):
    con = http.client.HTTPConnection("127.0.0.1", 8765, timeout=150)
    try:
        if datos is None:
            con.request("GET", "/api/estado", headers={"Cookie":cookie})
        else:
            con.request("POST", ruta or "/api/chat/eventos", json.dumps(datos),
                        {"Content-Type":"application/json","Cookie":cookie})
        res = con.getresponse()
        if datos is not None and ruta is None and res.status==200:
            for linea in res:
                evento = json.loads(linea)
                if evento["tipo"]=="error":
                    raise ValueError(evento["error"])
                if evento["tipo"]=="resultado" and evento.get("nativo"):
                    return evento
            raise ValueError("La conexión terminó sin un resultado del agente.")
        objeto = json.loads(res.read())
        if res.status != 200:
            raise ValueError(objeto["error"])
        if ruta=="/api/gestion/entrar":
            return res.getheader("Set-Cookie").split(";",1)[0]
        return objeto
    finally:
        con.close()


def conversar(cookie):
    hilo = str(uuid4())
    print("Odin Agent · El servicio externo recibe las preguntas y datos sintéticos. Escribe /salir para terminar.")
    while True:
        try:
            pregunta = input("Tú > ").strip()
            if pregunta == "/salir":
                return
            if not pregunta:
                continue
            panel = pedir(cookie)
            if input("¿Autorizar el envío de la pregunta, contexto y datos del cierre al modelo? [s/N] ").strip().lower() != "s":
                continue
            r = pedir(cookie,dict(modo="chat", pregunta=pregunta, hilo=hilo, consentimiento=True, version=panel["version"]))
            for paso in r["pasos"]:
                print("Herramientas", json.dumps(paso, ensure_ascii=False))
            print("Odin Agent >", r["texto"])
            print("Cierre", r["version"])
            print("Consultas", len(r["llamadas"]))
        except (KeyboardInterrupt, EOFError):
            return
        except (ValueError, OSError, http.client.HTTPException) as error:
            print(error, file=sys.stderr)


if __name__ == "__main__":
    try:
        cookie = pedir("",dict(usuario=input("Usuario > "),clave=getpass("Contraseña > ")),"/api/gestion/entrar")
        try:
            conversar(cookie)
        finally:
            pedir(cookie,{},"/api/gestion/salir")
    except (ValueError, OSError, http.client.HTTPException) as error:
        print(error, file=sys.stderr)
    except (KeyboardInterrupt, EOFError):
        pass
