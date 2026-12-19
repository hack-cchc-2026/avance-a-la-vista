"""Investigación de lectura. Flash selecciona consultas y fuentes, nunca escribe el cierre."""
import json

import gateway
import gemelos
import motor


def contrastar(panel, fichas):
    """Comprobaciones obligatorias, independientes de las prioridades del modelo."""
    caso, c, s = panel["investigacion"], panel["calculo"], panel["estado"]
    cruces = []

    def agregar(roles, hecho, pregunta):
        cruces.append(dict(roles=roles, hecho=hecho, pregunta=pregunta))

    for f in fichas.values():
        historial = f["historial"]
        if len(historial) >= 2 and historial[0]["estado"] == f["estado"]:
            ultimo, previo = historial[:2]
            if {ultimo["estado"], previo["estado"]} == {"Bloqueado", "Confirmado"}:
                agregar(f["nombre"] + " · GRAIL",
                        f"El reporte pasó de {previo['estado']} en v{previo['version']} a "
                        f"{ultimo['estado']} en v{ultimo['version']}.",
                        "¿Qué respaldo explica el cambio entre las dos versiones?")
    if caso["partida"] != "P165":
        agregar("Dirección y Terreno", caso["recomendacion"],
                "¿Qué duración respaldada corresponde al frente crítico?")
        return cruces
    for promesa in panel["promesas"]:
        if promesa["partida"] != caso["partida"] or promesa["resultado"]:
            continue
        if promesa["equipo_plan"] != s["personas"]:
            agregar("Terreno y Administración",
                    f"La promesa v{promesa['version_emision']} prevé {promesa['equipo_plan']} personas "
                    f"y el escenario usa {s['personas']}.",
                    "¿Se debe actualizar la dotación comprometida antes de comparar el índice?")
    if s.get("control"):
        agregar("Administración y Terreno", caso["recomendacion"],
                "¿Cómo se concilian el avance aceptado y el costo final?")
        return cruces
    if caso["fase"] in ("Rechazada", "Oferta vencida", "Sin refuerzo"):
        return cruces
    if c["revision"] is not None and c["revision"] < c["meta"]:
        agregar("Terreno y Dirección",
                f"El ritmo observado proyecta {c['revision']} m² frente a la meta de {c['meta']} m².",
                "¿Qué frente o rendimiento adicional permitiría alcanzar la meta?")
    if c["placa"] > 0:
        confirmado = "material" in s["checks"]
        agregar("Bodega y Administración",
                f"Faltante original de {c['placa']} m² de placa. La reposición se incluyó en el costo inicial. "
                + ("Bodega confirmó cobertura." if confirmado else "Falta acreditar la cobertura."),
                "¿Qué vale y recepción respaldan la reposición sin duplicar el costo?")
    if caso.get("comparacion"):
        d = caso["comparacion"]
        agregar("Dirección y Administración",
                f"Extensión evitada de {gemelos.clp(d['extension'])} menos refuerzo adicional de "
                f"{gemelos.clp(d['refuerzo'])}. Mejora proyectada de {gemelos.clp(d['utilidad'])}.",
                "¿Qué costos efectivos permitirán conciliar la proyección?")
    return cruces


def simular(panel, prueba):
    c = panel["calculo"]
    if prueba == "ritmo":
        escenario = motor.calcular(dict(panel["estado"], horas=c["obs"]))
        return (f"Si se mantiene el ritmo observado de {c['obs']} h/m² en {c['id']}, "
                f"H05 se proyecta al {escenario['entrega']} con utilidad de "
                f"{gemelos.clp(escenario['utilidad'])}.")
    if prueba == "dotacion":
        return " · ".join(f"{e['personas']} personas, entrega {e['entrega']}, "
                          f"utilidad {gemelos.clp(e['utilidad'])}" +
                          ("" if e["disponible"] else " (sin confirmar)") for e in c["escenarios"])
    return (f"La ruta vigente de H05 pasa por {', '.join(c['criticas']) or 'ningún frente abierto'}. "
            f"Extensión estimada de {gemelos.clp(c['extension'])}.")


def solicitar(proveedor, contexto, instruccion, campos):
    esquema = dict(type="object", properties=campos, required=list(campos), additionalProperties=False)
    plan = gateway.solicitar(proveedor, instruccion + " Responde solo JSON. No añadas campos.",
                             json.dumps(contexto, ensure_ascii=False), esquema)
    if not isinstance(plan, dict) or set(plan) != set(campos):
        raise ValueError
    return plan


