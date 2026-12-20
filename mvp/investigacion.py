"""Investigación de H05. Una evaluación por evento, sin llamadas externas."""
import frente_demo
from datetime import datetime, timezone
import re

import gemelos
import motor
import promesas


def tarea(rol, clave, pregunta, estado="pendiente"):
    return dict(rol=rol, nombre=gemelos.ROLES[rol][0], clave=clave,
                pregunta=pregunta, estado=estado)


def revisar_indice(s, c, compromisos):
    p = next((x for x in compromisos if x["partida"] == frente_demo.PARTIDA and not x["resultado"]), None)
    if not p:
        return None
    revision = dict(emision=p["version_emision"], inicial=p["indice"], actual=None,
                    motivo="Falta confirmar la dotación de la promesa.")
    frente = next(x for x in c["partidas"] if x["id"] == frente_demo.PARTIDA)
    reporte = s.get("reportes", {}).get("terreno")
    if p["cantidad"] != frente["total"] - frente["avance"] or p["equipo_plan"] != s["personas"]:
        revision["motivo"] = "El alcance o la dotación difieren de la promesa original."
    elif reporte and reporte["respuesta"] == "si" and reporte["version"] > p["version_emision"]:
        nuevo = promesas.pronosticar(dict(p, equipo_confirmado=s["personas"]))
        if p["indice"] is not None and nuevo.get("huella") == p.get("huella"):
            revision.update(actual=nuevo["indice"], motivo="Solo se actualiza la dotación confirmada por Terreno.")
        else:
            revision["motivo"] = "Sin índice compatible con la emisión."
    return revision


