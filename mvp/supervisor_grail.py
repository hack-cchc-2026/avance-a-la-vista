"""Supervisión de los escritores locales. Cada escritor conserva su exclusión SQLite."""
import logging
import os
from pathlib import Path
import subprocess
import sys
import threading
import time


# Las consultas fuera del servidor pueden usar un proyector externo.
# Solo los lanzadores conocen la configuración explícita de este proceso.
habilitado = None


def configurar(activar):
    global habilitado
    habilitado = activar
    return Supervisor(activar)


class Supervisor:
    def __init__(self, habilitado):
        self.habilitado = habilitado
        self._lock = threading.Lock()
        self._fin = threading.Event()
        self._procesos = {}
        self._reintento = {}
        self._hilo = None

    def abrir(self, script="proyector.py"):
        if not self.habilitado:
            return
        if script not in ("proyector.py", "grail_obras.py"):
            raise ValueError("Escritor desconocido.")
        with self._lock:
            if self._fin.is_set() or script in self._procesos:
                return
            self._arrancar(script)
            if self._hilo is None:
                self._hilo = threading.Thread(target=self._vigilar, daemon=True)
                self._hilo.start()

    def _arrancar(self, script):
        entorno = os.environ.copy()
        for nombre in ("DEEPSEEK_KEY", "OPENAI_API_KEY"):
            entorno.pop(nombre, None)
        try:
            proceso = subprocess.Popen([sys.executable, "-B", script],
                                       cwd=Path(__file__).resolve().parent, env=entorno)
        except OSError:
            logging.warning("GRAIL · No se pudo iniciar %s. Se reintentará.", script)
            proceso = None
        self._procesos[script] = proceso
        # Limita los reinicios si otro servidor ya tiene el bloqueo de escritura.
        self._reintento[script] = time.monotonic() + 10

    def _vigilar(self):
        while not self._fin.wait(2):
            self._revisar()

    def _revisar(self):
        with self._lock:
            if self._fin.is_set():
                return
            for script, proceso in self._procesos.items():
                if (proceso is None or proceso.poll() is not None) and time.monotonic() >= self._reintento[script]:
                    logging.warning("GRAIL · Reiniciando %s", script)
                    self._arrancar(script)

    def estado(self):
        with self._lock:
            if self._fin.is_set() or not self._procesos:
                return "inactivo"
            if any(p is None or p.poll() is not None for p in self._procesos.values()):
                return "recuperando"
            return "activo"

    def cerrar(self):
        self._fin.set()
        with self._lock:
            procesos = list(self._procesos.values())
        if self._hilo:
            self._hilo.join()
        for proceso in procesos:
            if proceso is not None and proceso.poll() is None:
                proceso.terminate()
                try:
                    proceso.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proceso.kill()
                    proceso.wait()
