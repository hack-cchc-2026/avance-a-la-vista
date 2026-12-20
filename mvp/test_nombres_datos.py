"""Los nombres visibles se leen de los datos de la obra. La interfaz no los redefine."""
import re
import unittest
from pathlib import Path

import motor

FRONT = Path(__file__).resolve().parent.parent / "frontend" / "src"


class Nombres(unittest.TestCase):
    def test_motor_entrega_los_nombres_de_los_csv(self):
        c = motor.calcular(motor.inicial())
        filas = {r["partida_id"]: r["actividad"] for r in motor.db.leer("partidas")}
        self.assertEqual({p["id"]: p["nombre"] for p in c["partidas"]}, filas)
        self.assertEqual(set(c["nombres"]), {r["codigo"] for r in motor.db.leer("soporte/nombres")})
        self.assertTrue({p["zona"] for p in c["partidas"]} <= set(c["nombres"]))
        self.assertTrue({"H05", *motor.EXTRA} - {"toda_la_red"} <= set(c["nombres"]))

    def test_la_interfaz_no_contiene_nombres_de_la_obra(self):
        propios = {r["actividad"] for r in motor.db.leer("partidas")}
        propios |= {r["nombre"] for r in motor.db.leer("soporte/nombres") if r["tipo"] == "sector"}
        propios.add(motor.NOMBRES["H05"]["nombre"])
        patron = re.compile("|".join(rf"\b{re.escape(n)}\b" for n in propios), re.I)
        for archivo in sorted(FRONT.glob("*.ts*")):
            with self.subTest(archivo=archivo.name):
                self.assertIsNone(patron.search(archivo.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
