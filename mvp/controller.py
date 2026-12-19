"""Consultas de lectura sobre una única versión del ensayo."""
from contextlib import closing
import sqlite3

import autonomia
import comparacion
import agente_chat
import documentos
import gateway
import gemelos
import memoria
import verificador


class Conflicto(Exception):
    pass


def dinero(n):
    return "$" + f"{n:,}".replace(",", ".")


def responder_tema(tema, panel, recuerdos, partida):
    c, estado = panel["calculo"], panel["estado"]
    v = panel["version"]
    fuente = f"Motor · {c['id']} · v{v}"
    if tema == "investigacion":
        caso = panel["investigacion"]
        fuente = f"Controller · ensayo {caso['ensayo']} · v{v}"
        lineas = [caso["fase"], caso["recomendacion"], *caso["alertas"]]
        lineas.extend(t["nombre"]+" · "+t["pregunta"] for t in caso["tareas"])
        texto = "\n".join(lineas)
    elif tema == "cierre":
        texto = (f"Utilidad proyectada de {dinero(c['utilidad'])} CLP, margen de {c['margen']:.2f} % "
                 f"y costo final de {dinero(c['costo'])}. Entrega prevista el {c['entrega']} "
                 f"frente al compromiso del {c['objetivo']}. Atraso de {c['atraso']} días.")
    elif tema == "ruta":
        claves = ", ".join(c["criticas"]) or "ninguna partida abierta"
        texto = (f"La entrega del {c['entrega']} depende de la ruta crítica. "
                 f"Sin holgura quedan {claves}. El atraso contractual es de {c['atraso']} días. "
                 f"La extensión agrega {dinero(c['extension'])} al costo.")
    elif tema == "partida":
        r = next(f for f in c["partidas"] if f["id"] == partida)
        fuente += f" · {partida}"
        texto = (f"{partida} · {r['nombre']}. Avance aceptado de {r['avance']} de {r['total']} "
                 f"{r['unidad']}. Quedan {r['total']-r['avance']} {r['unidad']} y {dinero(r['etc'])} "
                 f"de costo pendiente. Fin de la partida el {r['proyectado']}, con {r['holgura']} días de holgura.")
        if r["desvio"] > 0:
            texto += f" El costo proyectado supera el presupuesto en {dinero(r['desvio'])}."
    elif tema == "alternativas":
        mejor = next(e for e in c["escenarios"] if e["id"] == c["optima"] and e["disponible"])
        texto = (f"Con la dotación disponible, {mejor['id']} ({mejor['personas']} personas) "
                 "minimiza el costo adicional.")
        if mejor["id"] != c["id"]:
            texto += (f" Frente a {c['id']}, la mejora proyectada de utilidad es "
                      f"{dinero(mejor['utilidad']-c['utilidad'])}.")
        potencial = max(c["escenarios"], key=lambda e: e["utilidad"])
        if potencial["utilidad"] > mejor["utilidad"] and not potencial["disponible"]:
            texto += (f" Si se confirman {potencial['personas']} personas, {potencial['id']} "
                      f"proyecta {dinero(potencial['utilidad']-mejor['utilidad'])} más de utilidad "
                      f"que {mejor['id']} y entrega el {potencial['entrega']}.")
        if estado["reloj"] == "vencida":
            texto += " La oferta venció. Confirma condiciones actualizadas antes de decidir."
        if len({e["entrega"] for e in c["escenarios"]}) == 1:
            texto += " Reforzar P165 no adelanta la recepción. Revisa " + (", ".join(c["criticas"]) or "la ruta") + "."
        for e in c["escenarios"]:
            texto += (f"\n{e['id']} · {e['personas']} personas · {e['entrega']} · utilidad "
                      f"{dinero(e['utilidad'])}" + ("" if e["disponible"] else " · sin dotación suficiente"))
    elif tema == "decision":
        fuente = f"Condiciones y decisiones · v{v}"
        faltan = [nombre for k, nombre in panel["condiciones"].items() if k not in estado["checks"]]
        if estado["decision"]:
            d = estado["decision"]
            texto = f"Jefatura registró la decisión de {d['resultado']} {d['escenario']}."
            if estado.get("control"):
                texto += f" Acta registrada con {estado['control']['avance']} m²."
            elif estado["reloj"] == "sin_acta":
                texto += " Falta el acta del control posterior."
        elif estado["reloj"] != "inicio":
            texto = "La oferta venció. Solicita una oferta vigente antes de decidir."
        elif c["dias"] <= 0:
            texto = "P165 está terminada. No corresponde aprobar un refuerzo."
        elif c["optima"] != c["id"]:
            texto = f"Revisa {c['optima']} antes de decidir. La selección actual no minimiza el costo."
        elif faltan:
            texto = "Antes de aprobar, verifica " + ", ".join(faltan) + "."
        else:
            texto = "Los controles están completos. La decisión corresponde a jefatura."
    elif tema == "promesas":
        fuente = f"Registro de promesas · ensayo {estado['ronda']} · v{v}"
        filas = []
        for p in panel["promesas"]:
            if partida and partida != p["partida"]:
                continue
            r = p["resultado"]
            resultado = ("Sin acta de aceptación." if not r else
                         f"Aceptación el {r['aceptacion']} · " + ("en plazo." if r["plazo"] else f"{r['atraso']} días tarde."))
            score = (f"Índice sintético al emitir {p['indice']}/100." if p["indice"] is not None
                     else "Sin índice compatible.")
            filas.append(f"{p['partida']} · v{p['version_emision']} · meta {p['meta']}. {score} {resultado}")
        texto = "\n".join(filas[:5]) or "No hay compromisos registrados en este alcance."
        if len(filas) > 5:
            texto += "\nSe muestran las cinco últimas promesas."
    elif tema == "memoria":
        fuente = f"GRAIL · ensayo {estado['ronda']} · v{v}"
        if not verificador.comprobar_memoria(panel, recuerdos):
            return dict(tema=tema, texto="Memoria inconsistente. Revisa la sincronización.",
                        fuente=f"Control de contexto · v{v}")
        filas = []
        for r in recuerdos["antecedentes"]:
            if partida and partida not in r["partidas"] + r["criticas"] and r.get("promesa", {}).get("partida") != partida:
                continue
            filas.append(f"v{r['version']} · {r['evento']} · utilidad {dinero(r['utilidad'])} "
                         f"· entrega {r['entrega']} · referencia {r['observacion']}")
        texto = "\n".join(filas[:3]) or "Sin coincidencias en las últimas 30 observaciones verificadas."
        if recuerdos["pendientes"]:
            texto = "Memoria pendiente de sincronización. No se utilizaron antecedentes anteriores."
    else:
        raise ValueError("Tema desconocido.")
    return dict(tema=tema, texto=texto, fuente=fuente)


