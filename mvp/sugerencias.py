"""Preguntas de solo lectura sobre la misma revisión que se entrega al usuario."""


def cierre(calculo, estado, caso, promesas):
    filas = {p["id"]: p for p in calculo["partidas"]}
    if not filas:
        return []
    preguntas = []
    foco = caso.get("partida")
    criticas = [k for k in calculo["criticas"] if k in filas]
    if criticas:
        k = foco if foco in criticas else criticas[0]
        preguntas.append(f"¿Cómo influye {k} en la ruta crítica y la entrega del {calculo['entrega']}?")
    abierta = next((p for p in promesas if not p["resultado"] and p["partida"] in filas), None)
    if abierta:
        preguntas.append(f"¿Qué falta para verificar la promesa de {abierta['partida']} del {abierta['meta']}?")
    if estado.get("decision") and not estado.get("control"):
        preguntas.append("¿Qué seguimiento tiene la decisión de jefatura?")
    opciones = [e for e in calculo["escenarios"] if e["personas"] != calculo["personas"]]
    if (foco in criticas and opciones and calculo["dias"] and estado.get("reloj") == "inicio"
            and not estado.get("decision")
            and len({e["entrega"] for e in calculo["escenarios"]}) > 1):
        otra = max(opciones, key=lambda e: e["utilidad"])
        preguntas.append(f"¿Cómo cambiarían la utilidad y la entrega de la obra al pasar de "
                         f"{calculo['personas']} a {otra['personas']} personas en {foco}?")
    if foco in filas and any(t["rol"] == "bodega" for t in caso.get("tareas", [])):
        preguntas.append(f"¿Qué informa bodega sobre la reposición de materiales en {foco}?")
    sobrecostos = [p for p in filas.values() if p["desvio"] > 0]
    if sobrecostos:
        k = max(sobrecostos, key=lambda p: p["desvio"])["id"]
        preguntas.append(f"¿En cuánto supera el costo proyectado de {k} a su presupuesto?")
    if caso.get("alertas"):
        preguntas.append("¿Qué alertas debe revisar la jefatura en este corte?")
    if calculo.get("costo"):
        preguntas.append(f"¿Qué costo y utilidad se proyectan al cierre del {calculo['corte']}?")
    return preguntas[:3]


def partida(obra, p, alertas, abierta, tareas, conflictos):
    k = p["codigo"]
    preguntas = []
    if any(not t["cierre"] for t in tareas):
        preguntas.append(f"¿Qué control falta y cuál es el estado del acta de intervención de {k}?")
    if abierta:
        preguntas.append(f"¿Cómo se compara la promesa del {abierta['datos']['meta']} con el fin programado de {k}?")
    if obra["atraso"] and not p["holgura"] and p["avance"] < p["cantidad"]:
        preguntas.append(f"¿Cómo afecta {k} al atraso de la obra y qué fecha de entrega se proyecta?")
    if any(c["estado"] in ("pendiente", "solicitada") for c in conflictos):
        preguntas.append(f"¿Qué contradicciones hay en los documentos de {k}?")
    if any(a["rol"] == "bodega" for a in alertas):
        preguntas.append(f"¿Qué informa bodega sobre el suministro de {k}?")
    if p["real"] + p["pendiente"] > p["precio"] * p["cantidad"]:
        preguntas.append(f"¿Cuánto supera el costo previsto de {k} a su presupuesto?")
    if any(a["rol"] == "terreno" for a in alertas):
        preguntas.append(f"¿Qué alertas de terreno hay en {k}?")
    if p["cantidad"]:
        preguntas.append(f"¿Qué avance y saldo registra {k} en {p['unidad']}?")
    if p["fin"] and not obra["atraso"]:
        preguntas.append(f"¿Qué holgura tiene {k} y cuándo termina?")
    return preguntas[:3]
