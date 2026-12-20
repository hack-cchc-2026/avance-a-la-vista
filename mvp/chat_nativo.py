"""Adaptador del chat asistido de la demo al ciclo común de OdinIA."""
import frente_demo
from contextlib import closing
from decimal import Decimal, ROUND_HALF_UP
import json
import sqlite3

import gemelos
import costos_partida
import clasificacion_partidas
import cobertura
from agente_obra_nativo import indice
import herramienta_grail
import controller
import documentos
import archivo
import verificador
from harness import Herramienta, investigar
import memoria
import memoria_chat
import promesa_partida
import resguardo
import motor


ROLES = {"R04":"terreno", "P02":"direccion", "B03":"bodega", "T06":"administracion"}
DESCRIPCIONES = {
    "R04": f"Terreno, avance, saldo y productividad. Para disponibilidad de cuadrilla y frentes consulta {frente_demo.PARTIDA}. Solo la confirmación respaldada de Terreno acredita disponibilidad",
    "P02": "Dirección, ruta crítica y fecha de la partida. Indicadores: fin, holgura.",
    "B03": "Bodega por recurso y partida al corte original. Para cada material cita su nombre, "
           "cantidad, unidad y corte. Compara el disponible con lo requerido, sin sumar cuarentena. "
           "Solo si está conciliado, faltante cero acredita suficiencia. Separa materiales con sus citas. "
           "Indicadores: disponible, requerido, cuarentena, faltante.",
    "T06": "Administración, decisión, respaldos y seguimiento de H05." + costos_partida.DESCRIPCION,
}


def documentos_verificados(panel, memoria, partida):
    if not verificador.comprobar_memoria(panel, memoria) or memoria["pendientes"]:
        return dict(sintetico=True, estado="Sin memoria verificada disponible")
    eventos = [e["gemelo"] for e in memoria["antecedentes"]
               if e.get("gemelo", {}).get("partida") == partida]
    docs = memoria.get("documentos", [])
    hechos = archivo.resumen(docs, partida)
    diferencias = archivo.diferencias(docs, partida)
    revisiones = [f"v{d['version']} · {i['campo']} · {i['siguiente']}"
                  for d in docs if d["verificado"] for i in d.get("investigaciones",[])
                  if i["partida"]==partida]
    return dict(sintetico=True, estado="Verificada", investigaciones=" | ".join(revisiones[:6]) or "Sin investigaciones",
                documentos=" | ".join(hechos) or "Sin datos comparables",
                contradicciones=" | ".join(diferencias) or "Sin diferencias registradas", reportes=" · ".join(
        f"{e['rol']} v{e['version']} {e['respuesta']}" for e in eventos[:6]) or "Sin reportes")


