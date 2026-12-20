import json
import unittest
from unittest.mock import patch
from uuid import uuid4

import gateway
import gestion
import harness
import memoria_chat
import servicio
import test_gestion


def peticion(identidad, nombre, **datos):
    return dict(id=identidad, type="function", function=dict(name=nombre, arguments=json.dumps(datos)))


def llamadas(*acciones):
    return dict(role="assistant", content=None, tool_calls=list(acciones))


def alcance(*personas, fuente=None, **opciones):
    herramienta = fuente or ("simular_dotacion" if personas else "cierre")
    return llamadas(peticion("alcance","delimitar_escenarios",personas=list(personas),
                             metas=[dict(objetivo="Revisar la obra", herramientas=[herramienta])], **opciones))


def fin(texto):
    return dict(role="assistant",content=texto)


class Ciclo(unittest.TestCase):
    def setUp(self):
        self.catalogo = {"consulta":harness.Herramienta("Consultar",
            {"valor":dict(type="integer",minimum=1,maximum=8)}, ("valor",),
            lambda valor: dict(cantidad=valor*1000), "C01")}
        self.una = llamadas(peticion("a","consulta",valor=3))

    def ejecutar(self, respuestas, **kw):
        with patch.object(gateway,"turno",side_effect=respuestas) as proveedor:
            eventos = list(harness.investigar("Pregunta original", [], self.catalogo, lambda:None, **kw))
        return eventos,proveedor

    def test_signo_de_moneda(self):
        for signo in ("−", "-"):
            fuentes = {"1":dict(datos=dict(variacion_clp=-5400000))}
            self.assertEqual(harness.verificar(signo+"$5.400.000 [E1]",fuentes),["1"])
            with self.assertRaises(ValueError):
                harness.verificar("$5.400.000 [E1]",fuentes)

    def test_varias_y_correccion(self):
        otras = llamadas(peticion("b","consulta",valor=2),peticion("c","consulta",valor=4))
        eventos,p = self.ejecutar([self.una,otras,fin("3219 [E3]"),fin("4.000 [E3]")])
        mensajes = p.call_args_list[2].args[1]
        self.assertEqual([m["tool_call_id"] for m in mensajes if m["role"]=="tool"],["a","b","c"])
        self.assertEqual(mensajes[1]["content"],"Pregunta original")
        self.assertEqual(eventos[-1]["texto"],"4.000 [E3]")
        self.assertEqual(sum(e["tipo"]=="correccion" for e in eventos),1)

    def test_rechazo(self):
        for acciones in ([llamadas(peticion("a","modificar"))],
                         [llamadas(peticion("a","consulta",valor=True))],
                         [llamadas(peticion("a","consulta",valor=1,obra=8))],
                         [self.una, llamadas(peticion("b","consulta",valor=3))],
                         [self.una, *([fin("Confirmado [E9]")]*4)],
                         [gateway.NoDisponible()]):
            with self.assertRaises(ValueError):
                self.ejecutar(acciones,rondas=3)
        with self.assertRaises(ValueError):
            self.ejecutar([self.una],max_acciones=0)
        with self.assertRaises(ValueError):
            self.ejecutar([],segundos=0)

    def test_no_combinar_dias_y_meses_de_fechas_distintas(self):
        fuentes = {"1": {"datos": {"objetivo": "2030-08-31", "entrega": "2030-09-02"}}}
        with self.assertRaises(ValueError):
            harness.verificar("Entrega 2030-08-02 [E1]", fuentes)
        self.assertEqual(harness.verificar("Entrega 2030-09-02 [E1]", fuentes), ["1"])

    def test_corregir_cita_omitida(self):
        fuentes = {"1": {"datos": {"personas": 8}}, "2": {"datos": {"personas": 12}}}
        with self.assertRaisesRegex(ValueError, r"\[E2\]"):
            harness.verificar("12 personas [E1]", fuentes)
        self.assertEqual(harness.verificar("12 personas [E2]", fuentes), ["2"])

    def test_revision_final_sin_mas_herramientas(self):
        eventos, modelo = self.ejecutar([self.una, fin("3219 [E1]"), fin("3000 [E1]")], rondas=2)
        self.assertEqual(modelo.call_args.args[2], [])
        self.assertEqual(eventos[-1]["texto"], "3000 [E1]")

    def test_parcial_no_hereda_simulacion_con_alza_descartada(self):
        self.catalogo["simular_dotacion"] = harness.Herramienta(
            "Simulación",
            dict(personas=dict(type="integer", minimum=6, maximum=12, enum=[8]),
                 alza_materiales=dict(type="number", minimum=0, maximum=1000)),
            ("personas",), lambda personas: dict(personas=personas, alza_materiales_pct=15), "S05")
        eventos, _ = self.ejecutar([
            alcance(8, alza_materiales=0),
            llamadas(peticion("a", "simular_dotacion", personas=8)),
            llamadas(peticion("b", "simular_dotacion", personas=8, alza_materiales=0)),
        ], max_acciones=1)
        parcial = eventos[-1]
        self.assertEqual(parcial["parcial"], "acciones")
        self.assertEqual(parcial["referencias"], [])
        self.assertEqual(parcial["suficiencia"][0]["estado"], "sin_consulta")
        self.assertEqual(parcial["pasos"][0]["solicitud"]["referencia"], "E1")

    def test_aclaracion(self):
        eventos,_ = self.ejecutar([fin("¿Cuál es el frente que deseas revisar?")])
        self.assertTrue(eventos[-1]["aclaracion"])


