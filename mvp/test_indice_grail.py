import importlib.util
from unittest import TestCase, skipUnless

import indice_grail as indice
import test_consulta_grail


def doc(n, texto, entidad, **datos):
    return (dict(observacion=str(n), tipo="acta", fuente=f"memoria_obra:{n}", contenido=texto),
            datos, {entidad}, n)


class Indice(TestCase):
    def setUp(self):
        indice.reconstruir()
        self.docs = [doc(3, "P165 entrega de insumos", "P165"),
                     doc(2, "P165 dotación", "P165"), doc(1, "P040 decisión", "P040")]

    def test_modos(self):
        for modo, total in (("document",1),("local",1),("cascade",2),("global",2)):
            r = indice.recuperar("obra", self.docs, "mano de obra", modo, 3)
            self.assertEqual(r["fragmentos"],total)
            self.assertEqual(r["evidencias"][0]["fuente"],"memoria_obra:2")
            if modo == "global":
                self.assertEqual(r["evidencias"][0]["comunidades"],["P165"])
        for q in ("p-040", "P 040", "acuerdos"):
            r = indice.recuperar("obra", self.docs, q, "local", 2)
            self.assertEqual(r["evidencias"][0]["fuente"],"memoria_obra:1")
        self.assertEqual(indice.recuperar("obra",self.docs,"P777 entrega","global",2)["fragmentos"],0)

    def test_incremental(self):
        def buscar(proyecto):
            return indice.recuperar(proyecto,self.docs,"trabajadores","local",5)
        buscar("a")
        self.docs.insert(0,doc(4,"operarios","P165",sustituye=2))
        a = buscar("a")
        self.assertEqual(indice._extraer.cache_info().hits,3)
        self.assertEqual(a["fragmentos"],1)
        self.assertEqual(a["evidencias"][0]["fuente"],"memoria_obra:4")
        buscar("b")
        self.assertEqual(indice._extraer.cache_info().hits,3)
        indice.reconstruir()
        self.assertEqual(buscar("a"),a)
        self.docs[0] = doc(4,"placa","P165",sustituye=2)
        self.assertEqual(buscar("a")["fragmentos"],0)

    def test_filtro_respeta_rectificacion_y_resolucion(self):
        d = doc(4,"personal","P165",sustituye=2)
        d[0]["_elegible"] = False
        self.assertEqual(indice.recuperar("a",[d]+self.docs,"dotación","local",2)["fragmentos"],0)
        e = doc(5,"personal","P165",diferencias=[{"anterior":2}])
        res = doc(6,"acuerdo","P165",clave="5-0",estado="resuelta")
        res[0]["tipo"] = "resolucion"
        salida = indice.recuperar("a",[res,e]+self.docs,"dotación","local",2)
        self.assertEqual(salida["evidencias"][0]["conciliacion"][0]["fuente"],"memoria_obra:6")

    def test_fragmentos(self):
        texto = "inicio " * 500 + " orden OC-145"
        d = doc(7,texto,"P165",diferencias=[{"anterior":3}])
        r = indice.recuperar("a",[d]+self.docs,"oc145","document",2)
        e = r["evidencias"][0]
        self.assertEqual(e["contraste_con"],[3])
        self.assertEqual(e["contenido"],texto[e["inicio"]:e["inicio"]+1300])
        self.assertIn("OC-145",e["contenido"])

    @skipUnless(importlib.util.find_spec("grail"), "Requiere graphgrail")
    def test_sdk(self):
        app = test_consulta_grail.Lectura()
        app.setUp()
        self.addCleanup(app.doCleanups)
        app.app.aplicar("04_ruta.xlsx")
        app.proyectar()
        r = app.buscar(consulta="p 165 sin holgura",modo="local")
        self.assertEqual(r["estado"],"verificada")
        self.assertEqual(r["evidencias"][0]["fuente"],"eventos:1")
        self.assertEqual(app.buscar(consulta="P777")["fragmentos"],0)
        with self.assertRaises(ValueError):
            app.buscar(consulta="  ")