def evaluar(s, c, compromisos, version):
    mejor = next(e for e in c["escenarios"] if e["id"] == c["optima"])
    objetivo = max(c["escenarios"], key=lambda e: e["utilidad"])
    frente = next(x for x in c["partidas"] if x["id"] == frente_demo.PARTIDA)
    alertas = []
    if c["atraso"]:
        alertas.append(f"H05 se proyecta {c['atraso']} días tarde. Extensión estimada de {gemelos.clp(c['extension'])}.")
    if not s.get("control") and c["revision"] is not None and c["revision"] < c["meta"]:
        alertas.append(f"{frente_demo.PARTIDA} proyecta {c['revision']} m² frente a {c['meta']} m² al {frente_demo.DIA_CONTROL}.")
    for p in compromisos:
        if not p["resultado"]:
            fila = next(f for f in c["partidas"] if f["id"] == p["partida"])
            if fila["proyectado"] > p["meta"]:
                alertas.append(f"{p['partida']} prevé terminar el {fila['proyectado']}, después de la promesa del {p['meta']}.")
    caso = dict(version=version, ensayo=s["ronda"], partida=frente_demo.PARTIDA, alertas=alertas,
                tareas=[], indice=revisar_indice(s, c, compromisos), escenario=c["id"],
                entrega=c["entrega"], utilidad=c["utilidad"], propuesta=None)

    if s.get("capacidad") == "si":
        comparacion = next(e for e in c["escenarios"] if e["id"] == s["origen_capacidad"])
        caso["comparacion"] = dict(base=comparacion["id"], utilidad=c["utilidad"]-comparacion["utilidad"],
                                   refuerzo=c["refuerzo"]-comparacion["refuerzo"],
                                   extension=comparacion["extension"]-c["extension"])

    def concluir(fase, mensaje):
        return dict(caso, fase=fase, recomendacion=mensaje)

    d = s["decision"]
    if d:
        if d["resultado"] == "rechazar":
            return concluir("Rechazada", "Jefatura rechazó la medida. No se asignó una tarea.")
        if s.get("control"):
            avance = s["control"]["avance"]
            diferencia = avance - d["meta"]
            if c["revision"] is not None:
                alertas.append(f"Pronóstico previo de {c['revision']} m². Desviación observada de {avance-c['revision']:+.2f} m².")
            if diferencia < 0:
                alertas.append("Terreno debe explicar el déficit y actualizar el programa del próximo corte.")
            return concluir("Control registrado", f"El acta del {frente_demo.DIA_CONTROL} registra {avance} m² frente a una meta de {d['meta']} m² ({diferencia:+} m²). Concilia el costo final.")
        caso["tareas"].append(tarea("administracion", "acta", f"ADM-01 · Registra el avance acumulado del {frente_demo.DIA_CONTROL}. Meta de {d['meta']} m²."))
        return concluir("Falta acta" if s["reloj"] == "sin_acta" else "Seguimiento",
                        "Verifica el resultado de la medida aprobada. El ahorro sigue pendiente de conciliación.")

    if not c["dias"] or len({x["entrega"] for x in c["escenarios"]}) == 1:
        otro = next((k for k in c["criticas"] if k != frente_demo.PARTIDA), None)
        caso["partida"] = otro
        if otro and c["atraso"]:
            respuesta = s.get("restriccion")
            if not respuesta or respuesta == "desconocido":
                caso["tareas"].append(tarea("terreno", "ruta", f"¿Se confirmó la liberación de {otro}?",
                                            respuesta or "pendiente"))
            proximo = {"si": "Actualiza la duración respaldada y recalcula.",
                       "no": "Escala el bloqueo a Dirección y solicita una nueva fecha."}.get(
                           respuesta, "Solicita la evidencia de liberación a Terreno.")
            return concluir("Cambio de ruta", f"Reforzar {frente_demo.PARTIDA} no adelanta H05. Revisa {otro}. {proximo}")
        return concluir("Sin refuerzo", f"El refuerzo de {frente_demo.PARTIDA} no recupera días. Revisa el programa vigente.")
    if s["reloj"] != "inicio":
        return concluir("Oferta vencida", "Solicita una oferta vigente a Administración. No uses precios vencidos para decidir.")
    if mejor["id"] != c["id"]:
        caso["propuesta"] = mejor["personas"]
        return concluir("Cambiar escenario", f"Simula {mejor['id']} con {mejor['personas']} personas. "
                        f"La utilidad proyectada aumenta {gemelos.clp(mejor['utilidad']-c['utilidad'])} frente a {c['id']}.")
    if (not objetivo["disponible"] and objetivo["utilidad"] > c["utilidad"]
            and s.get("capacidad") != "no" and not s["checks"] and not s.get("reportes")):
        extra = objetivo["personas"] - s["personas"]
        caso["propuesta"] = objetivo["personas"]
        caso["tareas"].append(tarea("terreno", "capacidad",
            f"¿Hay {extra} personas adicionales y frentes para trabajar con {objetivo['personas']} en {frente_demo.PARTIDA}?",
            s.get("capacidad") or "pendiente"))
        return concluir("Investigar capacidad", f"Con {objetivo['personas']} personas, la entrega pasaría al "
                        f"{objetivo['entrega']} y la utilidad aumentaría {gemelos.clp(objetivo['utilidad']-c['utilidad'])}. "
                        "Confirma disponibilidad antes de cambiar la simulación.")

    for rol in ("terreno", "bodega", "administracion", "direccion"):
        _, clave, pregunta = gemelos.ROLES[rol]
        if clave in s["checks"]:
            continue
        respuesta = s.get("reportes", {}).get(rol, {}).get("respuesta", "pendiente")
        if rol == "terreno":
            pregunta = f"¿Hay {s['personas']} personas y frentes para la meta de {c['meta']} m²?"
        if rol == "bodega":
            pregunta = (f"¿Está cubierta la reposición de {c['placa']} m² de placa del corte?"
                        if frente["avance"] == motor.base[frente_demo.PARTIDA]["avance"] else
                        "¿Se concilió el nuevo avance con las existencias y la reposición de placa?")
        if rol == "direccion":
            pregunta = f"¿Hay atribuciones y presupuesto para el refuerzo de {gemelos.clp(c['refuerzo'])}?"
        caso["tareas"].append(tarea(rol, clave, pregunta, respuesta))
    bloqueos = [t["nombre"] for t in caso["tareas"] if t["estado"] == "no"]
    if bloqueos:
        return concluir("Bloqueada", "Resuelve el bloqueo informado por " + ", ".join(bloqueos) + " antes de decidir.")
    if caso["tareas"]:
        return concluir("Recopilar evidencia", f"Verifica los respaldos de {c['id']} con {s['personas']} personas. "
                        "La simulación aún no autoriza el gasto.")
    return concluir("Para jefatura", f"Eleva {c['id']} con {s['personas']} personas a jefatura. "
                    f"Refuerzo de {gemelos.clp(c['refuerzo'])}, entrega {c['entrega']} y utilidad estimada de {gemelos.clp(c['utilidad'])}. "
                    f"Verifica {c['meta']} m² el {frente_demo.DIA_CONTROL}.")