class ChatIntegrado(unittest.TestCase):
    def setUp(self):
        self.app = test_gestion.Gestion()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)
        parche = patch.object(servicio,"DB",str(self.app.db))
        parche.start()
        self.addCleanup(parche.stop)
        self.app.api("demo",{})
        self.datos = dict(hilo=str(uuid4()),version=1,modo="chat",consentimiento=True)
        self.ambito = dict(usuario=1,obra=0,ensayo=1,version=1,hilo=self.datos["hilo"])

    def enviar(self,pregunta):
        cuerpo = json.dumps(dict(self.datos,pregunta=pregunta,usuario=999,previas=["inyectado"])).encode()
        r = gestion.atender("POST","/api/chat/eventos",cuerpo,self.app.cookie)
        self.assertEqual(r[0],200)
        return [json.loads(l) for l in r[2]][-1]

    def test_dialogo_y_borrado(self):
        pregunta = "¿Y con dos personas más que en la base?"
        with patch.object(gateway,"turno",side_effect=[
            alcance(12), llamadas(peticion("uno","simular_dotacion",personas=12,alza_materiales=15)),
            fin("12 personas. Utilidad de $13.578.961 [E1]"),
            alcance(10), llamadas(peticion("dos","simular_dotacion",personas=10)),
            fin("10 personas. Ahorro de $900.000 [E1]. Falta cotización.")]) as modelo:
            self.assertTrue(self.enviar("Compara con doce y un alza de 15 %")["guardado"])
            turno = self.enviar(pregunta)
            self.assertTrue(turno["guardado"])
            self.assertEqual(turno["pasos"][0]["datos"]["S05"]["sobrecosto"], 31147465)
            clasificacion = modelo.call_args_list[3].args[1]
            self.assertEqual([m["role"] for m in clasificacion], ["system", "user"])
            entrada = json.loads(clasificacion[1]["content"])
            self.assertEqual(entrada["pregunta"], pregunta)
            contexto = modelo.call_args_list[4].args[1]
            self.assertEqual(entrada["historial"], contexto[1:-1])
            self.assertEqual(contexto[-1]["content"],pregunta)
            self.assertIn("13.578.961",contexto[-2]["content"])
            self.assertNotIn("inyectado",str(contexto))
        self.assertTrue(memoria_chat.leer(self.app.db,**self.ambito))
        self.assertEqual(self.app.api("/api/chat/borrar",dict(self.datos,ensayo=1))["eliminados"],2)
        self.assertFalse(memoria_chat.leer(self.app.db,**self.ambito))

    def test_alcance_invalido_detiene_el_turno(self):
        with patch.object(gateway, "turno", return_value=fin("Compara 6 y 8.")) as modelo:
            turno = self.enviar("Compara 6 y 8 personas")
        self.assertEqual((turno["tipo"], turno["codigo"]), ("error", 422))
        self.assertEqual(modelo.call_count, 1)
        self.assertFalse(memoria_chat.leer(self.app.db, **self.ambito))

    def test_rechaza_citas_con_alza_anterior_aunque_coincida_el_neto(self):
        with patch.object(gateway, "turno", side_effect=[
            alcance(8, alza_materiales=15), llamadas(peticion("a", "simular_dotacion", personas=8, alza_materiales=15)),
            fin("8 personas con alza del 15 % [E1]"),
            alcance(6, 8, alza_materiales=0),
            llamadas(peticion("b", "simular_dotacion", personas=6),
                     peticion("c", "simular_dotacion", personas=8)),
            fin("6 personas con beneficio neto de -880000 CLP [E1] frente a 8 personas [E2]."),
            llamadas(peticion("d", "simular_dotacion", personas=6, alza_materiales=0),
                     peticion("e", "simular_dotacion", personas=8, alza_materiales=0)),
            fin("6 personas con beneficio neto de -880000 CLP [E3] frente a 8 personas [E4].")]) as modelo:
            self.assertTrue(self.enviar("Con 8 y 15 % de alza")["guardado"])
            turno = self.enviar("Compara 6 y 8 sin alza")
        self.assertIn("alza_materiales=0", modelo.call_args_list[6].args[1][-1]["content"])
        self.assertEqual(turno["referencias"], ["E3", "E4"])
        self.assertEqual(turno["pasos"][2]["datos"]["S05"]["utilidad"], 43046426)

    def test_retirar_alza(self):
        with patch.object(gateway,"turno",side_effect=[
            alcance(fuente="simular_dotacion"), llamadas(peticion("a","simular_dotacion",personas=12,alza_materiales=15)),
            fin("Alza del 15 % [E1]"),
            alcance(fuente="simular_dotacion", alza_materiales=0),
            llamadas(peticion("c", "cierre")), fin("Sin alza [E1]"),
            llamadas(peticion("b","simular_dotacion",personas=12,alza_materiales=0)),
            fin("Sin alza [E2]")]):
            self.enviar("Aplica 15 %")
            turno = self.enviar("Ahora sin sobrecosto")
            self.assertEqual(turno["pasos"][-1]["datos"]["S05"]["alza_materiales_pct"], 0)

    def test_conflicto(self):
        def cambiar(*a,**kw):
            servicio.guardar("/api/accion",dict(version=1,accion="dotacion",personas=12))
            return fin("¿Quieres consultar el avance?")
        with patch.object(gateway,"turno",side_effect=cambiar):
            self.assertEqual(self.enviar("Comparar")["codigo"],409)
        self.assertFalse(memoria_chat.leer(self.app.db,**self.ambito))

    def test_fallo_sin_sustitucion(self):
        with patch.object(gateway,"turno",side_effect=gateway.NoDisponible):
            r=self.enviar("Compara alternativas de dotación de P165")
        self.assertEqual(r["tipo"],"error")
        self.assertNotIn("texto",r)

    def test_recupera_alternativa_omitida(self):
        with patch.object(gateway, "turno", side_effect=[
            alcance(8,12), llamadas(peticion("a","simular_dotacion",personas=8)),
            fin("8 personas [E1]"), llamadas(peticion("b","simular_dotacion",personas=12)),
            fin("8 personas [E1]"), fin("8 personas [E1] y 12 personas [E2]")]) as modelo:
            turno = self.enviar("¿Paso de ocho a doce en P165?")
            self.assertEqual(turno["cobertura"], [8,12])
            self.assertEqual(turno["referencias"], ["E1","E2"])
            self.assertIn("Ejecuta simular_dotacion para 12", modelo.call_args_list[3].args[1][-1]["content"])

    def test_incompleta_no_se_persiste(self):
        with patch.object(gateway, "turno", side_effect=[
            alcance(8,12), llamadas(peticion("a","simular_dotacion",personas=8)),
            *[fin("8 personas [E1]")]*6]):
            self.assertEqual(self.enviar("Compara ocho con doce")["tipo"], "error")
            self.assertFalse(memoria_chat.leer(self.app.db, **self.ambito))

    def test_aclaracion_no_marca_alternativas_evaluadas(self):
        with patch.object(gateway, "turno", side_effect=[alcance(14), fin("¿Qué otro equipo consideras?")]):
            turno = self.enviar("¿Y con catorce trabajadores?")
            self.assertTrue(turno["aclaracion"])
            self.assertEqual(turno["cobertura"], [])

    def test_sin_hilo_o_permiso_no_se_usa_el_chat_anterior(self):
        with patch.object(gateway,"turno") as modelo:
            for campo in ("hilo","consentimiento"):
                b = {k:v for k,v in self.datos.items() if k != campo}
                r = gestion.atender("POST","/api/chat/eventos",json.dumps(b).encode(),self.app.cookie)
                self.assertEqual(r[0],422)
            r = gestion.atender("POST","/api/controller",json.dumps(self.datos).encode(),self.app.cookie)
            self.assertEqual(r[0],422)
            modelo.assert_not_called()

    def test_informe_autenticado_revocado(self):
        solicitud = dict(modo="investigar",version=1,proveedor="deepseek",consentimiento=True)
        def revocar(*args,**kwargs):
            self.app.api("salir",{})
            return llamadas(peticion("a","consultar_evidencia",clave="ruta"))
        with patch.object(gateway,"turno",side_effect=revocar) as modelo:
            self.app.api("/api/controller",dict(version=1,pregunta="¿Cómo va la obra?"),422)
            self.app.api("/api/controller",dict(solicitud,consentimiento=False),422)
            modelo.assert_not_called()
            self.app.api("/api/controller",solicitud,401)
            self.assertEqual(modelo.call_count,1)

    def test_terminal_solo_acepta_resultado_nativo(self):
        import conversar
        with patch("conversar.http.client.HTTPConnection") as cliente:
            r = cliente.return_value.getresponse.return_value
            r.status = 200
            for evento in (dict(tipo="error",error="Interrumpido"),dict(tipo="resultado",respaldo_local=True)):
                r.__iter__.return_value = [json.dumps(evento).encode()]
                with self.assertRaises(ValueError):
                    conversar.pedir("sesion",self.datos)
            r.__iter__.return_value = [b'{"tipo":"consulta"}',b'{"tipo":"resultado","nativo":true}']
            self.assertTrue(conversar.pedir("sesion",self.datos)["nativo"])
            self.assertEqual(cliente.return_value.request.call_args.args[1],"/api/chat/eventos")

    def test_acta_con_cantidad_imprevista(self):
        import secrets
        monto = 10000 + secrets.randbelow(90000)
        doc = dict(tipo="texto", corte="2030-01-01",
                   fragmentos={"F1":dict(origen="línea 1",texto=f"Faltan {monto} pernos.")})
        token = servicio.reservar(1, None, doc)
        self.addCleanup(servicio.PREV.pop, token, None)
        self.datos.update(documento=token)
        with patch.object(gateway,"turno") as proveedor:
            self.assertEqual(self.enviar("Revisa el acta")["codigo"],422)
            proveedor.assert_not_called()
        self.datos["compartir_texto"] = True
        with patch.object(gateway,"turno",side_effect=[
            alcance(), llamadas(peticion("a","leer_adjunto"),peticion("b","cierre")),
            fin(f"{monto} pernos [E1]"),fin(f"{monto} pernos [E1] [E2]")]):
            r = self.enviar("Cruza lo que dejó escrito la bodega con el corte")
            self.assertEqual(r["citas"][0]["texto"], doc["fragmentos"]["F1"]["texto"])
            self.assertFalse(memoria_chat.leer(self.app.db, **self.ambito))

    def test_adjuntos_con_datos_contradictorios(self):
        import sqlite3
        from contextlib import closing
        import test_archivo
        import test_mvp

        def cargar(texto, version):
            b = dict(version=version, archivo=test_mvp.file("acta.txt", texto.encode()))
            r = servicio.responder("POST","/api/chat/documentos",json.dumps(b).encode())
            self.assertEqual(r[0], 200)
            return json.loads(r[2])["token"]

        self.addCleanup(servicio.PREV.clear)
        servicio.guardar("/api/accion", dict(version=1, accion="archivar",
                         token=cargar(test_archivo.A, 1), corte="2030-04-15"))
        with closing(sqlite3.connect(servicio.DB)) as con, con:
            for v in (1,2):
                con.execute("UPDATE memoria SET categoria=?,observacion=? WHERE version=?",
                            (f"DEMO-01/ensayo-1/2030-04-15/v{v}",str(v),v))
        self.datos.update(version=2,documento=cargar(test_archivo.B,2),compartir_texto=True)
        with patch.object(gateway, "turno", side_effect=[
            alcance(), llamadas(peticion("a","leer_adjunto"),peticion("b","cierre")),
            fin("Revisar el acta antes de conciliar [E1] [E2]")]) as proveedor:
            r = self.enviar("¿Coinciden los respaldos de terreno con el parte más reciente?")
        self.assertEqual(len(r["discrepancias"]), 2)
        self.assertNotIn("Folio privado", str(proveedor.call_args_list))
        self.assertEqual(json.loads(servicio.responder("GET","/api/estado")[2])["version"], 2)
