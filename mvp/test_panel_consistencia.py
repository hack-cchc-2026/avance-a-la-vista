"""El panel administrativo lee únicamente los informes agregados de AG27."""

import unittest
from unittest.mock import patch

import consistencia
import test_gestion


class PanelConsistencia(unittest.TestCase):
    def setUp(self):
        self.app = test_gestion.Gestion()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.api = self.app.api

    def test_solo_agregados_del_almacen_temporal(self):
        self.assertEqual(self.api("consistencia"), {"informes": []})
        intento = dict(tarea="alza", fases=dict.fromkeys(consistencia.FASES, True),
                       ms=123, tokens=100, usd=None, proveedor=False)
        consistencia.guardar([consistencia.lote("simulado", "qa-local", "normal", [intento] * 5)])
        informe, = self.api("consistencia")["informes"]
        self.assertEqual(informe["total"]["pass5"], 100)
        self.assertEqual(informe["total"]["intentos"], 5)
        self.assertNotIn("intentos", informe)
        self.assertNotIn("proveedor", informe)

    @patch("consistencia.leer")
    def test_lectura_exclusiva_sin_modificar_perfil(self, leer):
        leer.return_value = {"informes": []}
        with patch("perfil_ia.operar") as perfil, patch("gateway.turno") as proveedor:
            self.assertEqual(self.api("consistencia"), {"informes": []})
            self.api("consistencia", {"accion": "guardar"}, 404)
            perfil.assert_not_called()
            proveedor.assert_not_called()
            leer.assert_called_once_with()

    @patch("consistencia.leer")
    def test_no_abre_informes_para_otras_cuentas(self, leer):
        for rol in ("lector", "editor"):
            self.api("entrar", self.app.alta)
            u = dict(usuario=rol, nombre=rol, clave="prueba privada", rol=rol, activa=True, obras=[])
            self.api("usuario", u)
            self.api("entrar", u)
            self.api("consistencia", code=403)
        self.app.cookie = ""
        self.api("consistencia", code=401)
        leer.assert_not_called()

    @patch("consistencia.leer")
    def test_revocacion_durante_la_lectura(self, leer):
        def revocar():
            self.api("salir", {})
            return {"informes": ["reservado"]}

        leer.side_effect = revocar
        self.assertNotIn("reservado", str(self.api("consistencia", code=401)))
        leer.assert_called_once_with()

    @patch("consistencia.leer", side_effect=OSError("ruta privada"))
    def test_error_sin_datos_internos(self, leer):
        self.assertNotIn("ruta privada", str(self.api("consistencia", code=503)))
