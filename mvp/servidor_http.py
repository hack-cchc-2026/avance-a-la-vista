"""Cierre ordenado de las consultas HTTP de ambos lanzadores."""
from http.server import ThreadingHTTPServer
import logging
import signal
import threading


class Servidor(ThreadingHTTPServer):
    # Los hilos siguen siendo daemon para poder salir si el proveedor queda bloqueado.
    timeout = 0.2

    def __init__(self, direccion, manejador):
        super().__init__(direccion, manejador)
        self._parando = False
        self._condicion = threading.Condition()
        self._activas = 0

    def _detener(self, signo, marco):
        # El manejador corre en el hilo principal. No tomar locks ni llamar a shutdown aquí.
        self._parando = True

    def process_request(self, request, client_address):
        if self._parando:
            self.shutdown_request(request)
            return
        # Contar antes de lanzar el hilo, incluso si SIGTERM llega mientras arranca.
        with self._condicion:
            self._activas += 1
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._terminar()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._terminar()

    def _terminar(self):
        with self._condicion:
            self._activas -= 1
            self._condicion.notify_all()

    def servir(self, limite=120):
        anteriores = {s: signal.signal(s, self._detener) for s in (signal.SIGTERM, signal.SIGINT)}
        try:
            while not self._parando:
                self.handle_request()
            self.server_close()
            with self._condicion:
                if not self._condicion.wait_for(lambda: self._activas == 0, timeout=limite):
                    logging.warning("Fin del plazo de cierre con %d solicitudes activas", self._activas)
        finally:
            for signo, anterior in anteriores.items():
                signal.signal(signo, anterior)