def declaracion_terreno(ref, usuario):
    # Una referencia declarada no acredita por sí misma un documento.
    tipo = "Declarada sin documento"
    if re.search(r"\.(?:pdf|docx?|xlsx?|csv|png|jpe?g)$", ref, re.I):
        tipo = "Archivo declarado"
    elif re.search(r"\b(?:acta|folio)\b[ #°.:_-]*[a-z-]*\d", ref, re.I):
        tipo = "Acta o folio declarado"
    return dict(autor=usuario, tipo=tipo,
        hora=datetime.now(timezone.utc).isoformat(timespec="seconds"))


def responder(s, b, caso, *, usuario=None):
    """Solo se aceptan tareas vigentes y el rol al que fueron asignadas."""
    t = next((x for x in caso["tareas"] if x["clave"] == b.get("clave") and x["rol"] == b.get("gemelo")), None)
    if not t or caso["partida"] != b.get("partida"):
        raise ValueError("La solicitud ya no está pendiente para ese rol y partida.")
    clave = t["clave"]
    detalle = dict(referencia=promesas.texto(b, "referencia"))
    if clave == "acta":
        avance = b.get("avance")
        f = motor.items(s)[frente_demo.PARTIDA]
        if type(avance) is not int or not f["avance"] <= avance <= f["total"]:
            raise ValueError(f"El avance acumulado debe estar entre el último cierre y el total de {frente_demo.PARTIDA}.")
        s["control"] = dict(avance=avance, fecha=str(frente_demo.CONTROL))
        detalle["control"] = s["control"]
        respuesta = "si"
    else:
        respuesta = b.get("respuesta")
        if respuesta not in ("si", "no", "desconocido"):
            raise ValueError("Respuesta inválida.")
        if clave == "ruta":
            s["restriccion"] = respuesta
        elif clave == "capacidad":
            s["capacidad"] = respuesta
            if respuesta == "si":
                anterior = motor.calcular(s)
                s["origen_capacidad"] = anterior["id"]
                s.update(personas=caso["propuesta"], checks={"personal": "Confirmación simulada"}, reportes={})
                detalle["impacto"] = motor.delta(anterior, motor.calcular(s))
                clave = "personal"
        else:
            raise ValueError("Usa la respuesta del gemelo para este respaldo.")
    reporte = dict(rol=t["rol"], clave=clave, respuesta=respuesta, partida=caso["partida"], version=b["version"]+1)
    estado = gemelos.ESTADOS[respuesta]
    if t["clave"] == "capacidad":
        reporte["declaracion"] = declaracion_terreno(detalle["referencia"], usuario)
        if respuesta == "si":
            estado = "Escenario por respaldar"
    if clave == "personal":
        s["reportes"]["terreno"] = reporte
    detalle["gemelo"] = reporte
    return t["nombre"]+" · "+t["clave"]+" · "+estado, s, detalle
