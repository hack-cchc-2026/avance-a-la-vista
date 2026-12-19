"""Conclusiones estructuradas del evento, publicadas solo tras verificar la proyección."""


def extraer(version, estado, detalle):
    # El evento y su cálculo son la fuente. No persisten razonamientos del chat,
    # instrucciones, motivos de jefatura, nombres, textos de actas ni adjuntos.
    resultado = dict(fuente=f"eventos:{version}", ensayo=estado["ronda"])
    caso = detalle.get("investigacion")
    if caso and caso["version"] == version and caso["ensayo"] == estado["ronda"]:
        resultado["controller"] = dict(
            fase=caso["fase"], partida=caso["partida"],
            propuesta_personas=caso["propuesta"], alertas=len(caso["alertas"]),
            verificaciones=[dict(rol=t["rol"], clave=t["clave"], estado=t["estado"])
                            for t in caso["tareas"]])
        if "comparacion" in caso:
            resultado["controller"]["variacion_clp"] = caso["comparacion"]["utilidad"]

    decision = estado.get("decision")
    if decision and estado.get("reloj") != "sin_acta" and detalle.get("resultado") == decision["resultado"]:
        resultado["decision"] = {k: decision[k] for k in
                                 ("resultado", "escenario", "meta", "revision") if k in decision}

    if "gemelo" in detalle:
        resultado["gemelo"] = {k: detalle["gemelo"][k]
                               for k in ("partida", "rol", "clave", "respuesta")}
    if "promesa" in detalle:
        p = detalle["promesa"]
        resultado["promesa"] = dict(id=p["id"], partida=p["partida"],
                                   fase="verificada" if "aceptacion" in p else "emitida")
        if "aceptacion" in p:
            resultado["promesa"]["cumplida_en_plazo"] = bool(p["plazo"])
    return resultado
