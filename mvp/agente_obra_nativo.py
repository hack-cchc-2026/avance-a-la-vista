"""Herramientas de lectura sobre una única revisión de una obra propia."""
from contextlib import closing
from dataclasses import replace
from functools import partial
import json

import agentes_obra
import avance_obra
import avance_corte
import parte_personal
import consulta_grail
import costos_partida
import clasificacion_partidas
import estado_pago
import cambios_contrato
import despachos
import herramienta_grail
import inventario
import gateway
import gestion
import corte_economico
from harness import Herramienta, investigar
import muestras_obra
import memoria_temporal
import paginacion_grail as paginas
import observabilidad
import retrabajo
from archivo import normalizar
from obras import cadena, exigir, numero, validar

ROLES = {"direccion":"P02", "terreno":"R04", "bodega":"B03", "administracion":"T06"}
DIMENSIONES = {"plazo":"pronostico", "costo":"costo", "productividad":"productividad",
               "abastecimiento":"abastecimiento"}


def indice(datos, dimension, sintetico, fuente):
    campos = ("modelo", "indice", "aviso", "brier", "referencia", "verificadas", "prueba", "entrenamiento")
    r = {k:datos[k] for k in campos if k in datos}
    r.setdefault("indice", None)
    if dimension == "abastecimiento":
        r["aviso"] = "Solo hitos de suministro. Sin modelo supervisado para esta dimensión."
    elif r["indice"] is None:
        r.setdefault("aviso", "Sin pronóstico emitido para esta dimensión.")
    return dict(r, dimension=dimension, sintetico=sintetico, fuente=fuente, escala="0 a 100",
                incertidumbre="Experimental, sin intervalo de confianza ni validación independiente.")


def resumen(o):
    return dict(entrega=o["entrega"], atraso_dias=o["atraso"], utilidad_clp=o["utilidad"],
                costo_clp=o["costo"], criticas=[p["codigo"] for p in o["partidas"] if not p["holgura"]])


