"""Recuperación y aislamiento del escritor, sin arrancar servicios de usuario."""
from unittest import TestCase
from unittest.mock import Mock, patch

from supervisor_grail import Supervisor


class Supervision(TestCase):
    @patch("supervisor_grail.subprocess.Popen")
    def test_no_activar_sin_permiso(self, crear):
        s = Supervisor(False)
        s.abrir()
        s._revisar()
        self.assertEqual(s.estado(), "inactivo")
        s.cerrar()
        crear.assert_not_called()

    @patch("supervisor_grail.threading.Thread")
    @patch("supervisor_grail.time.monotonic")
    @patch("supervisor_grail.subprocess.Popen")
    def test_una_instancia_reintenta_y_cierra(self, crear, reloj, hilo):
        demo, cartera, reemplazo = (Mock() for _ in range(3))
        for proceso in (demo, cartera, reemplazo):
            proceso.poll.return_value = None
        reloj.return_value = 1
        crear.side_effect = [demo, cartera, OSError("error privado"), reemplazo]
        s = Supervisor(True)
        s.abrir()
        s.abrir()
        s.abrir("grail_obras.py")
        self.assertEqual(crear.call_count, 2)
        self.assertEqual(hilo.call_count, 1)
        self.assertEqual(s.estado(), "activo")
        demo.poll.return_value = 1
        s._revisar()
        self.assertEqual(crear.call_count, 2)
        self.assertEqual(s.estado(), "recuperando")
        with self.assertLogs(level="WARNING") as mensajes:
            reloj.return_value = 11
            s._revisar()
            self.assertEqual(s.estado(), "recuperando")
            reloj.return_value = 21
            s._revisar()
        self.assertNotIn("privado", str(mensajes.output))
        self.assertEqual(s.estado(), "activo")
        s.cerrar()
        s.abrir()
        s._revisar()
        self.assertEqual(crear.call_count, 4)
        self.assertEqual(s.estado(), "inactivo")
        cartera.terminate.assert_called_once()
        reemplazo.terminate.assert_called_once()
        demo.terminate.assert_not_called()
