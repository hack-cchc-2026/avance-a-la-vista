"""Regresión de E250-16 en una cartera temporal sin servicios externos."""
import base64
from contextlib import closing
import json
import unittest
from unittest.mock import patch

import agente_obra_nativo as nativo
import gestion
import indice_obra
import procedencia_obra
import test_cchc
import test_gestion
import validacion_plazo


class Procedencia(unittest.TestCase):
    def setUp(self):
        self.app = test_gestion.Gestion()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        self.api = self.app.api

    def guardar(self, ficha=None, **datos):
        return self.api("obra", dict(accion="guardar", obra=ficha or test_gestion.proyecto(), **datos))["id"]

    def obras(self):
        return {o["id"]: o for o in self.api()["obras"]}

    def agentes(self, oid, rev, accion="ver", **datos):
        if accion != "ver":
            datos["cursor"] = self.agentes(oid, rev)["cursor"]
        return self.api("agentes", dict(accion=accion, id=oid, revision=rev, partida="A", **datos))

    def simular_instalacion_anterior(self):
        with closing(gestion.conectar()) as con, con:
            con.execute("DROP TABLE procedencia_obra")
        gestion.preparar()

    def test_cinco_obras_y_control_del_mismo_nombre(self):
        ensayos = [self.guardar(sintetico=True) for _ in range(5)]
        control = self.guardar()
        self.assertEqual({oid: o["sintetico"] for oid, o in self.obras().items()},
                         {**dict.fromkeys(ensayos, True), control: False})
        for oid in ensayos:
            self.guardar(dict(test_gestion.proyecto(), nombre="Edificio"), id=oid, revision=1)
            self.assertTrue(self.api("evolucion", dict(id=oid, revision=2))["sintetico"])
            self.api("obra", dict(accion="archivar", id=oid, revision=2))
            restaurada = self.api("obra", dict(accion="restaurar", id=oid, revision=3))
            self.assertTrue(restaurada["sintetico"])
        gestion.preparar()
        sid = gestion.sesion(self.app.cookie)
        for oid, obra in self.obras().items():
            esperado = oid != control
            self.assertIs(obra["sintetico"], esperado)
            cat, _ = nativo.capacidades(sid, oid, obra["revision"])
            self.assertIs(cat["cierre"].ejecutar()["fuente"]["sintetico"], esperado)
            self.assertIs(cat["consultar_terreno"].ejecutar("A")["fuente"]["sintetico"], esperado)
            self.assertIs(cat["consultar_indice"].ejecutar("A", "plazo")["sintetico"], esperado)
            with patch("consulta_grail.buscar_obra", return_value={}), patch(
                    "resguardo.grail", return_value={"sintetico": not esperado}):
                self.assertIs(cat["buscar_grail"].ejecutar()["sintetico"], esperado)
        exportada = self.obras()[ensayos[0]]
        copia = self.guardar(exportada)
        self.assertTrue(self.obras()[copia]["sintetico"])

    def test_declaracion_estricta_e_inmutable(self):
        ficha = test_gestion.proyecto()
        alta = dict(accion="guardar", obra=ficha)
        for valor in ("true", 1, None, 0, []):
            self.api("obra", dict(alta, sintetico=valor), 422)
        self.api("obra", dict(alta, obra=dict(ficha, sintetico=True), sintetico=False), 422)
        for marca in (True, False):
            oid = self.guardar(sintetico=marca)
            editar = dict(alta, id=oid, revision=1)
            self.api("obra", dict(editar, sintetico=not marca), 422)
            self.api("obra", dict(editar, obra=dict(ficha, sintetico=not marca)), 422)
            self.assertEqual(self.obras()[oid]["revision"], 1)

    def test_cartera_y_continuidad_separadas(self):
        ensayo = self.guardar(sintetico=True)
        self.assertTrue(self.api("ejecutivo", {})["sintetico"])
        control = self.guardar()
        real = self.api("ejecutivo", dict(foco="administracion"))
        pruebas = self.api("ejecutivo", dict(foco="administracion", sintetico=True))
        for informe, oid in ((real, control), (pruebas, ensayo)):
            self.assertTrue(informe["otro_origen"])
            self.assertIs(informe["sintetico"], oid == ensayo)
            self.assertEqual([o["id"] for o in informe["obras"]], [oid])
            self.assertEqual([t["obra"] for t in informe["historial"]], [oid])
            self.assertIn(informe["prioridad"], (oid, None))
            self.api("ejecutivo", dict(foco="direccion", continuar=informe["historial"][0]["id"],
                                       sintetico=oid != ensayo), 409)
        self.api("ejecutivo", dict(sintetico="false"), 422)
        usuario = dict(nombre="Pruebas", usuario="lector", clave="usuario de pruebas",
                       rol="lector", activa=True, obras=[ensayo])
        self.api("usuario", usuario)
        self.api("entrar", usuario)
        limitado = self.api("ejecutivo", {})
        self.assertFalse(limitado["otro_origen"])
        self.assertTrue(limitado["sintetico"])
        self.assertEqual(self.api("ejecutivo", dict(sintetico=False))["obras"], [])

    def test_origen_de_promesas_exportacion_y_validacion(self):
        for marca in (False, True):
            oid = self.guardar(sintetico=marca, corte="2026-01-10")
            v = self.agentes(oid, 1, "promesa", meta="2026-01-12",
                             responsable="Equipo", evidencia="Acta inicial")
            pid = v["abierta"]["id"]
            obra = test_gestion.proyecto()
            obra["partidas"][0].update(avance=10, pendiente=0)
            self.guardar(obra, id=oid, revision=1, corte="2026-01-12")
            v = self.agentes(oid, 2, "resultado", promesa=pid, estado="cumplida",
                             fecha="2026-01-12", evidencia="Acta final")
            lote = v["muestras"]
            self.assertIs(lote["sintetico"], marca)
            muestra, = lote["muestras"]
            self.assertIs(muestra["sintetico"], marca)
            self.assertIs(v["indice"]["sintetico"], marca)
            self.assertEqual(v["indice"]["validacion"]["cierres"], 1)
            lote["muestras"].extend([dict(muestra, sintetico=not marca), dict(muestra, obra=oid+1)])
            self.assertEqual(validacion_plazo.evaluar(lote)["cierres"], 1)
            # Una promesa antigua incompatible queda en bitácora, fuera del índice.
            with closing(gestion.conectar()) as con, con:
                fila = con.execute("SELECT resumen FROM memoria_obra WHERE id=?", (pid,)).fetchone()
                promesa = dict(json.loads(fila[0]), sintetico=not marca)
                con.execute("UPDATE memoria_obra SET resumen=? WHERE id=?", (json.dumps(promesa), pid))
                self.assertFalse(indice_obra.historial(con, oid))
            self.assertFalse(self.agentes(oid, 2)["muestras"]["muestras"])
            self.assertEqual(self.obras()[oid]["verificadas"], 0)

    def test_migracion_por_serie_completa_y_origenes_especiales(self):
        with patch("instalacion.activar"):
            self.api("demo", {})
        semanal = self.api("semanal", dict(accion="crear", escenario="recuperacion"))["id"]
        self.api("cchc", dict(test_cchc.archivos(), accion="confirmar"))
        cchc = next(k for k, o in self.obras().items() if o.get("cchc"))
        obra = test_gestion.proyecto()
        serie = self.guardar(dict(obra, nombre="Edificio"))
        control = self.guardar(dict(obra, nombre="DEMO-02"))
        for rev in range(1, 4):
            self.guardar(dict(obra, nombre="Edificio"), id=serie, revision=rev)
            cambio = dict(obra, contrato=401) if rev == 3 else obra
            self.guardar(dict(cambio, nombre="DEMO-02"), id=control, revision=rev)
        texto = "A. Terreno confirma 8 personas.\nRegistro sintético de prueba DEMO-02."
        archivo = dict(nombre="DEMO-02.txt", base64=base64.b64encode(texto.encode()).decode())
        self.agentes(control, 4, "acta", archivo=archivo, corte="2026-01-10")
        huella = procedencia_obra.huella_serie([obra]*4)
        with patch.object(procedencia_obra, "_SERIES_V1", {huella}):
            self.simular_instalacion_anterior()
        gestion.preparar()
        with closing(gestion.conectar()) as con:
            tipos = dict(con.execute("SELECT * FROM procedencia_obra"))
            self.assertEqual(tipos, {0: "demo", semanal: "semanal", cchc: "cchc",
                                     serie: "serie_v1", control: "ficha"})
            for oid in tipos:
                self.assertIs(procedencia_obra.sintetico(con, oid), oid != control)
