"""Investigación de lectura. El agente elige simulaciones sin escribir el cierre."""
import frente_demo
import informe_agente
import herramienta_grail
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
    if caso["partida"] != frente_demo.PARTIDA:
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


def investigar(panel, recuerdos, proveedor, vigente, *, db=None):
    caso = panel["investigacion"]
    partida = caso["partida"]
    if not partida:
        raise ValueError("No hay un frente abierto para investigar.")
    contexto = dict(version=panel["version"], ensayo=caso["ensayo"], partida=partida,
                    fase=caso["fase"], alertas=caso["alertas"],
                    pendientes=[(t["rol"], t["clave"], t["estado"]) for t in caso["tareas"]])
    orden = list(gemelos.ROLES)
    pruebas = ["ruta"]
    if partida == frente_demo.PARTIDA and not panel["estado"]["decision"] and panel["estado"]["reloj"] == "inicio":
        pruebas.insert(0, "dotacion")
        if panel["calculo"]["obs"]:
            pruebas.insert(0, "ritmo")
    fichas = {}
    for rol in orden:
        vista = gemelos.proyectar(panel, recuerdos, partida, rol)
        fichas[rol] = vista["fichas"][0]
    cruces = contrastar(panel, fichas)
    opciones = {}
    for rol, f in fichas.items():
        # Solo campos estructurados. Sin referencias, OC, responsables ni identificadores de GRAIL.
        datos = [(k, v) for k, v in f["datos"] if k not in ("OC", "Cuadrilla")]
        opciones[rol] = [("Estado", f["estado"]), *datos]
    prueba = pruebas[0]
    analisis = {}
    if proveedor != "reglas":
        escenarios = {k:dict(cierre=contexto,gemelos=opciones,contrastes=cruces,
                             simulacion=simular(panel,k)) for k in pruebas}
        analisis = informe_agente.analizar(
            "Investiga el riesgo del frente. Elige la simulación más pertinente entre las disponibles. "
            "Contrasta los cuatro gemelos, explica los bloqueos y qué debe verificar jefatura.",
            escenarios,vigente,proveedor=proveedor,
            grail=herramienta_grail.demo(db, panel, vigente) if db else None)
        prueba = analisis["orden"][0]
    fuentes = []
    for rol, f in fichas.items():
        etiqueta, valor = opciones[rol][-1]
        fuentes.append(dict(rol=rol, nombre=f["nombre"], estado=f["estado"], fuente=f["fuente"],
                            dato=etiqueta, valor=valor, historial=f["historial"]))
    return dict(version=panel["version"], ensayo=caso["ensayo"], partida=partida, aviso="", analisis=analisis,
                origen=proveedor, memoria=vista["memoria"],
                prueba=prueba, simulacion=simular(panel,prueba),
                consultas=fuentes, contrastes=cruces, conclusion=analisis.get("texto",caso["recomendacion"]),
                pendientes=caso["tareas"])
