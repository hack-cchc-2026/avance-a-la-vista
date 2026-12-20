"""Contrato y aislamiento del catálogo de búsquedas y los informes."""
import asyncio
from contextlib import closing
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

import agente_obra_nativo
import consulta_grail
import gestion
import grail_obras
import herramienta_grail
import seguimiento
import test_agentes_obra
import test_autonomia
import test_causas_corte
import test_ejecutivo
import test_gestion
import test_seguimiento
from test_harness import fin, llamadas, peticion


class Informes(unittest.TestCase):
    def usar(self, clase):
        app = clase()
        app.setUp()
        self.addCleanup(app.doCleanups)
        return app

    def test_demo_dos_consultas(self):
        app = self.usar(test_autonomia.Autonomia)
        respuestas = [llamadas(peticion("a","consultar_evidencia",clave="ruta"),
                                peticion("b","buscar_grail",entidad="P165")),
                      llamadas(peticion("c","buscar_grail",consulta="suministro",modo="global")),
                      fin("Revisar los antecedentes [E2] [E3] y el plazo [E1].")]
        with patch("gateway.turno",side_effect=respuestas), patch(
                "fuentes_demo.consultar", side_effect=[dict(estado="sin_resultados", evidencias=[]),
                dict(estado="verificada", evidencias=[dict(id="nueva")])]) as buscar:
            r = app.ciclo()["analisis"]
        self.assertEqual(r["orden"],["ruta"])
        self.assertEqual(r["evidencias"]["E3"]["grail"]["evidencias"][0]["id"],"nueva")
        self.assertEqual(buscar.call_args.kwargs, dict(ensayo=1,version=1,consulta="suministro",modo="global"))

    def test_cartera_alias_y_prioridad(self):
        app = self.usar(test_ejecutivo.Ejecutivo)
        with patch("gateway.turno",side_effect=[
                llamadas(peticion("a","buscar_grail",fuente="obra_1",consulta="plazo"),
                         peticion("b","consultar_evidencia",clave="obra_2")),
                fin("Falta verificar el historial [E1]. Revisar la segunda obra [E2].")]):
            r = app.api("ejecutivo",app.flash)
        self.assertEqual(r["prioridad"],2)
        self.assertEqual(r["analisis"]["evidencias"]["E1"]["obra"],1)
        self.assertEqual(r["analisis"]["evidencias"]["E1"]["grail"]["estado"],"pendiente")
        for kw in [dict(fuente="obra_99"), dict(obra=1), dict(fuente="obra_1",revision=2)]:
            with patch("gateway.turno", return_value=llamadas(peticion("a","buscar_grail",**kw))), \
                    patch("consulta_grail.buscar_obra") as buscar:
                app.api("ejecutivo",app.flash,422)
                buscar.assert_not_called()

    def test_dos_cortes(self):
        app = self.usar(test_causas_corte.Causas)
        b = app.ensayo("margen","margen",4)
        with patch("gateway.turno",side_effect=[
                llamadas(peticion("a","buscar_grail",entidad="EST"),
                         peticion("b","consultar_evidencia",clave="administracion")),
                fin("Comprobar gastos [E1] [E2].")]), patch(
                    "consulta_grail.buscar_obra", wraps=consulta_grail.buscar_obra) as buscar:
            r = app.api("investigar",dict(b,accion="flash",consentimiento=True))
        self.assertEqual(buscar.call_args.kwargs["cortes"],(4,5))
        self.assertEqual(r["propuesta"],["administracion"])

    @patch("gateway.opciones",return_value=[dict(id="deepseek")])
    def test_vigilancia_requiere_permiso_ampliado(self,_):
        app = self.usar(test_seguimiento.Seguimiento)
        app.promesa()
        app.escribir("seguimiento",flash=True,consentimiento=True,ciclo_agente=True,consultar_grail=True)
        with patch("gateway.turno",side_effect=[
                llamadas(peticion("a","buscar_grail",entidad="A"),
                         peticion("b","consultar_evidencia",clave="alerta_1")),
                fin("Verificar los antecedentes [E1] [E2].")]):
            seguimiento.ciclo(1,"2026-01-10")
        detalle = app.ver()["seguimiento"]["casos"][0]["detalle"]
        self.assertEqual(detalle["analisis"]["evidencias"]["E1"]["grail"]["estado"],"pendiente")

    @patch("gateway.opciones",return_value=[dict(id="deepseek")])
    def test_permiso_anterior_no_amplia_envio(self,_):
        app = self.usar(test_seguimiento.Seguimiento)
        app.promesa()
        app.escribir("seguimiento",flash=True,consentimiento=True,ciclo_agente=True)
        with patch("gateway.turno",side_effect=[
                llamadas(peticion("a","consultar_evidencia",clave="alerta_1")),
                fin("Revisar [E1].")]) as proveedor:
            seguimiento.ciclo(1,"2026-01-10")
        self.assertNotIn("buscar_grail",str(proveedor.call_args_list[0].args[2]))

    @unittest.skipUnless(importlib.util.find_spec("grail"),"Requiere graphgrail")
    def test_cortes_historicos_excluyen_futuros(self):
        app = self.usar(test_causas_corte.Causas)
        b = app.ensayo("margen","margen",4)
        db = Path(gestion.ruta_gestion())
        with closing(gestion.conectar()) as con:
            asyncio.run(grail_obras.proyectar(con,db.parent/".grail"/db.name,b["id"]))
        resultado = consulta_grail.buscar_obra(sid=gestion.sesion(app.t.cookie), obra=b["id"],
                                                revision=5, cortes=(2,3), entidad="EST")
        self.assertEqual(resultado["estado"],"verificada")
        self.assertEqual({e["version"] for e in resultado["evidencias"]}, {2,3})

    def test_revocacion_y_revision_durante_lectura(self):
        app = self.usar(test_agentes_obra.Agentes)
        sid = gestion.sesion(app.app.cookie)
        def herramienta():
            return agente_obra_nativo.capacidades(sid,1,1)[0]["buscar_grail"]
        buscador = herramienta()
        demo = herramienta_grail.demo(None, {}, lambda:None)
        self.assertEqual(buscador.esquema("buscar_grail"),demo.esquema("buscar_grail"))
        for dato in [dict(sid="otro"),dict(obra=2),dict(limite=9),dict(modo="sin_filtro")]:
            self.assertFalse(buscador.validar(dato))
        def modificar(**kw):
            app.api("obra",dict(id=1,revision=1,accion="guardar",obra=test_gestion.proyecto()))
            return {}
        with patch("consulta_grail.buscar_obra",side_effect=modificar),self.assertRaises(gestion.Acceso) as e:
            buscador.ejecutar()
        self.assertEqual(e.exception.codigo,409)
        buscador = agente_obra_nativo.capacidades(sid,2,1)[0]["buscar_grail"]
        with patch("consulta_grail.buscar_obra",side_effect=lambda **kw: app.api("salir",{})),self.assertRaises(gestion.Acceso) as e:
            buscador.ejecutar()
        self.assertEqual(e.exception.codigo,401)

    @unittest.skipUnless(importlib.util.find_spec("grail"),"Requiere graphgrail")
    def test_sdk_codigo_compartido_y_cambio_de_filtro(self):
        app = self.usar(test_agentes_obra.Agentes)
        app.acta(8)
        app.base["id"] = 2
        app.acta(12)
        db = Path(gestion.ruta_gestion())
        with closing(gestion.conectar()) as con:
            for oid in (1,2):
                asyncio.run(grail_obras.proyectar(con,db.parent/".grail"/db.name,oid))
        app.acta(9)
        sid = gestion.sesion(app.app.cookie)
        for oid,n in [(1,8),(2,12)]:
            leer = agente_obra_nativo.capacidades(sid,oid,1)[0]["buscar_grail"].ejecutar
            self.assertFalse(leer(entidad="X")["evidencias"])
            r = leer(consulta="personal", entidad="A", modo="local", limite=1)
            self.assertEqual(r["estado"], "parcial" if oid==2 else "verificada")
            fila = r["evidencias"][0]
            self.assertIn(f'"valor": {n}',fila["contenido"])
            self.assertNotIn("reservado",str(r))
            self.assertEqual(leer(observacion=fila["observacion"],categoria=fila["categoria"])["evidencias"][0]["id"],fila["id"])