def investigar(panel, recuerdos, proveedor, vigente):
    caso = panel["investigacion"]
    partida = caso["partida"]
    if not partida:
        raise ValueError("No hay un frente abierto para investigar.")
    contexto = dict(version=panel["version"], ensayo=caso["ensayo"], partida=partida,
                    fase=caso["fase"], alertas=caso["alertas"],
                    pendientes=[(t["rol"], t["clave"], t["estado"]) for t in caso["tareas"]])
    orden = list(gemelos.ROLES)
    pruebas = ["ruta"]
    if partida == "P165" and not panel["estado"]["decision"] and panel["estado"]["reloj"] == "inicio":
        pruebas.insert(0, "dotacion")
        if panel["calculo"]["obs"]:
            pruebas.insert(0, "ritmo")
    prueba = pruebas[0]
    aviso = ""
    if proveedor != "reglas":
        try:
            plan = solicitar(proveedor, contexto,
                'Prioriza los cuatro gemelos ante el riesgo de obra. Devuelve {"orden":'
                '["terreno","bodega","administracion","direccion"],"prueba":"ruta"} en orden de investigación. '
                'Usa cada rol exactamente una vez. Atiende primero los bloqueos y tareas pendientes. '
                'Elige una prueba para el motor entre ' + json.dumps(pruebas) +
                '. ritmo simula productividad observada, dotacion compara equipos, ruta revisa la extensión.',
                {"orden": dict(type="array", items=dict(type="string", enum=orden)),
                 "prueba": dict(type="string", enum=pruebas)})
            roles = plan["orden"]
            if not isinstance(roles, list) or not all(isinstance(r, str) for r in roles) or sorted(roles) != sorted(orden):
                raise ValueError
            if plan["prueba"] not in pruebas:
                raise ValueError
            orden, prueba = roles, plan["prueba"]
        except (gateway.NoDisponible, ValueError):
            aviso = "No se obtuvo un plan válido. Se aplicó la revisión local."
        vigente()

    fichas = {}
    for rol in orden:
        vista = gemelos.proyectar(panel, recuerdos, partida, rol)
        fichas[rol] = vista["fichas"][0]
    contexto["simulacion"] = simular(panel, prueba)
    cruces = contrastar(panel, fichas)
    opciones = {}
    for rol, f in fichas.items():
        # Solo campos estructurados. Sin referencias, OC, responsables ni identificadores de GRAIL.
        datos = [(k, v) for k, v in f["datos"] if k not in ("OC", "Cuadrilla")]
        opciones[rol] = [("Estado", f["estado"]), *datos]
    seleccion = {rol: len(datos)-1 for rol, datos in opciones.items()}
    if proveedor != "reglas" and not aviso:
        contexto["evidencias"] = {r: dict(enumerate(datos)) for r, datos in opciones.items()}
        contexto["contrastes"] = dict(enumerate(cruces))
        campos = {r: dict(type="integer", enum=list(range(len(datos)))) for r, datos in opciones.items()}
        if cruces:
            campos["prioridad"] = dict(type="integer", enum=list(range(len(cruces))))
        try:
            decision = solicitar(proveedor, contexto,
                "Contrasta las evidencias de los gemelos. Elige por rol el índice entero del dato "
                "más útil para resolver el riesgo actual. Si hay contrastes, prioriza la pregunta más urgente. "
                "Devuelve un objeto plano con estas claves y sus índices permitidos "
                + json.dumps({k: v["enum"] for k, v in campos.items()}), campos)
            if any(type(v) is not int or v not in campos[k]["enum"] for k, v in decision.items()):
                raise ValueError
            if cruces:
                cruces.insert(0, cruces.pop(decision.pop("prioridad")))
            seleccion = decision
        except (gateway.NoDisponible, ValueError):
            aviso = "El servicio ordenó las consultas. Se aplicó la selección local de evidencias."
    fuentes = []
    for rol, f in fichas.items():
        etiqueta, valor = opciones[rol][seleccion[rol]]
        fuentes.append(dict(rol=rol, nombre=f["nombre"], estado=f["estado"], fuente=f["fuente"],
                            dato=etiqueta, valor=valor, historial=f["historial"]))
    return dict(version=panel["version"], ensayo=caso["ensayo"], partida=partida, aviso=aviso,
                origen="reglas" if aviso else proveedor, memoria=vista["memoria"],
                prueba=prueba, simulacion=contexto["simulacion"],
                consultas=fuentes, contrastes=cruces, conclusion=caso["recomendacion"],
                pendientes=caso["tareas"])