def capacidades(sid, oid, revision, *, texto_partida=None, pregunta=None):
    def leer(con):
        usuario = gestion.actual(con, sid)
        gestion.permitir(usuario, "Inicia sesión.", 401)
        gestion.permitir(gestion.acceso(usuario, oid) and usuario["rol"] != "lector")
        fila = con.execute("SELECT * FROM proyectos WHERE id=?", (oid,)).fetchone()
        gestion.permitir(fila and not fila["archivada"])
        gestion.permitir(fila["revision"] == revision, "Cambió la obra.", 409)
        cursor = con.execute("SELECT MAX(id) FROM memoria_obra WHERE obra=?", (oid,)).fetchone()[0]
        return usuario["id"], cursor, fila["contenido"]

    with closing(gestion.conectar()) as con:
        con.execute("BEGIN")
        uid, cursor, contenido = leer(con)
        obra = validar(json.loads(contenido))
        if texto_partida is not None:
            exigir(any(p["codigo"] == texto_partida for p in obra["partidas"]), "Partida ajena a esta obra.")
        sintetico = muestras_obra.sintetico(con, oid)
        corte = muestras_obra.fecha_corte(con, oid, revision)
    fuente = dict(obra=oid, revision=revision, evento=cursor, sintetico=sintetico)

    def vigente():
        with closing(gestion.conectar()) as con:
            con.execute("BEGIN")
            gestion.permitir(leer(con)[:2] == (uid, cursor), "Cambió la memoria de obra.", 409)

    def contexto(partida):
        with closing(gestion.conectar()) as con:
            con.execute("BEGIN")
            gestion.permitir(leer(con)[:2] == (uid, cursor), "Cambió la memoria de obra.", 409)
            b = dict(id=oid, revision=revision, accion="ver", partida=partida)
            return agentes_obra.contexto(con, b, sid)[1:]

    def gemelo(rol, partida):
        o, p, registros = contexto(partida)
        fichas, alertas = agentes_obra.investigar(o, p, registros)
        medidas = {}
        if rol == "administracion":
            medidas = costos_partida.campos(p["precio"] * p["cantidad"], p["real"], p["pendiente"])
            medidas.update(corte=corte, utilidad_clp=o["utilidad"])
            # La ficha de la interfaz concatena importes. Para el agente conservar cada clave.
            fichas[rol] = "Costos directos de partida y utilidad de obra en CLP."
        if rol == "terreno":
            otras = {q["codigo"] for q in o["partidas"] if q["codigo"] != partida}
            medidas = avance_obra.proyectar(p, registros, revision, corte, otras)
        return dict(fuente=fuente, partida=p["codigo"], unidad=p["unidad"], moneda="CLP", **medidas,
                    rol=rol, datos=fichas[rol], alertas=[a["detalle"] for a in alertas if a["rol"] == rol][:8])

    def con_actas(calcular):
        def ejecutar(partida, **filtros):
            _, p, _ = contexto(partida)
            actas = consulta_grail.actas_calculo(sid, oid, revision, partida)
            resultado = calcular(p, actas, **filtros)
            vigente()
            return dict(resultado, fuente=fuente)
        return ejecutar

    @observabilidad.consulta
    def reconstruir(partida, **filtros):
        _, _, registros = contexto(partida)
        resultado = memoria_temporal.consultar_grail(sid, oid, revision, partida, registros, **filtros)
        vigente()
        return dict(resultado, sintetico=sintetico)

    def pronostico(partida, dimension):
        _, _, registros = contexto(partida)
        abierta = agentes_obra.abierta(registros)
        datos = abierta["datos"] if abierta else {}
        origen = dict(fuente, partida=partida, promesa=abierta["id"] if abierta else None)
        prevision = datos.get(DIMENSIONES[dimension], {}) if datos.get("sintetico") is sintetico else {}
        return indice(prevision, dimension, sintetico, origen)

    def simular(partida, dias, pendiente_clp=None):
        filas = [dict(p) for p in obra["partidas"]]
        p = next((p for p in filas if p["codigo"] == partida), None)
        exigir(p, "Partida ajena a esta obra.")
        p["dias"] = dias
        if pendiente_clp is not None:
            p["pendiente"] = pendiente_clp
        proyectada = validar(dict(obra, partidas=filas))
        return dict(fuente=fuente, original=resumen(obra), simulacion=resumen(proyectada),
                    partida=partida, duracion_dias=dias, pendiente_clp=p["pendiente"],
                    supuesto="Costos pendientes sin cambios" if pendiente_clp is None else "Costo hipotético sin validar",
                    variacion_utilidad_clp=proyectada["utilidad"]-obra["utilidad"])

    def consultar_ficha(funcion, partida, fecha):
        with closing(gestion.conectar()) as con:
            con.execute("BEGIN")
            gestion.permitir(leer(con)[:2] == (uid, cursor), "Cambió la memoria de obra.", 409)
            registro = corte_economico.ficha_corte(con, fuente, fecha=fecha)
        if not registro:
            return {"falta": "Sin ficha en la fecha solicitada."}
        ficha, origen = registro
        p = next((p for p in ficha["partidas"] if p["codigo"] == partida), None)
        if not p:
            return {"falta": "Partida ausente en esa ficha."}
        actas = consulta_grail.actas_calculo(sid, oid, revision, partida, corte=fecha)
        vigente()
        return funcion(p, origen, actas)

    def economia(fecha=None, numero=None):
        with closing(gestion.conectar()) as con:
            con.execute("BEGIN")
            gestion.permitir(leer(con)[:2] == (uid, cursor), "Cambió la memoria de obra.", 409)
            datos = corte_economico.calcular(con, fuente, fecha=fecha, numero_corte=numero)
        vigente()
        return datos

    def cierre(desde=0):
        return dict(resumen(obra), fuente=fuente, termino=obra["termino"], partidas=len(obra["partidas"]),
                    codigos=[p["codigo"] for p in obra["partidas"][desde:desde+50]])

    catalogo = {
        "ranking_partidas": clasificacion_partidas.ranking(
            [dict(partida=p["codigo"], holgura=p["holgura"],
                  **costos_partida.campos(p["precio"]*p["cantidad"], p["real"], p["pendiente"]))
             for p in obra["partidas"]], corte or f"revisión {revision}", fuente),
        "consultar_corte_economico": Herramienta(
            corte_economico.DESCRIPCION,
            dict(fecha=dict(type="string", maxLength=10), numero=dict(type="integer", minimum=1, maximum=100000)),
            (), economia, "C02"),
        "cierre": Herramienta("Entrega, costos y códigos de partidas de la obra. Páginas de 50 desde cero. "
                              "Indicadores: entrega, atraso_dias, utilidad_clp, costo_clp, termino.",
                              dict(desde=dict(type="integer", minimum=0, maximum=999)), (), cierre, "C01"),
        "buscar_grail": herramienta_grail.obra(sid, oid, revision, vigente, texto_partida=texto_partida, sintetico=sintetico)
    }
    if obra["partidas"]:
        codigo = dict(partida=dict(type="string", maxLength=20))
        catalogo["conciliar_cambios"] = Herramienta(
            cambios_contrato.DESCRIPCION, codigo, ("partida",), con_actas(cambios_contrato.conciliar), "CC")
        catalogo["conciliar_estado_pago"] = Herramienta(
            "Consulta GRAIL y concilia el cobro vigente de una partida. Calcula cuánto presentar a jefatura "
            "(respaldado_clp) y el adelanto si se desembolsa todo (expuesto_clp) con aceptación acumulada ITO "
            "firmada, protocolo, contrato, abonos previos, solicitud y mandato. Distingue aceptación y transferencia. "
            "Compara valorización aceptada, pagos efectivos y saldo en CLP. sin_transferencia solo consta "
            "si lo acredita Tesorería. Solo lectura. Indicadores: " + ", ".join(estado_pago.INDICADORES) + ".",
            codigo, ("partida",), con_actas(estado_pago.conciliar), "EP")
        catalogo["comparar_despachos"] = Herramienta(
            despachos.DESCRIPCION, codigo, ("partida",), con_actas(despachos.comparar), "DS")
        if any(normalizar(p["unidad"]) == "m2" for p in obra["partidas"]):
            catalogo["conciliar_retrabajo"] = Herramienta(
                retrabajo.DESCRIPCION, dict(codigo, lote=dict(type="string", maxLength=20)),
                ("partida",), con_actas(retrabajo.conciliar), "RT")
        catalogo["conciliar_inventario"] = Herramienta(
            "Balance de materiales de la partida en GRAIL. Calcula salidas de patio, cubicación con merma "
            "admisible, exceso inicial sobre lo previsto, adicionales y segregación. Distingue reserva, "
            "despacho firmado y traslado con acuse, sin duplicar guías. Determina lo pendiente de aclarar "
            "y su valor, incluso tras un recuento. Incluye el control previo a una baja cuando lo establece "
            "Administración. Solo lectura. Indicadores: control_baja, " + ", ".join(inventario.INDICADORES) + ".",
            codigo, ("partida",), con_actas(inventario.conciliar), "INV")
        catalogo["consultar_parte_personal"] = Herramienta(
            parte_personal.DESCRIPCION, dict(codigo, fecha=dict(type="string", maxLength=10)),
            ("partida", "fecha"), partial(consultar_ficha, parte_personal.consultar), "PP")
        catalogo["consultar_avance_corte"] = Herramienta(
            avance_corte.DESCRIPCION, dict(codigo, fecha=dict(type="string", maxLength=10)),
            ("partida", "fecha"), partial(consultar_ficha, avance_corte.contrastar), "AC")
        for rol, clave in ROLES.items():
            descripcion = agentes_obra.ROLES[rol]+" de una partida del cierre."
            if rol == "administracion":
                descripcion += costos_partida.DESCRIPCION
            if rol == "terreno":
                descripcion += (
                    " Consulta mediciones por concepto, partida, corte, unidad y fuente. Indicadores: "
                    + ", ".join(avance_obra.INDICADORES) + ". "
                    "El programa solo valida avance. No deduzcas instalación, aceptación ni pago. "
                    "Usa el indicador exacto para cada meta y cita por separado cada cantidad con su "
                    "concepto, unidad y, si existe, folio. Si falta, consulta GRAIL o explica qué falta."
                )
            catalogo["consultar_"+rol] = Herramienta(descripcion,
                codigo, ("partida",), lambda partida, r=rol: gemelo(r, partida), clave)
        catalogo["simular_programa"] = Herramienta("Recalcula la red cambiando duración total y costo pendiente opcional. "
            "Indicadores: duracion_dias, pendiente_clp, variacion_utilidad_clp, entrega, atraso_dias, utilidad_clp, costo_clp.",
            dict(codigo, dias=dict(type="integer", minimum=1, maximum=3650),
                 pendiente_clp=dict(type="integer", minimum=0, maximum=10**12)),
            ("partida","dias"), simular, "S05")
        catalogo["reconstruir_actas"] = Herramienta(
            "Reconstruye actas históricas de una partida en GRAIL. Usa una meta historica=true. "
            "Requiere partida y al menos un filtro temporal. Sin filtro usa buscar_grail o pide el corte. "
            "al_emitir es el número de promesa y recupera solo lo conocido en ese momento. "
            "No combines al_emitir con otros filtros. "
            "Para la visión corregida usa fecha_hecho (hasta AAAA-MM-DD). Puedes limitar además "
            "el conocimiento por hasta_evento o conocido_hasta (UTC AAAA-MM-DDTHH:MM:SSZ). "
            "Separa contradicciones, no decidas entre versiones enfrentadas.",
            dict(codigo, limite=paginas.LIMITE, desde=paginas.DESDE, fecha_hecho=dict(type="string",maxLength=10),
                 conocido_hasta=dict(type="string",maxLength=20),
                 hasta_evento=dict(type="integer",minimum=1,maximum=10**12),
                 al_emitir=dict(type="integer",minimum=1,maximum=10**12)),
            ("partida",), reconstruir, "GRAIL")
        catalogo["consultar_indice"] = Herramienta("Pronóstico experimental de la promesa abierta al emitir. Indicador: indice.",
            dict(codigo, dimension=dict(type="string", enum=list(DIMENSIONES))),
            ("partida","dimension"), pronostico, "I07")
    if texto_partida is not None:
        grail = catalogo["buscar_grail"]
        catalogo["buscar_grail"] = replace(
            grail, descripcion=grail.descripcion +
            " En modo document hay acceso a los fragmentos autorizados de la partida elegida. "
            "Indicador: subcontrato_clp, importe contratado en CLP. El verificador lo extrae del "
            "contrato vigente si identifica el código, folio y monto en el mismo documento. "
            "Indicador en_taller en puntos si Terreno identifica el tramo sin montaje confirmado. "
            "Indicador lote_sin_muestras si Laboratorio documenta que no recibió muestras de un lote.")
    if pregunta:
        ausentes = clasificacion_partidas.validar_codigos(pregunta, (p["codigo"] for p in obra["partidas"]))
        return catalogo, vigente, ausentes
    return catalogo, vigente


