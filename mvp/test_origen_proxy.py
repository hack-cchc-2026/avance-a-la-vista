import os
import unittest
from unittest.mock import patch

from iniciar import origen_permitido


class OrigenProxy(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_local_por_defecto(self):
        self.assertTrue(origen_permitido('localhost:8765', 'http://localhost:8765'))
        self.assertTrue(origen_permitido('127.0.0.1', None))
        self.assertFalse(origen_permitido('obra.example', None))
        self.assertFalse(origen_permitido('localhost', 'https://obra.example'))

    @patch.dict(os.environ, {'ODINIA_HOST': 'obra.example'}, clear=True)
    def test_exige_host_y_origen_https_configurados(self):
        self.assertFalse(origen_permitido('obra.example', None))
        os.environ['ODINIA_ORIGIN'] = 'https://obra.example/'
        self.assertTrue(origen_permitido('obra.example', 'https://obra.example'))
        self.assertTrue(origen_permitido('obra.example', None))
        self.assertFalse(origen_permitido('obra.example', 'https://otra.example'))
        self.assertFalse(origen_permitido('otra.example', None))
        self.assertFalse(origen_permitido('obra.example', 'null'))
        os.environ['ODINIA_ORIGIN'] = 'http://obra.example'
        self.assertFalse(origen_permitido('obra.example', 'http://obra.example'))
