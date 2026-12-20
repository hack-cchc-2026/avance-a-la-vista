"""#156. La reserva, el despacho y el acuse cambian el mismo traslado."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mvp"))

import escenario
from sinteticas import expedientes, generar
from test_harness import conforme, fin, llamadas, peticion
from test_suficiencia import plan


@unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
class Acero(unittest.TestCase):
    def test_saldo_por_fase(self):
        entrega = Path(self.enterContext(tempfile.TemporaryDirectory())) / "v1"
        generar.entrega(entrega, "v1")
        self.enterContext(patch("gateway.opciones", return_value=[dict(id="deepseek")]))
        self.enterContext(patch("gateway._enviar", side_effect=AssertionError("Proveedor externo")))
        herramienta = "conciliar_inventario"
        for fase, despacho, conciliado, saldo in [(0, 0, 0, 11), (1, 8, 0, 11), (2, 8, 8, 3), (3, 8, 8, 3)]:
            with self.subTest(fase=fase):
                paquete = expedientes.expediente(entrega / "obras" / "DEMO-02", fase)
                pregunta = ("¿Cuánto acero queda pendiente de conciliación con el acuse GD-88?"
                            if fase == 2 else "¿Cuánto acero sigue pendiente de conciliación al corte vigente?")
                meta = dict(objetivo=pregunta, partida="ACERO", indicador="pendiente", herramientas=[herramienta])
                if fase == 2:
                    meta.update(identificador="GD-88", unidad="t")
                turnos = [plan(meta), conforme(), llamadas(peticion("i", herramienta, partida="ACERO")),
                          fin(f"Saldo pendiente de {saldo} t [E1].")]
                with escenario.preparar(paquete) as chat, patch("gateway.turno", side_effect=turnos):
                    r = chat(pregunta, partida="ACERO")
                self.assertFalse(r["parcial"], r["conclusion"])
                self.assertEqual(r["revision"], 4)
                self.assertEqual(r["suficiencia"][0]["estado"], "confirmada")
                inv = json.loads(r["pasos"][0]["dato"])["INV"]
                self.assertEqual((inv["salida_patio"], inv["exceso_inicial"], inv["exceso_inicial_clp"]),
                                 (160, 22, 20900000))
                self.assertEqual((inv["despachado"], inv["traslado_conciliado"]), (despacho, conciliado))
                self.assertEqual((inv["pendiente"], inv["pendiente_clp"]), (saldo, saldo * 950000))
                self.assertFalse(inv["causa_acreditada"] or inv["autoriza_baja"])
                folios = {f["folio"] for f in inv["fuentes"].values()}
                self.assertEqual({f for f in folios if f.startswith("E")},
                                 {f"E{n:02}" for n in range(1, fase + 1)})
