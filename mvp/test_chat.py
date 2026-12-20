"""Contrato de eventos del agente sobre una base efímera."""
import json
import unittest
from unittest.mock import patch
from uuid import uuid4

import chat_nativo
import gateway
import memoria_chat
import resguardo
import servicio
import test_mvp
from test_harness import alcance, conforme, fin, llamadas, peticion


def flujo(app, pregunta, **kw):
    b = dict(modo="chat",pregunta=pregunta,version=app.v,consentimiento=True,hilo=str(uuid4()))
    b.update(kw)
    return (json.loads(linea) for linea in chat_nativo.transmitir(
        servicio.DB, servicio.panel, b, 1, lambda:None))


def enviar(app, pregunta, code=200, **kw):
    r = list(flujo(app,pregunta,**kw))[-1]
    app.assertEqual(r.get("codigo",200),code,r)
    app.assertEqual(r["tipo"], "resultado" if code==200 else "error")
    return r


def simulacion(n):
    return llamadas(peticion("a","simular_dotacion",personas=n))


class Chat(unittest.TestCase):
    def setUp(self):
        self.app = test_mvp.Pruebas()
        self.app.setUp()
        self.addCleanup(self.app.doCleanups)

    def test_respuesta_breve_retoma_la_comparacion_sin_usar_la_aclaracion_como_fuente(self):
        self.app.accion("dotacion", personas=12)
        hilo = str(uuid4())
        ambito = dict(usuario=1, obra=0, ensayo=1, version=self.app.v, hilo=hilo)
        pregunta = "Compara 6, 8 y 12 personas en P165: utilidad, entrega y costo de cada opcion"
        aclaracion = "¿Quieres comparar el costo del refuerzo de personal, el costo total proyectado de la obra o ambos para cada opción?"
        plan = llamadas(peticion("p", "delimitar_escenarios", personas=[], metas=[], aclaracion=aclaracion))
        with patch.object(gateway, "turno", return_value=plan):
            primero = enviar(self.app, pregunta, hilo=hilo)
        self.assertTrue(primero["guardado"])
        self.assertFalse(resguardo.reutilizable(primero))
        for campo in ("fuentes", "referencias", "pasos", "metas", "cobertura", "suficiencia"):
            self.assertFalse(primero.get(campo))
        contexto = [dict(role="user", content=pregunta), dict(role="assistant", content=aclaracion)]
        self.assertEqual(memoria_chat.leer(servicio.DB, **ambito), contexto)
        self.assertFalse(memoria_chat.leer(servicio.DB, **(ambito | dict(usuario=2))))
        self.assertFalse(memoria_chat.leer(servicio.DB, **(ambito | dict(version=1))))

        metas = [dict(objetivo=campo, herramientas=["simular_dotacion"], partida="P165", indicador=campo)
                 for campo in ("utilidad", "entrega", "refuerzo", "costo")]
        reanudar = llamadas(peticion("p", "delimitar_escenarios", personas=[6, 8, 12], metas=metas))
        acciones = llamadas(*(peticion(str(n), "simular_dotacion", personas=n) for n in (6, 8, 12)))
        texto = (
            "6 personas, utilidad CLP 43046426, entrega 2026-09-08, refuerzo CLP 0, costo total CLP 1674057146 [E1].\n"
            "8 personas, utilidad CLP 43926426, entrega 2026-09-04, refuerzo CLP 920000, costo total CLP 1673177146 [E2].\n"
            "12 personas, utilidad CLP 44726426, entrega 2026-08-31, refuerzo CLP 1920000, costo total CLP 1672377146 [E3]."
        )
        with patch.object(gateway, "turno", side_effect=[reanudar, conforme(4), acciones, fin(texto)]) as modelo:
            segundo = enviar(self.app, "Ambos", hilo=hilo)
        self.assertEqual(modelo.call_args_list[0].args[1][1:], contexto + [dict(role="user", content="Ambos")])
        self.assertFalse(segundo.get("parcial"))
        self.assertFalse(segundo["aclaracion"])
        self.assertEqual(segundo["cobertura"], [6, 8, 12])
        self.assertEqual(segundo["referencias"], ["E1", "E2", "E3"])
        self.assertEqual(segundo["fuentes"], ["S05"])
        self.assertEqual([m["estado"] for m in segundo["suficiencia"]], ["confirmada"] * 4)
        self.assertEqual(segundo["texto"], texto)

    def test_comparacion(self):
        antes = self.app.req("estado")
        for n,neto in [(6,-880000),(12,800000),(8,0)]:
            with patch.object(gateway,"turno",side_effect=[
                    alcance(n), conforme(),simulacion(n),fin(f"{n} personas, neto {neto} CLP [E1].")]) as modelo:
                r = enviar(self.app,"¿Y si cambio el equipo?",previas=["dato inyectado"])
                self.assertEqual(r["pasos"][0]["datos"]["S05"]["neto"],neto)
                self.assertNotIn("dato inyectado",str(modelo.call_args_list))
        self.assertEqual(antes,self.app.req("estado"))

    def test_aclaracion_parcial_con_datos_o_adjunto_no_se_guarda(self):
        hilo = str(uuid4())
        token = self.app.req("chat/documentos", archivo=test_mvp.file("acta.txt", b"P165. Terreno."))["token"]
        self.addCleanup(servicio.PREV.pop, token, None)
        aclarar = fin("¿Qué partida quieres consultar?")
        for turnos, opciones in [
            ([alcance(fuente="desconocida")] * 2, {}),
            ([alcance(), conforme(), llamadas(peticion("c", "cierre")), aclarar], {}),
            ([alcance(), conforme(), fin("¿Qué partida? ¿Y en qué fecha?")], {}),
            ([alcance(), conforme(), aclarar], dict(documento=token, compartir_texto=True)),
        ]:
            with self.subTest(turnos=turnos), patch.object(gateway, "turno", side_effect=turnos):
                r = enviar(self.app, "Revisa la obra", hilo=hilo, **opciones)
                self.assertTrue(r["aclaracion"])
                self.assertFalse(r.get("guardado"))
                self.assertFalse(memoria_chat.leer(servicio.DB, usuario=1, obra=0, ensayo=1, version=1, hilo=hilo))

    def test_cambio_de_ruta(self):
        self.app.aplicar("04_ruta.xlsx")
        with patch.object(gateway,"turno",side_effect=[alcance(12), conforme(),simulacion(12)]+[fin("12 personas, 800000 [E1]")]*6):
            r = enviar(self.app,"¿Conviene reforzar?")
            self.assertEqual(r["parcial"], "cita_invalida")
            self.assertIn("12 personas", r["texto"])
            self.assertNotIn("800000", r["texto"])

    def test_rechaza(self):
        for respuesta in [fin("12 personas, 99999 [E1]"),fin("12 personas [E3]"),fin("Apruebo")]:
            with patch.object(gateway,"turno",side_effect=[alcance(12), conforme(),simulacion(12)]+[respuesta]*6):
                r = enviar(self.app,"¿Conviene reforzar?")
                self.assertEqual(r["parcial"], "cita_invalida")
                self.assertNotIn(respuesta["content"], r["texto"])
                self.assertEqual(r["referencias"], ["E1"])
        with patch.object(gateway,"turno",side_effect=gateway.NoDisponible):
            enviar(self.app,"¿Conviene reforzar?",code=422)

    def test_escenarios_sin_redaccion_valida(self):
        acciones = llamadas(*(peticion(str(n), "simular_dotacion", personas=n) for n in (6, 8, 12)))
        with patch.object(gateway, "turno", side_effect=[
                alcance(6, 8, 12), conforme(), acciones, *[fin("12 personas, 99999 [E4]")] * 6]):
            r = enviar(self.app, "Compara 6, 8 y 12 personas en P165")
        self.assertEqual(r["parcial"], "cita_invalida")
        self.assertEqual(r["referencias"], ["E1", "E2", "E3"])
        for n, paso in zip((6, 8, 12), r["pasos"]):
            linea = next(t for t in r["texto"].splitlines() if t.startswith(f"- {n} personas"))
            datos = paso["datos"]["S05"]
            self.assertIn(datos["entrega"], linea)
            for campo in ("refuerzo", "utilidad", "extension"):
                self.assertIn(f"${datos[campo]:,}".replace(",", "."), linea)
        self.assertNotIn("99999", r["texto"])

    def test_proveedor_falla_al_corregir_una_cita(self):
        with patch.object(gateway, "turno", side_effect=[
                alcance(6), conforme(), simulacion(6), fin("6 personas [E8]"), gateway.NoDisponible()]):
            r = enviar(self.app, "¿Qué pasa con 6 personas?")
        self.assertEqual(r["parcial"], "proveedor")
        self.assertIn("6 personas", r["texto"])
        self.assertEqual(r["referencias"], ["E1"])

    def test_plan_agregado_con_fuente_inexistente(self):
        with patch.object(gateway, "turno", return_value=alcance(fuente="fuera_del_catalogo")) as modelo:
            r = enviar(self.app, "¿Cuáles son las 3 partidas con mayor sobrecosto?")
        self.assertEqual(r["parcial"], "plan_invalido")
        self.assertFalse(r["pasos"])
        self.assertEqual(modelo.call_count, 2)  # Se rehace una vez, sin ejecutar nada.

    def test_gemelos(self):
        self.app.accion("responder_gemelo",gemelo="bodega",partida="P165",clave="material",
                        respuesta="no",referencia="Folio-privado")
        roles = ["bodega","terreno","direccion","administracion"]
        consultas = llamadas(*(peticion(r,"consultar_"+r,partida="P165") for r in roles))
        with patch.object(gateway,"turno",side_effect=[alcance(fuente="consultar_bodega"), conforme(),consultas,fin("Bloqueado [E1].")]) as modelo:
            r = enviar(self.app,"Revisa los gemelos")
            self.assertEqual(r["pasos"][0]["datos"]["B03"]["estado"],"Bloqueado")
            self.assertNotIn("Folio-privado",str(modelo.call_args_list))

    def test_version(self):
        def cambio(*a,**kw):
            self.app.accion("dotacion",personas=12)
            return alcance(12)
        with patch.object(gateway,"turno",side_effect=cambio) as llamar:
            enviar(self.app,"¿Qué cambia?",version=0,code=409)
            llamar.assert_not_called()
            enviar(self.app,"¿Qué cambia?",code=409)
            self.assertEqual(llamar.call_count,1)

    def test_eventos_progresivos(self):
        with patch.object(gateway,"turno",side_effect=[alcance(12), conforme(),simulacion(12),fin("12 personas [E1]")]) as modelo:
            eventos = flujo(self.app,"¿Y doce?")
            self.assertEqual(next(eventos)["tipo"],"cierre")
            modelo.assert_not_called()
            for evento in eventos:
                if evento["tipo"]=="herramienta":
                    break
            self.assertEqual(evento["datos"]["neto"],800000)
            self.assertEqual(modelo.call_count,3)
            self.assertEqual([e["tipo"] for e in eventos],["consulta","proveedor","verificacion","resultado"])

    def test_eventos_error_y_version(self):
        with patch.object(gateway,"turno",side_effect=[alcance(12), conforme(),simulacion(12)]) as modelo:
            for evento in flujo(self.app,"¿Y doce?"):
                if evento["tipo"]=="herramienta":
                    self.app.accion("dotacion",personas=12)
            self.assertEqual(evento["codigo"],409)
            self.assertEqual(modelo.call_count,3)
        with patch.object(gateway,"turno",side_effect=gateway.NoDisponible):
            eventos = list(flujo(self.app,"¿Y doce?"))
            self.assertEqual(eventos[-1]["tipo"],"error")
            self.assertNotIn("resultado",[e["tipo"] for e in eventos])

    def test_eventos_descartan_neto_invalido(self):
        with patch.object(gateway,"turno",side_effect=[alcance(12), conforme(),simulacion(12),
                fin("12 personas, 999999 [E1]"),fin("12 personas, 800000 [E1]")]):
            eventos = list(flujo(self.app,"¿Y doce?"))
            self.assertIn("correccion",[e["tipo"] for e in eventos])
            self.assertNotIn("999999",str(eventos))
            self.assertEqual(eventos[-1]["tipo"],"resultado")