def ficha_gemelo(codigo, panel, memoria, partida):
    c, caso = panel["calculo"], panel["investigacion"]
    fila = next((f for f in c["partidas"] if f["id"] == partida), None)
    if not fila:
        return dict(sintetico=True, estado="Partida ausente en el cierre")
    ficha = gemelos.proyectar(panel, memoria, partida, ROLES[codigo])["fichas"][0]
    datos = dict(sintetico=True, rol=ficha["nombre"], estado=ficha["estado"], fuente=ficha["fuente"])
    if codigo == "B03":
        datos.update(partida=partida, recursos=ficha["recursos"])
    for i, (nombre, valor) in enumerate(ficha["datos"]):
        if codigo == "B03" and nombre not in ("Pedido al emitir la promesa", "Respuesta registrada"):
            continue
        if codigo == "T06" and nombre in ("Costo incurrido", "Costo pendiente", "Costo final de la partida"):
            continue
        if codigo == "R04" and nombre == "Respuesta registrada":
            continue  # El estado validado se entrega por separado.
        if nombre not in ("OC", "Cuadrilla"):
            datos[f"d{i}"] = f"{nombre} · {valor}"
    if codigo == "R04" and partida == frente_demo.PARTIDA:
        reporte = panel["estado"].get("reportes", {}).get("terreno", {})
        declaracion = reporte.get("declaracion", {})
        respaldada = (declaracion.get("tipo") in ("Acta o folio declarado", "Archivo declarado")
                      and ficha["estado"] == "Confirmado" and reporte.get("respuesta") == "si"
                      and any(h["version"] == reporte["version"] and h["estado"] == "Confirmado"
                              for h in ficha["historial"]))
        if not respaldada and ficha["estado"] == "Confirmado":
            datos["estado"] = "Declaración sin respaldo verificado"
        datos.update(partida=partida, personas=c["personas"], corte=c["corte"],
                     disponibilidad_respaldada=respaldada,
                     dotaciones_cotizadas=[x["personas"] for x in c["escenarios"]],
                     alcance="Hay cotización, pero no prueba de disponibilidad" if not respaldada
                     else "Confirmación de Terreno para esta dotación. " + declaracion["tipo"])
    if codigo == "P02":
        datos.update(criticas=", ".join(c["criticas"]), fin=fila["proyectado"], holgura=fila["holgura"])
    if codigo == "T06":
        datos.update(costos_partida.campos(fila["pres"], fila["ac"], fila["etc"]))
        datos.update(partida=partida, moneda="CLP", corte=c["corte"])
        datos.update(fase=caso["fase"], pendientes=", ".join(t["rol"] for t in caso["tareas"]) or "Ninguno")
    return datos


TARIFA = ("costo_dia_atraso_clp (CLP por día adicional de atraso, costo incremental de extensión "
          "sin multas, incluso con atraso cero)")


def tarifa():
    return dict(costo_dia_atraso_clp=motor.DIA_COST,
                concepto_tarifa="Costo incremental de extensión por día de atraso, sin multas")


def plazo_sin_oferta(panel, n):
    estado = panel["estado"]
    filas = motor.items(estado)
    _, fin, _, duracion, _ = motor.red(filas, n, estado["horas"])
    atraso = max(0, (fin["RECEP"] - motor.META).days)
    dias = duracion[frente_demo.PARTIDA] if filas[frente_demo.PARTIDA]["avance"] < filas[frente_demo.PARTIDA]["total"] else 0
    return dict(personas=n, dias=dias, entrega=str(fin["RECEP"]), atraso=atraso,
                extension=atraso * motor.DIA_COST, cotizacion=None)


def escenario(panel, personas, alza_materiales=0, alcance="obra"):
    """Datos de simulación, sin seleccionar una alternativa ni redactar una conclusión."""
    c = panel["calculo"]
    oferta = next((x for x in c["escenarios"] if x["personas"] == personas), None)
    if oferta:
        datos = {k: oferta[k] for k in ("entrega","atraso","extension","utilidad","refuerzo","costo")}
        datos.update(neto=oferta["utilidad"]-c["utilidad"], refuerzo_adicional=oferta["refuerzo"]-c["refuerzo"])
    else:
        datos = plazo_sin_oferta(panel, personas)
        datos.update(neto=None, utilidad=None, falta="Cotización de movilización y prima del refuerzo")
    datos.update(**tarifa(), personas=personas, base_personas=c["personas"], objetivo=c["objetivo"],
                 ahorro_extension=c["extension"]-datos["extension"], partida=frente_demo.PARTIDA,
                 alza_materiales_pct=alza_materiales, alcance=alcance, moneda="CLP",
                 vigencia=panel["estado"]["reloj"], supuestos="Sin variación de suministro ni productividad")
    _, _, holguras, _, ruta = motor.red(motor.items(panel["estado"]), personas, panel["estado"]["horas"])
    datos.update(sintetico=True, ruta=ruta, criticas=[p["id"] for p in c["partidas"]
                                     if p["avance"] < p["total"] and holguras[p["id"]] == 0],
                 fuente=dict(motor="CPM", version=panel["version"], corte=c["corte"]),
                 unidad_plazo="días corridos", tiene_cotizacion=bool(oferta),
                 alcance_oferta="La cotización no acredita disponibilidad de personal ni frentes")
    if c["personas"]:
        datos["variacion_dotacion_pct"] = round(100 * (personas - c["personas"]) / c["personas"], 2)
    if alza_materiales:
        ids = [frente_demo.PARTIDA] if alcance == frente_demo.PARTIDA else list(motor.costos)
        if any(panel["estado"]["cambios"].get(k, {}).keys() & {"etc","avance"} for k in ids):
            datos.update(alza_aplicada=False, motivo="Materiales por conciliar tras rectificación")
        else:
            base = sum(int(motor.costos[k]["materiales_clp"]) for k in ids)
            extra = int((base*Decimal(str(alza_materiales))/100).quantize(Decimal(1),rounding=ROUND_HALF_UP))
            datos.update(alza_aplicada=True, materiales_pendientes=base, sobrecosto=extra)
            if oferta:
                datos.update(utilidad_base_sin_alza=oferta["utilidad"], costo_base_sin_alza=oferta["costo"],
                             utilidad=oferta["utilidad"]-extra, costo=oferta["costo"]+extra)
    return datos


