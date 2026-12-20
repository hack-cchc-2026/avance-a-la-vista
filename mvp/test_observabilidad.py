import json
import os
import stat
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import gateway
import harness
import herramienta_grail
import indice_grail
import observabilidad as traza
from test_harness import fin, llamadas, peticion
from test_indice_grail import doc


class Trazas(unittest.TestCase):
    def setUp(self):
        carpeta = TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.directorio = Path(carpeta.name)
        self.archivo = self.directorio / "calidad.sqlite3"
        ambiente = patch.dict(os.environ, ODINIA_TRAZAS=carpeta.name, ODINIA_E5="", ODINIA_RERANKER="")
        ambiente.start()
        self.addCleanup(ambiente.stop)
        self.peticion = llamadas(
            peticion("privado", "buscar_grail", consulta="dotación privado", entidad="privado", limite=1)
        )
        self.datos = [doc(i, "P165 dotación 8 personas secreto", "P165") for i in range(25, 0, -1)]

    def leer(self, consulta, limite, entidad):
        return indice_grail.recuperar("empresa", self.datos, consulta, "cascade", limite)

    def ejecutar(self, *respuestas, revisar=lambda: None):
        catalogo = {"buscar_grail": herramienta_grail.herramienta(self.leer, revisar)}
        with patch.object(gateway, "turno", side_effect=[self.peticion, *respuestas]):
            return list(harness.investigar("consulta privada", [], catalogo, lambda: None))[-1]

    def test_turno_real_con_modelo_simulado(self):
        r = self.ejecutar(fin("1200 personas [E1]."), fin("8 personas [E1]."))
        self.assertEqual(r["texto"], "8 personas [E1].")
        self.assertNotIn("candidatos", json.dumps(r))
        (registro,) = traza._almacen(self.directorio)
        self.assertEqual(registro["estado"], "validada")
        self.assertEqual(registro["citas"], ["E1"])
        self.assertEqual((registro["verificaciones"], registro["correcciones"]), (2, 1))
        self.assertEqual(len(registro["proveedor_ms"]), 3)
        (consulta,) = registro["consultas"]
        self.assertTrue(consulta["citada"])
        self.assertEqual(consulta["filas_vinculadas"], [1])
        self.assertEqual(consulta["total_candidatos"], 25)
        self.assertEqual(len(consulta["candidatos"]), traza.MAX_CANDIDATOS)
        primero = consulta["candidatos"][0]
        for k in ("fuente", "fragmento"):
            self.assertEqual(primero[k], consulta["seleccion"][0][k])
        self.assertGreater(primero["canales"]["bm25"]["puntaje"], 0)
        self.assertEqual(primero["canales"]["bm25"]["posicion"], 1)
        self.assertGreater(primero["rrf"], 0)
        self.assertGreaterEqual(registro["ms"], consulta["ms"])
        self.assertRegex(consulta["consulta"], r"^Q\d+$")
        self.assertRegex(consulta["filtros"]["entidad"], r"^P\d+$")
        self.assertEqual(stat.S_IMODE(self.archivo.stat().st_mode), 0o600)
        for valor in (
            "privado",
            "privada",
            "secreto",
            "personas",
            "memoria_obra",
            "P165",
            "empresa",
            "25#b0",
        ):
            self.assertNotIn(valor.encode(), self.archivo.read_bytes())

    def test_objetivo_con_solo_cita_no_valida_el_turno(self):
        resultado = {
            "suficiencia": [{"estado": "confirmada"}, {"estado": "solo_cita"}],
            "referencias": ["E1", "E2"],
            "pasos": [],
        }
        for cambios, esperado in [
            ({}, "sin_verificar"),
            ({"parcial": "rondas"}, "parcial"),
            ({"aclaracion": True}, "aclaracion"),
        ]:
            registro = traza._Turno().finalizar(resultado | cambios)
            self.assertEqual(registro["estado"], esperado)
            self.assertEqual(registro["confirmados"], 1)

    def test_error_y_revocacion_no_guardan_datos(self):
        with self.assertRaises(ValueError):
            self.ejecutar(gateway.NoDisponible())
        with self.assertRaises(PermissionError):
            self.ejecutar(revisar=unittest.mock.Mock(side_effect=[None, PermissionError("secreto")]))
        lectura, modelo = traza._almacen(self.directorio)
        self.assertEqual(lectura["fase_error"], "recuperacion")
        self.assertEqual(lectura["consultas"][0]["candidatos"], [])
        self.assertEqual(modelo["fase_error"], "generacion")
        self.assertNotIn(b"secreto", self.archivo.read_bytes())

    def test_opcional_y_acceso_restringido(self):
        with patch.dict(os.environ, ODINIA_TRAZAS=""):
            self.ejecutar(fin("Datos [E1]."))
        self.assertFalse(self.archivo.exists())
        self.directorio.chmod(0o755)
        with self.assertLogs("observabilidad", level="WARNING"):
            self.assertEqual(self.ejecutar(fin("Datos [E1]."))["texto"], "Datos [E1].")
        self.assertFalse(self.archivo.exists())
        self.directorio.chmod(0o700)
        self.archivo.symlink_to(self.directorio / "otro")
        with self.assertRaises(OSError):
            traza._almacen(self.directorio)
        self.assertFalse(self.archivo.exists())

    def test_demo_con_turnos_alternados(self):
        @traza.consulta
        def buscar(consulta):
            candidatos = [
                (3, {"id": "privado#1", "fuente": "privado"}),
                (2, {"id": "privado#2", "fuente": "privado"}),
            ]
            traza.linea_base(candidatos)
            return {"estado": "verificada", "evidencias": [candidatos[0][1]]}

        @traza.registrar
        def turno(veces):
            for _ in range(veces):
                buscar(consulta="privado")
                yield {"tipo": "plan", "herramientas": ["buscar_grail"]}
            yield {"tipo": "resultado", "referencias": [], "pasos": []}

        a, b = turno(2), turno(1)
        next(a)
        next(b)
        self.assertIsNone(traza._ACTIVA.get())
        list(a)
        list(b)
        corto, largo = traza._almacen(self.directorio)
        self.assertEqual((len(corto["consultas"]), len(largo["consultas"])), (1, 2))
        c = corto["consultas"][0]
        primero, segundo = c["linea_base"]["candidatos"]
        self.assertEqual(primero["fragmento"], c["seleccion"][0]["fragmento"])
        self.assertNotEqual(primero["fragmento"], segundo["fragmento"])
        self.assertNotIn(b"privado", self.archivo.read_bytes())

    def test_lectura_y_escritura_aplican_retencion(self):
        with patch.object(traza, "MAX_TURNOS", 2), patch("observabilidad.time.time", return_value=10):
            for i in range(3):
                traza._almacen(self.directorio, {"ms": i})
            self.assertEqual([r["ms"] for r in traza._almacen(self.directorio)], [2, 1])
        with patch("observabilidad.time.time", return_value=10 + traza.MAX_EDAD):
            self.assertEqual(traza._almacen(self.directorio), [])
