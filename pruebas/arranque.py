"""Validación aislada de los lanzadores. Ejecutar desde la raíz con Python, npm y Node."""
import contextlib
import http.cookiejar
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

RAIZ = Path(__file__).resolve().parents[1]


def copiar(destino):
    ignorar = shutil.ignore_patterns(
        "node_modules", "dist", ".local", ".grail", ".env*", ".21st", "__pycache__", "*.sqlite*"
    )
    for carpeta in ("frontend", "mvp", "confiabilidad", "pruebas/cortes-semanales"):
        shutil.copytree(RAIZ / carpeta, destino / carpeta, ignore=ignorar)
    shutil.copy2(RAIZ / "iniciar.py", destino)


def entorno():
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    for clave in ("DEEPSEEK_KEY", "OPENAI_API_KEY", "OBRA_DB", "SALIDA", "NODE_PATH"):
        env.pop(clave, None)
    return env


@contextlib.contextmanager
def servidor(raiz, nativo, db):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    origen = f"http://127.0.0.1:{puerto}/api/gestion"
    navegador = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
    )

    def api(ruta="", datos=None):
        req = urllib.request.Request(
            origen + ruta,
            json.dumps(datos).encode() if datos is not None else None,
            {"Content-Type": "application/json"},
        )
        with navegador.open(req, timeout=6) as respuesta:
            return json.load(respuesta)

    proceso = subprocess.Popen(
        [sys.executable, "-B", "iniciar.py", "--puerto", str(puerto), "--sin-navegador"],
        cwd=raiz / "mvp" if nativo else raiz,
        env=dict(entorno(), OBRA_DB=str(db)),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
    )
    try:
        limite = time.monotonic() + 20
        while proceso.poll() is None and time.monotonic() < limite:
            try:
                api()
                break
            except urllib.error.URLError:
                time.sleep(0.08)
        else:
            raise RuntimeError("No se inició el servidor de prueba.")
        yield api
    finally:
        proceso.terminate()
        salida, _ = proceso.communicate(timeout=10)
        if str(db) + ".gestion.sqlite3" not in salida:
            raise AssertionError("Falta el aviso de la cartera en el arranque.")


class Arranque(unittest.TestCase):
    def test_arranque(self):
        with tempfile.TemporaryDirectory(prefix="odinia-arranque-") as carpeta:
            raiz = Path(carpeta).resolve()
            copiar(raiz)
            panel = raiz / "frontend"
            dist = panel / "dist"

            def compilar(sin_node=False, exito=True):
                env = entorno()
                if sin_node:
                    env["PATH"] = str(raiz / "vacio")
                r = subprocess.run(
                    [sys.executable, "-B", "-c", "import iniciar; iniciar.preparar_panel(False)"],
                    cwd=raiz, env=env, encoding="utf-8", stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, timeout=180, check=False,
                )
                self.assertEqual(r.returncode == 0, exito, r.stdout[-600:])

            compilar()
            huella = dist / "huella.json"
            anterior = huella.stat().st_mtime_ns
            compilar(sin_node=True)
            self.assertEqual(anterior, huella.stat().st_mtime_ns)
            print("✓ Arranque limpio y reuso sin Node", flush=True)
            self.compartir(raiz)
            self.aislamiento(raiz)
            fuente = panel / "index.html"
            fuente.write_bytes(fuente.read_bytes().replace(b"<title>", b"<title>Prueba visible "))
            compilar(sin_node=True, exito=False)
            compilar()
            self.assertIn(b"Prueba visible", (dist / "index.html").read_bytes())
            marca = panel / "node_modules" / ".centinela"
            marca.touch()
            with (panel / "package-lock.json").open("ab") as f:
                f.write(b"\n")
            compilar()
            self.assertFalse(marca.exists(), "npm ci debe renovar las dependencias")
            compilar(sin_node=True)
            with (panel / "src" / "main.tsx").open("a") as f:
                f.write("\nconst __prueba = ;\n")
            compilar(exito=False)
            compilar(sin_node=True, exito=False)
            print("✓ Cambio visible, reinstalación por lockfile y rechazo de compilación fallida")

    def compartir(self, raiz):
        db = raiz / "aislada" / "obra.sqlite3"
        cuenta = dict(usuario="qa.arranque", clave=secrets.token_hex(20))
        partida = dict(codigo="P001", actividad="Prueba", unidad="un", cantidad=10,
                       precio=10, avance=3, real=30, pendiente=70, dias=3, pre=[])
        obra = dict(nombre="Prueba sintética", inicio="2030-01-10", termino="2030-01-15",
                    contrato=400, generales=15, partidas=[partida])
        with servidor(raiz, False, db) as api:
            self.assertTrue(api()["inicial"])
            api("/registro", dict(cuenta, nombre="Prueba de arranque"))
            inicial = api()
            self.assertFalse(inicial["demo"])
            self.assertFalse(inicial["flash"])
            self.assertEqual(inicial["obras"], [])
            api("/obra", dict(accion="guardar", obra=obra, corte="2030-01-11"))
            api("/demo", {})
            antes = api()
            oid = antes["obras"][0]["id"]
            cortes = api("/evolucion", dict(id=oid, revision=1))
            self.assertTrue(cortes["cortes"][0]["fuentes"])
        self.assertTrue(db.exists())
        self.assertTrue(Path(str(db) + ".gestion.sqlite3").exists())
        for nativo in (True, False):
            with servidor(raiz, nativo, db) as api:
                self.assertFalse(api()["inicial"])
                api("/entrar", cuenta)
                ahora = api()
                self.assertTrue(ahora["demo"])
                self.assertEqual(antes["yo"], ahora["yo"])
                self.assertEqual(antes["obras"], ahora["obras"])
                self.assertEqual(cortes, api("/evolucion", dict(id=oid, revision=1)))
        print("✓ React → nativo → React con OBRA_DB, roles, obra, historial, referencias y demo", flush=True)

    def aislamiento(self, raiz):
        base = raiz / "solo-pruebas.db"
        bd = str(base)
        env = dict(entorno(), OBRA_DB=str(raiz / "ignorada.db"))
        args = [sys.executable, "-B", "iniciar.py", "--puerto", "18833", "--sin-navegador"]
        def rechazar(*opciones):
            r = subprocess.run(args + list(opciones), cwd=raiz, env=env,
                               capture_output=True, timeout=10, check=False)
            self.assertEqual(r.returncode, 2)
        rechazar()
        rechazar("--bd-prueba", bd, "--habilitar-proveedor")
        (raiz / ".grail" / base.name).mkdir(parents=True)
        rechazar("--bd-prueba", bd)
        self.assertFalse(base.exists())
        self.assertFalse((raiz / "ignorada.db.gestion.sqlite3").exists())
        print("✓ Aislamiento de pruebas, memoria previa y bloqueo de proveedor", flush=True)


if __name__ == "__main__":
    unittest.main()