def transmitir(b, sid):
    exigir(isinstance(b, dict) and b.get("consentimiento") is True, "Autoriza la consulta externa.")
    if "accion" in b:
        return _lineas(agentes_obra.operar(b, sid, en_vivo=True))
    # La consulta general de solo lectura conserva su contrato sin historial de partida.
    pregunta = b.get("pregunta")
    exigir(isinstance(pregunta, str) and 0 < len(pregunta.strip()) <= 800, "Revisa la pregunta.")
    oid, revision = numero(b.get("id"), 1), numero(b.get("revision"), 1)
    partida = cadena(b.get("partida"), 1, 20) if b.get("compartir_texto") is True else None
    catalogo, vigente, ausentes = capacidades(sid, oid, revision, texto_partida=partida, pregunta=pregunta)

    eventos = clasificacion_partidas.investigar_con_catalogo(
        investigar, pregunta, [], catalogo, vigente, ausentes)
    return _lineas(dict(e, obra=oid, revision=revision) for e in eventos)


def _lineas(eventos):
    try:
        for e in eventos:
            yield (json.dumps(e,ensure_ascii=False)+"\n").encode()
        return
    except gestion.Acceso as exc:
        codigo = exc.codigo
    except gateway.PerfilCambiado:
        codigo = 409
    except PermissionError:
        codigo = 403
    except ValueError:
        codigo = 422
    except Exception:
        codigo = 500
    yield (json.dumps(dict(tipo="error", codigo=codigo, error="Investigación interrumpida."))+"\n").encode()