def consultar(db, panel_fn, b, *, en_vivo=False, adjunto=None, autorizar=None):
    proveedor = b.get("proveedor", "reglas")
    if not isinstance(proveedor, str):
        raise ValueError("Servicio inválido.")
    with closing(sqlite3.connect(db)) as con:
        con.execute("BEGIN")
        panel = panel_fn(con)
        recuerdos = memoria.consultar(con)
    version = panel["version"]
    ensayo = panel["estado"]["ronda"]
    if type(b.get("version")) is not int or b["version"] != version:
        raise Conflicto
    def vigente():
        if autorizar:
            autorizar()
        with closing(sqlite3.connect(db)) as con:
            if con.execute("SELECT MAX(version) FROM eventos").fetchone()[0] != version:
                raise Conflicto

    if b.get("modo") == "chat":
        ejecutar = agente_chat.ejecutar if en_vivo else agente_chat.conversar
        doc = None
        if adjunto:
            panel, doc = documentos.preparar(panel, adjunto)
        return ejecutar(panel, recuerdos, b, vigente, doc)
    if b.get("modo") == "investigar":
        if proveedor!="reglas" and b.get("consentimiento") is not True:
            raise ValueError("Autoriza la investigación externa.")
        resultado = autonomia.investigar(panel, recuerdos, proveedor, vigente)
        vigente()
        return resultado
    pregunta = b.get("pregunta")
    if not isinstance(pregunta, str) or not 3 <= len(pregunta.strip()) <= 500:
        raise ValueError("Escribe una consulta de 3 a 500 caracteres.")
    if proveedor == "reglas":
        pregunta = comparacion.continuar(pregunta, b.get("previas", []))
    if comparacion.detectar(pregunta):
        eventos = comparacion.ejecutar(panel, recuerdos, pregunta, vigente, agente_chat.consultar,
                                       lambda tipo, **campos: dict(tipo=tipo, **campos),
                                       None if proveedor=="reglas" else proveedor)
        r = next(e for e in eventos if e["tipo"]=="resultado")
        bloques = [dict(tema="alternativas", texto=r["texto"], comparativa=r["comparativa"],
                        fuente=f"Motor CPM y costos por terminar · v{version} · " + ", ".join(r["fuentes"])),
                   responder_tema("decision", panel, recuerdos, "P165")]
        return dict(version=version, ensayo=ensayo, obra=panel["calculo"]["obra"],
                    origen="reglas" if r["respaldo_local"] else proveedor, aviso="", bloques=bloques)
    partida, base = verificador.interpretar(pregunta)
    if partida and not any(p["id"] == partida for p in panel["calculo"]["partidas"]):
        raise ValueError("La partida no pertenece a esta obra.")
    temas = base
    origen = "reglas"
    aviso = ""
    if proveedor != "reglas":
        try:
            instrucciones = verificador.instrucciones(version, ensayo, partida)
            propuesta = gateway.solicitar(proveedor, instrucciones, pregunta,
                                           verificador.esquema(version, ensayo, partida))
            temas = verificador.verificar(propuesta, version, ensayo, partida, base)
            origen = proveedor
        except gateway.NoDisponible:
            aviso = "Servicio no disponible. Se usaron reglas locales."
        except ValueError:
            aviso = "El verificador descartó la propuesta recibida. Se usaron reglas locales."
    if not temas:
        raise ValueError("Consulta por utilidad, entrega, ruta, dotación, una partida, promesas, decisiones o memoria.")
    if partida and partida != "P165" and "alternativas" in temas and "partida" not in temas:
        temas = ["partida", *temas]
    bloques = []
    for tema in temas:
        if tema != "gemelos":
            bloques.append(responder_tema(tema, panel, recuerdos, partida))
            continue
        rol = verificador.rol_consulta(pregunta)
        vista = gemelos.proyectar(panel, recuerdos, partida or "P165", rol)
        for ficha in vista["fichas"]:
            titulo = f"{ficha['nombre']} · {vista['partida']} · {ficha['estado']}"
            lineas = [titulo, ficha["tarea"]]
            if rol:
                lineas.extend(f"{k} · {valor}" for k, valor in ficha["datos"])
                for registro in ficha["historial"]:
                    lineas.append(f"Historial GRAIL · v{registro['version']} · {registro['estado']} · "
                                  f"{registro['observacion']}")
            else:
                for k, valor in ficha["datos"]:
                    if k in ("Recepción H05", "Costo pendiente", "Saldo") or (
                            "faltante" in k and not valor.startswith("0.000 ")):
                        lineas.append(f"{k} · {valor}")
            if ficha["control"] and ficha["estado"] != "Confirmado":
                lineas.append(ficha["control"]["pregunta"])
            bloques.append(dict(tema=tema, texto="\n".join(lineas),
                                fuente=f"{ficha['fuente']} · v{version}"))
    vigente()
    return dict(version=version, ensayo=ensayo, obra=panel["calculo"]["obra"],
                origen=origen, aviso=aviso, bloques=bloques)
