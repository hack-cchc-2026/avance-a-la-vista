"""Ofertas sintéticas con una base temporal independiente por prueba."""
from contextlib import closing
import unittest

import gestion
import test_cchc
import test_gestion


class OfertasObra(unittest.TestCase):
    setUp = test_gestion.Gestion.setUp
    api = test_gestion.Gestion.api

    def crear(self, obra=None, **extra):
        return self.api("obra", dict(accion="guardar", obra=obra or test_gestion.proyecto(),
                                     sintetico=True, **extra))["id"]

    def ofertas(self, accion="ver", partida="A", *, id=1, revision=1, estado=200, **datos):
        if "cuenta" not in datos:
            datos["cuenta"] = self.api().get("yo", {}).get("id")
        return self.api("ofertas", dict(accion=accion, id=id, revision=revision,
                                        partida=partida, **datos), estado)

    def registrar(self, nombre="Cotización 1", pendiente=50, dias=1, **datos):
        return self.ofertas("registrar", nombre=nombre, pendiente=pendiente, dias=dias, **datos)

    def test_comparacion_independiente_sin_aprobar_ni_cambiar_plan(self):
        self.crear()
        plan = self.api()["obras"][0]
        self.assertEqual(plan.pop("partidas_con_ofertas"), [])
        self.assertEqual(self.ofertas()["ofertas"], [])
        self.registrar(costo=0, utilidad=1000, entrega="2000-01-01", aprobar=True)
        comparacion = self.registrar("Otra", 90, 5)
        self.assertTrue(comparacion["editable"])
        # A y B avanzan en paralelo. Acortar A no mueve a C, alargarla sí.
        corta, larga = comparacion["ofertas"]
        self.assertEqual(corta["cambio"], dict(dias=0, costo=-20, utilidad=20))
        self.assertEqual((corta["fin"], corta["entrega"], corta["costo"], corta["utilidad"]),
                         ("2026-01-10", "2026-01-15", 295, 105))
        self.assertEqual(larga["cambio"], dict(dias=2, costo=20, utilidad=-20))
        self.assertEqual((larga["entrega"], larga["atraso"]), ("2026-01-17", 2))
        self.assertEqual(corta["autor"], "admin")
        self.assertTrue(corta["fecha"])
        self.assertEqual(comparacion, self.ofertas())
        final = self.api()["obras"][0]
        self.assertEqual(final.pop("partidas_con_ofertas"), ["A"])
        self.assertEqual(final, plan)
        self.assertEqual(self.api("ejecutivo", {})["obras"][0]["tareas"], [])
        c = self.registrar(partida="C")["ofertas"][0]
        self.assertEqual(c["cambio"], dict(dias=-2, costo=-20, utilidad=20))
        self.assertEqual(self.api()["obras"][0]["partidas_con_ofertas"], ["A", "C"])

    def test_cchc_conserva_presupuesto_y_desfase(self):
        self.api("cchc", dict(test_cchc.archivos(), accion="confirmar"))
        obra = self.api()["obras"][0]
        p = obra["partidas"][1]
        oferta, = self.registrar(partida=p["codigo"], dias=p["dias"] + 2,
                                 pendiente=p["pendiente"] + 1)["ofertas"]
        self.assertEqual(oferta["cambio"], dict(dias=2, costo=1, utilidad=-1))
        self.assertEqual(oferta["atraso"], 2)
        self.assertEqual(self.api()["obras"][0]["cchc"], obra["cchc"])
        self.assertEqual(self.api()["obras"][0]["partidas"], obra["partidas"])

    def test_revision_archivo_y_reinicio(self):
        self.crear()
        original = self.registrar()["ofertas"]
        gestion.preparar()
        self.assertEqual(self.ofertas()["ofertas"], original)
        self.api("obra", dict(id=1, accion="archivar", revision=1))
        self.registrar(estado=409)
        archivo = self.ofertas(revision=2)
        self.assertFalse(archivo["editable"])
        self.assertEqual(archivo["ofertas"], original)
        self.ofertas("retirar", revision=2, oferta=original[0]["id"], estado=403)
        self.api("obra", dict(id=1, accion="restaurar", revision=2))
        self.assertEqual(self.ofertas(revision=3)["ofertas"], original)
        self.crear(dict(test_gestion.proyecto(), contrato=500), id=1, revision=3)
        self.ofertas(revision=3, estado=409)
        self.assertEqual(self.ofertas(revision=4)["ofertas"], [])
        self.assertEqual(self.api()["obras"][0]["partidas_con_ofertas"], [])
        self.ofertas("retirar", revision=4, oferta=original[0]["id"], estado=409)
        with closing(gestion.conectar()) as con:
            antigua = con.execute("SELECT nombre FROM ofertas_obra WHERE obra=1 AND revision=1").fetchone()
            self.assertEqual(antigua[0], original[0]["nombre"])

    def test_permisos_y_aislamiento(self):
        self.crear()
        self.crear()
        otra = self.registrar(id=2)["ofertas"][0]
        for rol in ("editor", "lector"):
            cuenta = dict(nombre="Equipo de prueba", usuario=rol, rol=rol, activa=True, obras=[1],
                          clave="solo para pruebas")
            self.api("usuario", cuenta)
            self.api("entrar", cuenta)
            self.ofertas(id=2, estado=403)
            self.registrar(id=2, estado=403)
            self.ofertas("retirar", id=2, oferta=otra["id"], estado=403)
            if rol == "editor":
                oferta, = self.registrar()["ofertas"]
                self.assertEqual(oferta["autor"], rol)
                self.ofertas("retirar", oferta=otra["id"], estado=409)
                self.ofertas("retirar", partida="B", oferta=oferta["id"], estado=409)
            else:
                self.assertFalse(self.ofertas()["editable"])
                self.assertEqual(self.ofertas()["ofertas"], [oferta])
                self.registrar(estado=403)
                self.ofertas("retirar", oferta=oferta["id"], estado=403)
            self.api("entrar", self.alta)
        self.assertEqual(self.ofertas("retirar", oferta=oferta["id"])["ofertas"], [])
        self.assertEqual(self.api()["obras"][1]["partidas_con_ofertas"], [])
        self.assertEqual(self.ofertas(id=2)["ofertas"], [otra])
        self.api("salir", {})
        self.ofertas(estado=401)

    def test_otra_pestana_cambio_la_cuenta(self):
        self.crear()
        anterior = self.api()["yo"]["id"]
        oferta, = self.registrar()["ofertas"]
        editor = dict(nombre="Grupo de pruebas", usuario="editor", rol="editor",
                      activa=True, obras=[1], clave="solo para pruebas")
        self.api("usuario", editor)
        self.api("entrar", editor)
        self.ofertas(cuenta=anterior, estado=403)
        self.registrar("Otro proveedor", cuenta=anterior, estado=403)
        self.ofertas("retirar", cuenta=anterior, oferta=oferta["id"], estado=403)
        self.assertEqual(self.ofertas()["ofertas"], [oferta])

    def test_validacion_y_limites(self):
        self.crear()
        for cambio in (dict(dias=0), dict(dias=3651), dict(dias=True), dict(pendiente=-1),
                       dict(pendiente=10**12 + 1), dict(pendiente=0.5), dict(pendiente=False),
                       dict(nombre="  "), dict(nombre="x" * 81), dict(nombre="texto\npartido"),
                       dict(partida="SIN_PARTIDA"), dict(id=0), dict(revision=True)):
            with self.subTest(cambio=cambio):
                self.registrar(estado=422, **cambio)
        self.ofertas("aprobar", estado=422)
        self.assertEqual(self.ofertas()["ofertas"], [])
        primera = self.registrar()
        self.assertEqual(self.registrar(), primera)
        self.registrar(" COTIZACIÓN 1 ", pendiente=51, estado=409)
        for i in range(2, 21):
            self.registrar(f"Cotización {i}")
        self.registrar("Excedente", estado=422)
        self.ofertas("retirar", oferta=primera["ofertas"][0]["id"])
        self.assertEqual(len(self.registrar("Reemplazo")["ofertas"]), 20)

    def test_una_oferta_no_puede_adelantar_trabajo_ya_cortado(self):
        obra = test_gestion.proyecto()
        a, _, c = obra["partidas"]
        a["dias"] = 10
        c.update(pre=["A"], dias=2, avance=0, desfase=-6)
        obra["partidas"].append(dict(c, codigo="D", pre=["C"], dias=10, desfase=0))
        self.crear(obra, corte="2026-01-13")
        # La duración de A es admisible por sí sola. Pero C pasaría a empezar
        # el 10 o el 13 de enero, cuando se sabe que seguía sin iniciar al corte.
        for dias in (6, 9):
            self.registrar(dias=dias, estado=422)
        self.assertEqual(self.ofertas()["ofertas"], [])
        vigente, = self.registrar(dias=10)["ofertas"]
        self.assertEqual(vigente["entrega"], "2026-01-25")

    def test_una_oferta_no_posterga_trabajo_ejecutado_a_despues_del_corte(self):
        obra = test_gestion.proyecto()
        a, _, c = obra["partidas"]
        a["dias"] = 10
        c.update(pre=["A"], dias=2, avance=10, desfase=-8)
        self.crear(obra, corte="2026-01-13")
        # C terminó el 13. Una oferta de 11 días desplazaría el fin al 14
        # y una de 14 días incluso desplazaría su inicio al 16.
        for dias in (11, 14):
            self.registrar(dias=dias, estado=422)
        self.assertEqual(self.ofertas()["ofertas"], [])

    def test_corte_y_partida_terminada(self):
        obra = test_gestion.proyecto()
        obra["partidas"][1]["avance"] = 10
        self.crear(obra, corte="2026-01-11")
        self.assertEqual(self.ofertas()["minimo_dias"], 3)
        self.registrar(dias=2, estado=422)
        self.registrar(dias=3)
        self.assertFalse(self.ofertas(partida="B")["editable"])
        self.registrar(partida="B", dias=3, estado=403)
        self.assertEqual(self.ofertas(partida="C")["minimo_dias"], 1)
        semanal = self.api("semanal", dict(accion="crear", escenario="ruta"))["id"]
        self.assertFalse(self.ofertas(partida="ELE", id=semanal)["editable"])
        self.registrar(partida="ELE", id=semanal, estado=403)