def contexto_simulacion(supuestos):
    tasas = set()
    for supuesto in supuestos:
        try:
            datos = json.loads(supuesto)
        except ValueError:
            continue
        if isinstance(datos, dict) and "personas" in datos:
            if datos.get("contrato") != "AG20":
                return dict(ambiguo=True)
            tasa, alcance = datos.get("alza_materiales", 0), datos.get("alcance", "obra")
            if type(tasa) in (float, int) and 0 <= tasa <= 1000 and alcance in ("obra", frente_demo.PARTIDA):
                tasas.add((tasa, alcance))
    if len(tasas) == 1:
        tasa, alcance = tasas.pop()
        return dict(alza_materiales=tasa, alcance=alcance)
    return dict(ambiguo=True) if tasas else {}


def capacidades(db, panel, recuerdos, anterior, vigente=lambda: None, *, pregunta=""):
    def simular(**args):
        if anterior.get("ambiguo") and not {"alza_materiales", "alcance"} <= args.keys():
            return dict(sintetico=True, falta="Hay varios escenarios anteriores. Aclara porcentaje y alcance con el usuario.")
        return escenario(panel, **({k:v for k,v in anterior.items() if k != "ambiguo"} | args))

    c, estado = panel["calculo"], panel["estado"]
    def cierre():
        comparacion = panel["investigacion"].get("comparacion")
        condicion = {}
        if comparacion and len(estado["checks"]) < len(panel["condiciones"]):
            base = next(x for x in c["escenarios"] if x["id"] == comparacion["base"])
            condicion = dict(estado_dotacion="Escenario por respaldar. La utilidad es hipotética, no está aprobada.",
                             utilidad_base_clp=base["utilidad"], personas_base=base["personas"])
        return {k:c[k] for k in ("obra","corte","objetivo","entrega","atraso","criticas","costo","utilidad",
                                  "extension","personas","promesa","margen")} | {
            **condicion, **tarifa(), "sintetico":True, "moneda":"CLP", "version":panel["version"],
            "condiciones_pendientes":[v for k,v in panel["condiciones"].items() if k not in estado["checks"]]}
    contraste = promesa_partida.candidato(pregunta, c)

    def evaluar_promesa(partida=None):
        datos = cierre()
        if partida is not None:
            if not contraste or partida != contraste["partida"]:
                raise ValueError("Falta una partida y una fecha inequívoca en la consulta.")
            datos["contraste_partida"] = contraste
        pendientes = {panel["condiciones"][clave]: nombre
                      for nombre, clave, _ in gemelos.ROLES.values() if clave not in estado["checks"]}
        fechas = {opcion["entrega"] for opcion in c["escenarios"]}
        return dict(datos, responsables_pendientes=pendientes, confirmados=len(estado["checks"]),
                    total_respaldos=len(panel["condiciones"]), vigencia_oferta=estado["reloj"],
                    decision_reservada_a="Jefatura",
                    reforzar_no_cambia_entrega=len(fechas) == 1)

    def pronostico(partida):
        p = next((x for x in panel["promesas"] if x["partida"] == partida and not x["resultado"]), {})
        return indice(p, "plazo", True, dict(obra=c["obra"], partida=partida,
                                             emision=p.get("version_emision"), version=panel["version"]))

    catalogo = {
        "ranking_partidas": clasificacion_partidas.ranking(
            [dict(partida=p["id"], zona=p["zona"], desvio_clp=p["desvio"], etc_clp=p["etc"],
                  holgura=p["holgura"]) for p in c["partidas"]], c["corte"],
            dict(obra=c["obra"], version=panel["version"], sintetico=True), zonas=True),
        "evaluar_promesa": Herramienta(
            "Fuente integral del cierre para credibilidad de la fecha prometida, riesgos, ruta crítica, "
            "confirmaciones por responsable y condiciones para aprobar. No requiere actas. "
            "Indicadores: entrega (obra), objetivo (compromiso de obra), atraso, personas."
            + (" Para la fecha de término indicada por el usuario, pasa partida. "
               "Indicadores de la comparación: fin, diferencia_dias." if contraste else ""),
            {"partida": dict(type="string", enum=[contraste["partida"]])} if contraste else {},
            (), evaluar_promesa, "C01"),
        "consultar_indice": Herramienta("Índice experimental de plazo de la promesa abierta en la demo. Indicador: indice.",
            dict(partida=dict(type="string",maxLength=32)), ("partida",), pronostico, "I07"),
        "cierre": Herramienta("Cierre vigente de obra, contrato, costos, plazo y restricciones pendientes. "
                              "Si hay estado_dotacion, identifica la utilidad como escenario por respaldar y separa la base. "
                              "Indicadores: corte, objetivo, entrega, atraso, costo, utilidad, extension, personas, margen, " + TARIFA + ".",
                             {}, (), cierre, "C01"),
        "buscar_grail": herramienta_grail.demo(db, panel, vigente),
        "simular_dotacion": Herramienta(f"Simula una cuadrilla en {frente_demo.PARTIDA}, la partida con ofertas en esta demo. "
            "Al comparar dotaciones, si se pide el costo de cada opción sin especificar concepto, "
            "desglosa refuerzo y extensión sin pedir aclaración. Planifica una sola meta por indicador "
            "común a todas las dotaciones, incluidos refuerzo y extension. Cita los importes por "
            "alternativa, incluso si valen cero. "
            "Respeta un concepto explícito. El costo total de la obra corresponde a costo. "
            "Repite para cada alternativa. El alza porcentual se aplica a materiales pendientes de la obra "
            f"salvo que se especifique {frente_demo.PARTIDA}. Una simulación no confirma disponibilidad ni suministro. "
            "El plan define el alza y el alcance. Para retirar el alza, declara cero en el plan. "
            "Indicadores: personas, entrega, atraso, "
            "extension, " + TARIFA + ", ahorro_extension, refuerzo (costo total del refuerzo para cada opción), "
            "utilidad, costo, neto, alza_materiales_pct, "
            "sobrecosto, variacion_dotacion_pct. Al comparar costos de refuerzo usa siempre refuerzo. "
            "Solo para diferencias explícitas usa refuerzo_adicional y nombra base_personas en la misma frase. Contexto anterior " + json.dumps(anterior),
            dict(personas=dict(type="integer", minimum=6, maximum=12, enum=[6,8,10,12]),
                 alza_materiales=dict(type="number",minimum=0,maximum=1000),
                 alcance=dict(type="string",enum=["obra",frente_demo.PARTIDA])),
            ("personas",), simular, "S05")
    }
    def promesas(partida):
        filas = []
        for p in panel["promesas"]:
            if p["partida"] != partida:
                continue
            resultado = p["resultado"] or {}
            filas.append(dict(meta=p["meta"], version=p["version_emision"], indice=p["indice"],
                              aceptacion=resultado.get("aceptacion"), atraso=resultado.get("atraso")))
        return dict(sintetico=True, partida=partida, total=len(filas), ultimas=filas[:5])

    def ficha(codigo, partida):
        datos = ficha_gemelo(codigo, panel, recuerdos, partida)
        # La fecha que plantea el usuario viaja con el término proyectado para que el agente pueda compararlas.
        if codigo == "P02" and contraste and contraste["partida"] == partida:
            datos["contraste_partida"] = contraste
        return datos

    codigo_partida = dict(partida=dict(type="string",maxLength=32))
    catalogo["consultar_promesas"] = Herramienta(
        "Metas, aceptación y atraso de las últimas cinco promesas de la partida. Indicadores: meta, atraso, indice.",
        codigo_partida, ("partida",), promesas, "PROMESAS")
    catalogo["contrastar_documentos"] = Herramienta(
        "Contradicciones entre actas y reportes verificados de la partida en GRAIL.",
        codigo_partida, ("partida",), lambda partida: documentos_verificados(panel,recuerdos,partida), "ACTAS")
    for codigo, rol in ROLES.items():
        catalogo["consultar_"+rol] = Herramienta(DESCRIPCIONES[codigo], codigo_partida, ("partida",),
            lambda partida, k=codigo: ficha(k, partida), codigo)
    return catalogo


