"""Chat de terminal contra la misma API local que usa el navegador."""
import http.client
import json
from getpass import getpass
import sys


def pedir(cookie,datos=None,ruta=None):
    con = http.client.HTTPConnection("127.0.0.1", 8765, timeout=150)
    try:
        if datos is None:
            con.request("GET", "/api/estado", headers={"Cookie":cookie})
        else:
            con.request("POST", ruta or "/api/controller", json.dumps(datos),
                        {"Content-Type":"application/json","Cookie":cookie})
        res = con.getresponse()
        objeto = json.loads(res.read())
        if res.status != 200:
            raise ValueError(objeto["error"])
        if ruta=="/api/gestion/entrar":
            return res.getheader("Set-Cookie").split(";",1)[0]
        return objeto
    finally:
        con.close()


def conversar(cookie):
    previas, ensayo = [], None
    print("OdinIA · El servicio externo recibe las preguntas y datos sintéticos. Escribe /salir para terminar.")
    while True:
        try:
            pregunta = input("Tú > ").strip()
            if pregunta == "/salir":
                return
            if not pregunta:
                continue
            panel = pedir(cookie)
            if ensayo != panel["estado"]["ronda"]:
                previas = []
                ensayo = panel["estado"]["ronda"]
            r = pedir(cookie,dict(modo="chat", pregunta=pregunta, previas=previas[-6:], version=panel["version"]))
            previas.append(pregunta)
            for paso in r["pasos"]:
                print("Herramientas", json.dumps(paso, ensure_ascii=False))
            print("OdinIA >", r["texto"])
            print("Cálculo", (r["operacion"] or {}).get("motor"), "· Cierre", r["version"])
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
