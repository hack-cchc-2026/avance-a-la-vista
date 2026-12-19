"""Inicia el panel P165 sobre el servidor local de OdinIA."""
import argparse
import contextlib
import importlib.util
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import threading
from urllib.parse import urlsplit
import webbrowser

BASE = Path(__file__).resolve().parent
MVP = BASE / "mvp"
PANEL = BASE / "frontend"
WEB = PANEL / "dist"
ASSET = re.compile(
    r"(?:p165[-\w.]*\.(?:js|css|webp|woff2|svg)|index\.html|licencias\.txt|"
    r"site\.webmanifest|favicon\.(?:svg|ico)|(?:apple-touch-icon|icon-\d+|maskable-\d+)\.png)"
)


def preparar_panel(recompilar):
    recursos = ("index.html", "p165.js", "p165.css")
    if not recompilar and all((WEB / archivo).is_file() for archivo in recursos):
        return
    npm = shutil.which("npm")
    if not npm:
        raise SystemExit("Instala Node.js 22.12 o posterior con npm para compilar el panel.")
    print("Preparando el panel React…", flush=True)
    entorno = os.environ.copy()
    for nombre in ("DEEPSEEK_KEY", "OPENAI_API_KEY", "SALIDA", "NODE_PATH"):
        entorno.pop(nombre, None)
    pasos = []
    if not (PANEL / "node_modules" / ".bin" / "tsc").exists() and not (
        PANEL / "node_modules" / ".bin" / "tsc.cmd"
    ).exists():
        pasos.append(["ci", "--include=dev", "--ignore-scripts", "--no-audit", "--no-fund"])
    pasos.append(["run", "build"])
    for paso in pasos:
        resultado = subprocess.run([npm, *paso], cwd=PANEL, env=entorno, check=False)
        if resultado.returncode:
            raise SystemExit("No se pudo compilar. Revisa los requisitos y la sección de instalación del README.")


def comparar(panel):
    """Leer otras dotaciones con el motor original, sin guardar ni invalidar el cierre."""
    import motor

    base = panel["calculo"]
    for opcion in base["escenarios"]:
        n = opcion["personas"]
        calculo = base if n == base["personas"] else motor.calcular(dict(panel["estado"], personas=n))
        cambio = motor.delta(base, calculo)
        opcion["impacto"] = {k: cambio[k] for k in ("utilidad", "dias", "refuerzo", "extension")}
        opcion["criticas"] = calculo["criticas"]
        # El motor elige una cadena en cada empate. Conservar los demás frentes
        # críticos y las fechas de P165 para explicar por qué un refuerzo no ayuda.
        cadena = {t["id"] for t in opcion["ruta"]}
        opcion["frentes"] = sorted((
            dict(id=p["id"], desde=p["desde"], hasta=p["proyectado"],
                 dias=p["duracion"], critica=p["critica"])
            for p in calculo["partidas"] if p["duracion"] and p["id"] not in cadena
            and (p["critica"] or p["id"] == "P165")
        ), key=lambda p: p["desde"])
    return panel


def servir_con_panel(original):
    """La API y los permisos los resuelve el motor en todas las vistas."""
    def atender(metodo, destino, cuerpo=b"", cabecera=""):
        ruta = urlsplit(destino).path
        if metodo == "GET":
            if ruta == "/operacion":
                return original("GET", "/", cuerpo, cabecera)
            nombre = "index.html" if ruta in ("/", "/demo") else ruta.removeprefix("/")
            if ASSET.fullmatch(nombre):
                recurso = WEB / nombre
                if recurso.is_file() and not recurso.is_symlink():
                    mime = mimetypes.guess_type(nombre)[0] or "application/octet-stream"
                    return 200, mime, recurso.read_bytes(), None, None
        respuesta = original(metodo, destino, cuerpo, cabecera)
        if ruta in {"/api/estado", "/api/aplicar", "/api/accion"} and respuesta[0] == 200:
            estado = comparar(json.loads(respuesta[2]))
            return 200, respuesta[1], json.dumps(estado, ensure_ascii=False).encode(), *respuesta[3:]
        return respuesta

    return atender


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--puerto", type=int, default=8768)
    parser.add_argument("--sin-navegador", action="store_true")
    parser.add_argument("--compilar", action="store_true", help="Volver a generar el panel React")
    parser.add_argument("--grail", action="store_true", help="Activar la memoria opcional")
    parser.add_argument("--bd-prueba", type=Path, help="Usar una base nueva y aislada en 18xxx")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--solo-local", action="store_true", help="Desactivar proveedores (predeterminado)")
    modo.add_argument("--habilitar-proveedor", action="store_true", help="Usar los perfiles de mvp/.local")
    args = parser.parse_args()
    if not 1 <= args.puerto <= 65535:
        parser.error("Puerto no válido.")
    if (18000 <= args.puerto < 19000) != bool(args.bd_prueba):
        parser.error("Los puertos 18xxx se reservan para --bd-prueba.")
    if args.bd_prueba:
        if args.habilitar_proveedor:
            parser.error("Las pruebas no admiten proveedores externos.")
        bd = args.bd_prueba.resolve()
        if bd.exists() or Path(str(bd) + ".gestion.sqlite3").exists():
            parser.error("La base de prueba debe ser nueva.")
    else:
        bd = BASE / ".local" / "ensayos.sqlite3"
    if args.grail and not importlib.util.find_spec("grail"):
        parser.error("Instala mvp/requisitos-grail.txt o inicia sin --grail.")
    os.umask(0o077)
    # Algunos sistemas registran JavaScript como texto plano y el navegador usa nosniff.
    mimetypes.add_type("text/javascript", ".js")
    mimetypes.add_type("text/css", ".css")
    preparar_panel(args.compilar)
    bd.parent.mkdir(parents=True, exist_ok=True)
    os.environ["OBRA_DB"] = str(bd)
    sys.path.insert(0, str(MVP))
    import gateway
    import gestion
    import seguimiento
    from mvp import iniciar as nativo

    if not args.habilitar_proveedor:
        gateway.configuracion = dict
    gestion.COOKIE = f"odinia_p165_{args.puerto}"
    nativo.atender = servir_con_panel(gestion.atender)
    procesos = []

    def abrir_grail(script="proyector.py"):
        if args.grail:
            entorno = os.environ.copy()
            for clave in ("DEEPSEEK_KEY", "OPENAI_API_KEY"):
                entorno.pop(clave, None)
            procesos.append(subprocess.Popen([sys.executable, "-B", script], cwd=MVP, env=entorno))

    url = f"http://127.0.0.1:{args.puerto}/"
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        with nativo.ThreadingHTTPServer(("127.0.0.1", args.puerto), nativo.Local) as servidor:
            gestion.preparar(abrir_grail)
            seguimiento.iniciar()
            abrir_grail("grail_obras.py")
            print(url, flush=True)
            if not args.sin_navegador:
                threading.Timer(0.4, webbrowser.open, args=(url,)).start()
            with contextlib.suppress(KeyboardInterrupt):
                servidor.serve_forever()
    finally:
        for memoria in procesos:
            if memoria.poll() is None:
                memoria.terminate()
                try:
                    memoria.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    memoria.kill()
                    memoria.wait()


if __name__ == "__main__":
    main()
