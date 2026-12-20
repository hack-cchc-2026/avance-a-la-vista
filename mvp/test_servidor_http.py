"""Reinicio con una consulta sintética retenida entre dos eventos HTTP."""
import http.client
from pathlib import Path
import os
import socket
import subprocess
import sys
import time
import unittest

SERVICIO = """
import sys
from iniciar import Local
import iniciar
from servidor_http import Servidor

def flujo():
    yield b'primero\\n'
    sys.stdin.readline()
    yield b'ultimo\\n'

def atender(*args):
    return 200, 'application/x-ndjson', flujo(), None, None

iniciar.atender = atender
with Servidor(('127.0.0.1', int(sys.argv[1])), Local) as servidor:
    print(servidor.server_port, flush=True)
    servidor.servir(float(sys.argv[2]))
"""


@unittest.skipUnless(os.name == "posix", "Se requiere SIGTERM de POSIX")
class Reinicio(unittest.TestCase):
    def consulta(self, puerto=0, limite=120):
        proceso = subprocess.Popen(
            [sys.executable, "-c", SERVICIO, str(puerto), str(limite)],
            cwd=Path(__file__).resolve().parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        )
        self.addCleanup(proceso.stdout.close)
        self.addCleanup(proceso.stdin.close)
        self.addCleanup(proceso.wait, timeout=5)
        self.addCleanup(proceso.kill)
        puerto = int(proceso.stdout.readline())
        cliente = http.client.HTTPConnection("127.0.0.1", puerto, timeout=5)
        self.addCleanup(cliente.close)
        cliente.request("POST", "/api/chat/eventos", b"{}", {"Content-Type": "application/json"})
        respuesta = cliente.getresponse()
        self.addCleanup(respuesta.close)
        self.assertEqual(respuesta.readline(), b"primero\n")
        proceso.terminate()
        return proceso, puerto, respuesta

    def test_deja_de_aceptar_y_termina_el_flujo_antes_de_reiniciar(self):
        proceso, puerto, respuesta = self.consulta()
        fin = time.monotonic() + 4
        while time.monotonic() < fin:
            try:
                with socket.create_connection(("127.0.0.1", puerto), timeout=1):
                    time.sleep(0.02)
            except ConnectionRefusedError:
                break
        else:
            self.fail("El servidor sigue aceptando conexiones")
        self.assertIsNone(proceso.poll())
        proceso.stdin.write(b"continuar\n")
        proceso.stdin.flush()
        self.assertEqual(respuesta.read(), b"ultimo\n")
        self.assertEqual(proceso.wait(timeout=5), 0)

        nuevo, _, respuesta = self.consulta(puerto)
        nuevo.stdin.close()
        self.assertEqual(respuesta.read(), b"ultimo\n")
        self.assertEqual(nuevo.wait(timeout=5), 0)

    def test_no_espera_indefinidamente_si_el_proveedor_se_bloquea(self):
        proceso, _, respuesta = self.consulta(limite=0.1)
        self.assertEqual(proceso.wait(timeout=5), 0)
        self.assertEqual(respuesta.read(), b"")
