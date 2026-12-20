import importlib.util
import unittest
import fuentes_demo
import test_consulta_grail


class Fuentes(unittest.TestCase):
    setUp = test_consulta_grail.Lectura.setUp
    proyectar = test_consulta_grail.Lectura.proyectar

    @unittest.skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_originales(self):
        def consultar(**kw):
            return fuentes_demo.consultar(self.db, ensayo=1, version=1, **kw)
        self.assertFalse(any(f["verificado"] for f in fuentes_demo.listar(self.con, 1)))
        self.proyectar()
        fuentes = fuentes_demo.listar(self.con, 1)
        self.assertEqual(len(fuentes), 6)
        self.assertTrue(all(f["verificado"] for f in fuentes))
        self.proyectar()
        self.assertEqual(fuentes_demo.listar(self.con, 1), fuentes)
        self.assertFalse(fuentes_demo.listar(self.con, 2))
        self.assertEqual(self.app.req("archivo")["documentos"], [])
        original = consultar(entidad="P040")
        self.assertEqual(original["estado"], "verificada", original)
        self.assertTrue(any(e["relaciones"] for e in original["evidencias"]))
        self.assertTrue(any("total_directo_clp" in e["contenido"] for e in original["evidencias"]))
        stock = consultar(consulta="Existencias P165")
        self.assertTrue(any("R165-02" in e["contenido"] and "disponible" in e["contenido"]
                            for e in stock["evidencias"]))
        self.assertFalse(consultar(entidad="P999")["evidencias"])
        self.assertFalse(consultar(consulta="P165 OC-777")["evidencias"])
        comparacion = consultar(consulta="Compara P165 con P040", limite=20)
        self.assertEqual({e["entidades"][0] for e in comparacion["evidencias"]
                          if e["tipo"] == "Línea base"}, {"P040", "P165"})
        self.app.reiniciar()
        self.assertEqual(consultar(entidad="P040")["estado"], "desactualizada")
