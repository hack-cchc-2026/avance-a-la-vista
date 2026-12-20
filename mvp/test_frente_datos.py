"""La partida con ofertas, sus dotaciones y la obra se definen en los datos."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import frente_demo
import instalacion
import motor

AQUI = Path(__file__).resolve().parent
CALCULO = """
import json, frente_demo, instalacion, motor, gemelos, investigacion, chat_nativo, contrato_escenario, ingesta
s = motor.inicial()
salida = []
for n in frente_demo.DOTACIONES:
    s["personas"] = n
    c = motor.calcular(s)
    salida.append([n, c["utilidad"], c["entrega"], c["refuerzo"], c["extension"]])
print(json.dumps(dict(frente=c["frente"], dotaciones=c["dotaciones"], obra=instalacion.nombre_obra(), filas=salida)))
"""


class Frente(unittest.TestCase):
    def ejecutar(self, cambios):
        with tempfile.TemporaryDirectory() as carpeta:
            destino = Path(carpeta) / "mvp"
            shutil.copytree(AQUI, destino, ignore=shutil.ignore_patterns("*.sqlite3*", "__pycache__", "web", ".grail", ".local"))
            # La inferencia del índice vive junto a mvp.
            shutil.copytree(AQUI.parent / "confiabilidad", Path(carpeta) / "confiabilidad")
            for archivo in (destino / "demo" / "datos").rglob("*.csv"):
                texto = archivo.read_bytes().decode("utf-8")
                for antes, despues in cambios:
                    texto = texto.replace(antes, despues)
                archivo.write_bytes(texto.encode())
            r = subprocess.run([sys.executable, "-B", "-c", CALCULO], cwd=destino, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout)

    def test_otra_partida_da_el_mismo_calculo_sin_tocar_el_codigo(self):
        original = self.ejecutar([])
        codigo = frente_demo.PARTIDA[1:]
        otra = self.ejecutar([("P" + codigo, "P777"), ("R" + codigo, "R777"), ("A" + codigo, "A777")])
        self.assertEqual(original["frente"], frente_demo.PARTIDA)
        self.assertEqual(otra["frente"], "P777")
        self.assertEqual(otra["filas"], original["filas"])

    def test_dotaciones_y_nombre_cambian_con_los_datos(self):
        r = self.ejecutar([("REFUERZO_12,P165,2026-04-15,6,3", "REFUERZO_14,P165,2026-04-15,6,4"),
                           (instalacion.nombre_obra(), "Obra de prueba")])
        self.assertEqual(r["dotaciones"], [6, 8, 14])
        self.assertEqual([f[0] for f in r["filas"]], [6, 8, 14])
        self.assertEqual(r["obra"], "Obra de prueba")

    def test_el_codigo_no_fija_la_partida_ni_la_obra(self):
        fijos = re.compile(rf"\b{frente_demo.PARTIDA}\b|\b{frente_demo.MATERIAL}\b|{re.escape(instalacion.nombre_obra())}")
        fuentes = [p for p in AQUI.glob("*.py") if not p.name.startswith(("test_", "ensayo", "generar"))]
        fuentes += (AQUI.parent / "frontend" / "src").glob("*.ts*")
        for archivo in sorted(fuentes):
            lineas = [l for l in archivo.read_text(encoding="utf-8").splitlines()
                      if fijos.search(l) and not l.lstrip().startswith(("#", "//", "{\"ref\""))]
            with self.subTest(archivo=archivo.name):
                self.assertFalse([l for l in lineas if '.replace("P165"' not in l and "'P165' si" not in l
                                  and "cuadrilla de P165 no limita" not in l])


if __name__ == "__main__":
    unittest.main()