def ejecutar(db, panel_fn, b, usuario, autorizar):
    pregunta = b.get("pregunta")
    if not isinstance(pregunta,str) or not 1 <= len(pregunta.strip()) <= 800:
        raise ValueError("Revisa la pregunta.")
    with closing(sqlite3.connect(db)) as con:
        con.execute("BEGIN")
        panel = panel_fn(con)
        recuerdos = memoria.consultar(con)
    version, ensayo = panel["version"], panel["estado"]["ronda"]
    if type(b.get("version")) is not int or version != b["version"]:
        raise controller.Conflicto
    import servicio
    adjunto = servicio.adjunto_chat(b, usuario)
    doc, diferencias = None, []
    if adjunto:
        panel, doc = documentos.preparar(panel, adjunto)
        if doc["tipo"] == "texto" and verificador.comprobar_memoria(panel, recuerdos) and not recuerdos["pendientes"]:
            acta = archivo.documento(doc, doc["corte"])
            anteriores = [d for d in recuerdos.get("documentos", []) if d["verificado"]]
            for x in archivo.contrastar(acta, anteriores)[:8]:
                diferencias.append(f"{x['partida']} · {acta['corte']} · {archivo.CAMPOS[x['campo']]} · "
                                   f"v{x['anterior']} {x['ref_anterior']} = {x['antes']} frente a "
                                   f"adjunto {x['ref']} = {x['despues']}")
    def vigente():
        autorizar()
        if adjunto:
            servicio.adjunto_chat(b, usuario)
        with closing(sqlite3.connect(db)) as con:
            if con.execute("SELECT MAX(version) FROM eventos").fetchone()[0] != version:
                raise controller.Conflicto
    vigente()
    ambito = dict(usuario=usuario, obra=0, ensayo=ensayo, version=version, hilo=b.get("hilo"))
    ultimos = []
    historial = memoria_chat.leer(db, **ambito, ultimos_supuestos=ultimos)
    anterior = contexto_simulacion(ultimos)
    yield dict(tipo="cierre", ms=0, version=version, ensayo=ensayo)
    catalogo = capacidades(db,panel,recuerdos,anterior,vigente,pregunta=pregunta)
    if doc:
        visibles = resguardo.fragmentos(doc)
        if not visibles:
            raise ValueError("No hay fragmentos que se puedan compartir. Retira credenciales y contenido activo.")
        fragmentos = list(visibles)
        yield dict(tipo="documento", ms=0, clase=doc["tipo"], fragmentos=len(fragmentos))
        if diferencias:
            yield dict(tipo="contraste", ms=0, cantidad=len(diferencias))
        def leer_adjunto(desde=1):
            ids = fragmentos[desde-1:desde+9]
            return dict(doc, fragmentos={k:visibles[k] for k in ids},
                        confianza="declaración sin contrastar" if doc["tipo"]=="texto" else "simulación",
                        origen="adjunto temporal",
                        total=len(fragmentos), discrepancias=diferencias, aplicado=False)
        catalogo["leer_adjunto"] = Herramienta(
            "Revisa el adjunto autorizado en páginas de diez fragmentos, desde 1. "
            "La planilla es una simulación sin aplicar. Contrasta las discrepancias con la obra.",
            dict(desde=dict(type="integer", minimum=1, maximum=len(fragmentos))), (), leer_adjunto, "DOC")
    ausentes = clasificacion_partidas.validar_codigos(pregunta, (p["id"] for p in panel["calculo"]["partidas"]))
    for e in clasificacion_partidas.investigar_con_catalogo(
            investigar, pregunta, historial, catalogo, vigente, ausentes, anterior=anterior):
        if e["tipo"] == "herramienta" and e.get("codigo") == "DOC":
            # El modelo recibe la página autorizada. La traza pública solo conserva su procedencia.
            e = dict(e, datos={k:v for k,v in e["datos"].items() if k!="fragmentos"})
        if e["tipo"] == "resultado":
            vigente()
            e.update(version=version, ensayo=ensayo)
            if doc:
                # Adjuntos y contenido derivado quedan fuera del contexto persistente.
                e["discrepancias"] = diferencias
                e["citas"] = resguardo.citas_publicas(e)
                yield e
                return
            if not resguardo.reutilizable(e):
                # Una pregunta sin hallazgos da contexto al siguiente turno. Nunca
                # hereda fuentes ni supuestos del plan que pidió la aclaración.
                e["guardado"] = False
                if (e.get("aclaracion") and not any(e.get(k) for k in (
                        "parcial", "compartir_texto", "pasos", "referencias", "fuentes", "suficiencia", "cobertura"))
                        and cobertura.aclaracion_valida(e["texto"])):
                    e["guardado"] = memoria_chat.guardar(
                        db, **ambito, pregunta=pregunta, respuesta=e["texto"], supuestos=[], referencias=[])
                yield e
                return
            supuestos, referencias = [], []
            for paso in e["pasos"]:
                sol = paso["solicitud"]
                if sol["referencia"] not in e["referencias"]:
                    continue
                referencias.append(sol["referencia"]+" "+sol["herramienta"])
                if sol["herramienta"] == "simular_dotacion":
                    datos = paso["datos"]["S05"]
                    if "origen_alza" in datos and datos.get("alza_aplicada") is not False:
                        supuestos.append(json.dumps(dict(contrato="AG20", personas=datos["personas"],
                            alza_materiales=datos["alza_materiales_pct"], alcance=datos["alcance"])))
                for obs in paso["datos"].get("GRAIL",{}).get("evidencias",[]):
                    referencias.append(obs["id"])
            e["guardado"] = memoria_chat.guardar(db, **ambito, pregunta=pregunta, respuesta=e["texto"],
                                                supuestos=supuestos, referencias=referencias)
        yield e


def transmitir(db, panel_fn, b, usuario, autorizar):
    try:
        for e in ejecutar(db, panel_fn, b, usuario, autorizar):
            yield (json.dumps(e,ensure_ascii=False)+"\n").encode()
        return
    except PermissionError:
        error = dict(tipo="error",codigo=403,error="Una consulta excede el alcance autorizado.")
    except controller.Conflicto:
        error = dict(tipo="error",codigo=409,error="Cambió la versión del cierre.")
    except ValueError as exc:
        error = dict(tipo="error",codigo=422,error=str(exc)[:250])
    except Exception:
        error = dict(tipo="error",codigo=500,error="Se interrumpió la investigación. Revisa la sesión y la memoria.")
    yield (json.dumps(error)+"\n").encode()
