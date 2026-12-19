"""Inicia el panel P165 sobre el servidor local de OdinIA."""
import argparse
import contextlib
import hashlib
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


def huellas(raiz, archivos):
    return {
        archivo.relative_to(raiz).as_posix(): hashlib.sha256(archivo.read_bytes()).hexdigest()
        for archivo in archivos
        if archivo.is_file() and not any(p.startswith(".") for p in archivo.relative_to(raiz).parts)
    }


def fuentes():
    archivos = [PANEL / nombre for nombre in (
        "index.html", "LICENCIAS.txt", "package.json", "package-lock.json", "tsconfig.json"
    )]
    archivos.extend(PANEL.glob("*.config.*"))
    for carpeta in ("src", "scripts", "public"):
        archivos.extend((PANEL / carpeta).rglob("*"))
    entradas = huellas(PANEL, archivos)
    ejemplos = BASE / "pruebas" / "cortes-semanales"
    for nombre, valor in huellas(ejemplos, ejemplos.glob("*.example.csv")).items():
        entradas["../pruebas/cortes-semanales/" + nombre] = valor
    return entradas


def panel_vigente(entradas):
    try:
        registro = json.loads((WEB / "huella.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(registro, dict) or entradas != registro.get("entradas"):
        return False
    recursos = huellas(WEB, (p for p in WEB.rglob("*") if p.name != "huella.json"))
    return {"index.html", "p165.js", "p165.css"} <= recursos.keys() and recursos == registro.get("recursos")


def preparar_panel(recompilar):
    entradas = fuentes()
    if not recompilar and panel_vigente(entradas):
        return
    npm = shutil.which("npm")
    if not npm:
        raise SystemExit("Instala Node.js 22.12 o posterior con npm para compilar el panel.")
    print("Preparando el panel React…", flush=True)
    entorno = os.environ.copy()
    for nombre in ("DEEPSEEK_KEY", "OPENAI_API_KEY", "SALIDA", "NODE_PATH"):
        entorno.pop(nombre, None)
    modulos = PANEL / "node_modules"
    marca = modulos / ".odinia-dependencias"
    requeridas = entradas["package.json"] + entradas["package-lock.json"]
    instaladas = marca.read_bytes() if marca.is_file() else b""
    if instaladas != requeridas.encode() or not any(
        (modulos / ".bin" / nombre).is_file() for nombre in ("tsc", "tsc.cmd")
    ):
        instalar = [npm, "ci", "--include=dev", "--ignore-scripts", "--no-audit", "--no-fund"]
        if subprocess.run(instalar, cwd=PANEL, env=entorno, check=False).returncode:
            raise SystemExit("No se pudieron instalar las dependencias fijadas. El panel no se iniciará.")
        marca.write_bytes(requeridas.encode())
    resultado = subprocess.run([npm, "run", "build"], cwd=PANEL, env=entorno, check=False)
    if resultado.returncode or not panel_vigente(fuentes()):
        raise SystemExit("La compilación falló o quedó desactualizada. El panel no se iniciará.")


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


def servir_con_panel(original, estado_servicios):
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
        if metodo == "GET" and ruta == "/api/version" and respuesta[0] == 200:
            version = json.loads(respuesta[2])
            version.update(estado_servicios())
            return 200, respuesta[1], json.dumps(version).encode(), *respuesta[3:]
        if ruta in {"/api/estado", "/api/aplicar", "/api/accion"} and respuesta[0] == 200:
            estado = comparar(json.loads(respuesta[2]))
            return 200, respuesta[1], json.dumps(estado, ensure_ascii=False).encode(), *respuesta[3:]
        return respuesta

    return atender


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, epilog="OBRA_DB admite una ruta absoluta para compartir la base con mvp/iniciar.py."
    )
    parser.add_argument("--puerto", type=int, default=8771)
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
    sys.path.insert(0, str(MVP))
    from mvp import iniciar as nativo

    if args.bd_prueba:
        if args.habilitar_proveedor:
            parser.error("Las pruebas no admiten proveedores externos.")
    bd = nativo.seleccionar_base(parser, integrada=True, prueba=args.bd_prueba)
    if args.grail and not importlib.util.find_spec("grail"):
        parser.error("Instala mvp/requisitos-grail.txt o inicia sin --grail.")
    os.umask(0o077)
    # Algunos sistemas registran JavaScript como texto plano y el navegador usa nosniff.
    mimetypes.add_type("text/javascript", ".js")
    mimetypes.add_type("text/css", ".css")
    preparar_panel(args.compilar)
    bd.parent.mkdir(parents=True, exist_ok=True)
    os.environ["OBRA_DB"] = str(bd)
    import gateway
    import gestion
    import seguimiento

    if not args.habilitar_proveedor:
        gateway.HABILITADO = False
    gestion.COOKIE = f"odinia_p165_{args.puerto}"
    procesos = []

    def estado_servicios():
        # Un proceso activo no garantiza que las fuentes de un corte se hayan verificado.
        grail = bool(procesos) and all(p.poll() is None for p in procesos)
        modelo = next((p["modelo"] for p in gateway.opciones() if p["id"] == "deepseek"), "")
        return dict(flash=gestion.flash_configurado(), modelo=modelo, grail=grail)

    nativo.atender = servir_con_panel(gestion.atender, estado_servicios)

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
