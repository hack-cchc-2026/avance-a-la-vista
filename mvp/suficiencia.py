"""Auditoría de fuentes por objetivo. El modelo decide cómo buscar y redacta la respuesta."""

import frente_demo
import json
import re
from collections import defaultdict

import alcance_obra
import avance_obra
import cambios_contrato
import costos_partida
import estado_pago
import inventario
import respaldo_contrato
import retrabajo
import bloqueos
from afirmaciones import CITAS, extraer, normalizar, unidad

ESTADOS = {
    "sin_conciliar": "Alza sin aplicar por falta de conciliación",
    "sin_cotizacion": "Falta cotización del refuerzo",
    "sin_consulta": "Sin consulta pertinente",
    "sin_resultados": "Sin coincidencias en las fuentes consultadas",
    "otra_pagina": "Quedan resultados por consultar",
    "sin_hechos": "Acta sin hechos verificables",
    "truncamiento": "La evidencia supera el límite de caracteres",
    "memoria_desactivada": "Memoria documental desactivada",
    "sincronizacion": "Sincronización pendiente",
    "historica": "Solo evidencia histórica",
    "contradiccion": "Fuentes en contradicción",
    "no_disponible": "Fuente no disponible",
    "sin_desglose": "Falta responder por separado con su cita",
    "sin_cita": "Falta citar el resultado",
    "sin_hecho": "Falta verificar el indicador",
    "recuperada": "Fuente localizada",
    "confirmada": "Con respaldo",
    "solo_cita": "Fuente citada · interpretación sin verificar",
}


def firma(nombre, argumentos):
    """Detecta duplicados sin enviar una segunda consulta a la fuente."""
    filtros = dict(argumentos)
    if nombre in ("buscar_grail", "reconstruir_actas"):
        filtros.setdefault("desde", 0)
        filtros.setdefault("limite", 8)
    if nombre == "buscar_grail":
        filtros.setdefault("modo", "cascade")
        if "consulta" in filtros:
            filtros["consulta"] = " ".join(filtros["consulta"].casefold().split())
        if "entidad" in filtros:
            filtros["entidad"] = filtros["entidad"].strip().upper()
    return nombre, json.dumps(filtros, sort_keys=True, ensure_ascii=False)


def contiene(codigo, contenido):
    return not codigo or re.search(r"(?<![\w-])" + re.escape(codigo) + r"(?![\w-])", contenido, re.IGNORECASE)


def coincide(meta, fila, solicitud):
    # Nunca tomar el identificador del texto de la consulta ni de un vecino del grafo.
    contenido = json.dumps(fila.get("contenido", fila), ensure_ascii=False)
    if fila.get("tipo") == "acta" and fila.get("fragmento"):
        # El encabezado verificado puede identificar un contrato o folio sin
        # repetirlo en cada línea. No admitir el filtro de la solicitud.
        ubicacion = fila.get("ubicacion")
        if (not isinstance(ubicacion, dict) or ubicacion.get("ref") != fila["fragmento"]
                or not isinstance(fila.get("contenido"), str) or not fila["contenido"].strip()):
            return False
        contenido += " " + (fila.get("folio") or "") + " " + (ubicacion.get("asunto") or "")
    partida = meta.get("partida")
    directa = fila.get("partida") or solicitud["argumentos"].get("partida")
    if partida and directa and partida.upper() != str(directa).upper():
        return False
    if solicitud["herramienta"] == "conciliar_retrabajo" and meta.get("indicador") in (
            "observado_lote", "observado_lote_pct"):
        return bool(fila.get("lote") and fila["lote"] == meta.get("identificador", "").upper())
    if solicitud["herramienta"] == "conciliar_inventario":
        return inventario.corresponde(meta, fila)
    if solicitud["herramienta"] == "conciliar_estado_pago":
        return estado_pago.corresponde(meta, fila)
    if solicitud["herramienta"] == "conciliar_cambios" and meta.get("indicador") == "descubierto_clp":
        # Comprobar la orden entre los operandos del cierre, no por coincidencia textual.
        ordenes = cambios_contrato.ORDEN.findall(normalizar(meta["objetivo"]))
        if not all(cambios_contrato.orden_vigente(fila, oc) for oc in ordenes):
            return False
    if (
        partida
        and not directa
        and solicitud["herramienta"] == "buscar_grail"
        and partida not in fila.get("entidades", [])
        and not contiene(partida, contenido)
    ):
        return False
    return bool(contiene(meta.get("identificador"), contenido))


def indicador(meta, campo):
    if alcance_obra.subcontrato(meta):
        return campo == "subcontrato_clp"
    solicitado = normalizar(meta.get("indicador", "")).replace(" ", "_")
    if solicitado == "regularizar_clp":
        return campo == "descubierto_clp"
    if not solicitado:
        return True
    grupo = {"dotacion", "personas", "personal", "trabajadores"}
    return solicitado == campo or (solicitado in grupo and campo in grupo)


def pertinente(meta, h, nombre):
    """Contrastar los calificadores sobre un solo hecho, sin combinar filas de la cita."""
    if nombre == "consultar_administracion":
        solicitado = normalizar(meta.get("indicador", "")).replace(" ", "_")
        if solicitado in costos_partida.ALIAS:
            meta = dict(meta, indicador=costos_partida.ALIAS[solicitado])
    if not indicador(meta, h.indicador) or (h.historico and not meta.get("historica")):
        return False
    if h.ruta.startswith("/original/"):
        return False
    if meta.get("partida") and h.partida and meta["partida"].upper() != h.partida.upper():
        return False
    if nombre == "conciliar_cambios" and meta.get("indicador") == "regularizar_clp":
        if not h.ruta.startswith("/regularizar_clp/") or meta.get("identificador"):
            return False
    elif nombre == "conciliar_cambios" and h.indicador in (
            "descubierto_clp", cambios_contrato.EJECUTADO, "sin_orden_firmada"):
        pedidos = set(cambios_contrato.CAMBIO.findall(normalizar(meta["objetivo"])))
        if meta.get("identificador"):
            codigo = normalizar(meta["identificador"])
            if h.indicador != "descubierto_clp" or codigo != cambios_contrato.orden_incluida(normalizar(meta["objetivo"])):
                pedidos.add(codigo)
        if (pedidos or h.indicador == "descubierto_clp") and pedidos != ({h.orden.lower()} if h.orden else set()):
            return False
    unidades = {h.unidad}
    if h.unidad.startswith("clp/"):
        unidades.add("clp")
    estados = {normalizar(h.estado)}
    # «Aceptado» describe la medición en sí. «Vigente» califica el documento.
    if h.indicador in avance_obra.INDICADORES:
        estados.add(h.indicador)
    if ((meta.get("fecha") and meta["fecha"] != h.corte)
            or (meta.get("unidad") and unidad(meta["unidad"]) not in unidades)
            or (meta.get("estado") and normalizar(meta["estado"]) not in estados)
            or (nombre not in ("conciliar_estado_pago", "conciliar_inventario") and meta.get("folio")
                and meta["folio"].upper() != h.folio.upper())):
        return False
    if alcance_obra.subcontrato(meta):
        codigo = meta.get("identificador", "").upper()
        pedidos = {x.upper() for x in alcance_obra.SC.findall(meta["objetivo"])}
        return (nombre == "buscar_grail" and h.ruta == "/contenido" and h.orden and h.folio
                and h.partida and h.estado == "vigente"
                and h.unidad == "clp" and (not codigo or codigo in (h.orden, h.folio.upper()))
                and (not pedidos or pedidos == {h.orden}))
    return True


def misma_hoja(h, prefijo, citado):
    ruta = prefijo.rstrip("/") + h.ruta
    return (citado["ruta"] == ruta and h.indicador == citado["indicador"]
            and all(str(citado.get(campo, "")) == getattr(h, campo)
                    for campo in ("valor", "unidad", "corte", "estado", "orden", "folio")))


def revisar(meta, pasos, citas, vinculados):
    estados = defaultdict(list)
    valores = defaultdict(lambda: defaultdict(set))
    consultadas = {firma(s["herramienta"], s.get("argumentos", {})) for s in (p["solicitud"] for p in pasos)
                   if s["herramienta"] in ("buscar_grail", "reconstruir_actas")}
    for paso in pasos:
        sol = paso["solicitud"]
        nombre, ref = sol["herramienta"], sol["referencia"]
        if nombre not in meta["herramientas"]:
            continue
        datos = next(iter(paso["datos"].values()))
        if (nombre == "simular_programa" and not alcance_obra.escenario_valido(meta, sol, datos)
                or nombre not in ("simular_programa", "simular_dotacion") and alcance_obra.hipotesis(meta)
                or alcance_obra.subcontrato(meta) and nombre != "buscar_grail"):
            estados["sin_hecho"].append(ref)
            continue
        if datos.get("memoria_desactivada") is True:
            estados["memoria_desactivada"].append(ref)
            continue
        if (nombre == "cierre" and meta.get("partida") and meta.get("indicador", "").endswith("_clp")
                and isinstance(datos.get("fuente"), dict) and "obra" in datos["fuente"]):
            estados["sin_hecho"].append(ref)
            continue
        if nombre in ("consultar_avance_corte", "consultar_parte_personal"):
            if datos.get("estado") == "pendiente":
                estados["sincronizacion"].append(ref)
                continue
            if datos.get("estado") == "contradiccion":
                estados["contradiccion"].append(ref)
                continue
        if nombre == "consultar_corte_economico":
            # Ni una partida ni un corte distinto quedan respaldados por el total de la ficha.
            clave = meta.get("identificador")
            if meta.get("partida") or (clave and clave not in (datos.get("corte"), str(datos.get("numero_corte")))):
                estados["sin_resultados"].append(ref)
                continue
        estado = normalizar(datos.get("estado", ""))
        grail = nombre in ("buscar_grail","reconstruir_actas")
        inicial = nombre == "conciliar_cambios" and meta.get("indicador") == "utilidad_inicial_clp"
        independiente = nombre == "conciliar_retrabajo" and retrabajo.acreditado(datos, meta.get("indicador"))
        if (nombre in ("conciliar_cambios", "conciliar_retrabajo", "comparar_despachos",
                       "conciliar_estado_pago", "conciliar_inventario")
                and ((estado != "conciliado" and not independiente) or (meta.get("historica") and not inicial))):
            motivo = {"pendiente": "sincronizacion", "incompleto": "sin_hecho",
                      "contradiccion": "contradiccion", "conciliado": "sin_resultados"}
            estados[motivo.get(estado, "no_disponible")].append(ref)
            continue
        if grail and datos.get("filtrado"):
            estados["no_disponible"].append(ref)
            estados["filtrado"].append(ref)
            continue
        if estado in (
            "no_disponible",
            "inconsistente",
            "desactualizada",
            "sin memoria verificada disponible",
        ):
            estados["no_disponible"].append(ref)
            continue
        if grail and bloqueos.sincronizando(datos):
            estados["sincronizacion"].append(ref)
            continue
        if grail:
            if estado == "parcial" and not datos.get("truncamiento"):
                estados["no_disponible"].append(ref)
                continue
            if "siguiente" in datos:
                otra = dict(sol.get("argumentos", {}), desde=datos["siguiente"])
                if firma(nombre, otra) not in consultadas:
                    estados["otra_pagina"].append(ref)
            elif datos.get("truncamiento"):
                estados["truncamiento"].append(ref)
            if datos.get("sin_hechos") and not datos.get("evidencias"):
                estados["sin_hechos"].append(ref)
        if alcance_obra.subcontrato(meta) and estado != "verificada":
            estados["sin_hecho"].append(ref)
            continue
        if nombre == "simular_dotacion" and datos.get("alza_aplicada") is False:
            estados["sin_conciliar"].append(ref)
            continue
        if set(datos) == {"falta"} or estado == "partida ausente en el cierre" or datos.get("total") == 0:
            estados["sin_resultados"].append(ref)
            continue
        bodega = nombre == "consultar_bodega" and "recursos" in datos
        medicion = (nombre == "consultar_terreno" and "mediciones" in datos
                    and normalizar(meta.get("indicador", "")) in avance_obra.INDICADORES)
        grupo = "mediciones" if medicion else "recursos" if bodega else "evidencias" if grail else None
        filas = datos.get(grupo, []) if grupo else [datos]
        estados["sin_resultados"].append(ref)
        for i, fila in enumerate(filas):
            if not coincide(meta, fila, sol):
                continue
            if bodega and not fila.get("conciliado"):
                estados["sin_hecho"].append(ref)
                continue
            historica = (
                fila.get("tipo") == "Línea base"
                or fila.get("vigencia") == "historica"
                or datos.get("vigencia") == "historica"
            )
            if historica and not meta.get("historica"):
                estados["historica"].append(ref)
                continue
            if not historica and meta.get("historica") and grail:
                continue
            diferencias = fila.get("contradicciones")
            if (diferencias and diferencias != "Sin diferencias registradas") or fila.get("contradiccion"):
                estados["contradiccion"].append(ref)
                continue
            prefijo = f"/{grupo}/{i}/" if grupo else "/"
            if grail and meta.get("identificador"):
                for h in extraer(fila):
                    if h.orden == meta["identificador"].upper() and h.indicador == "estado":
                        valores[(h.orden, h.corte, "estado")][h.estado].add(ref)
            requiere_hecho = bool(meta.get("indicador") or alcance_obra.subcontrato(meta)
                                  or any(meta.get(k) for k in ("fecha", "estado", "unidad", "folio")))
            if requiere_hecho:
                if (
                    nombre == "simular_dotacion"
                    and fila.get("tiene_cotizacion", fila.get("cotizacion_disponible")) is False
                    and bloqueos.necesita_cotizacion(meta)
                    and fila.get(meta.get("indicador")) is None
                ):
                    estados["sin_cotizacion"].append(ref)
                    continue
                hechos = [
                    h
                    for h in extraer(fila)
                    if pertinente(meta, h, nombre)
                ]
                if not hechos:
                    estados["sin_hecho"].append(ref)
                    continue
                # Dos simulaciones son hipótesis distintas. Comparar solo hechos
                # de la misma medida, contexto y corte, sin mezclar escenarios.
                if grail or bodega:
                    for h in hechos:
                        entidad = fila["recurso"] if bodega else h.orden
                        clave = (h.partida or meta.get("partida"), entidad, h.corte, h.indicador, h.unidad)
                        valores[clave][h.valor].add(ref)
            if citas is None:
                estados["recuperada"].append(ref)
            elif ref[1:] not in citas:
                estados["sin_cita"].append(ref)
            elif nombre == "conciliar_cambios" and meta.get("indicador") == "regularizar_clp" and (
                len(hechos) != len(datos["regularizar_clp"]) or not all(
                    any(misma_hoja(h, prefijo, citado) for citado in vinculados.get(ref[1:], []))
                    for h in hechos
                )
            ):
                estados["sin_desglose"].append(ref)
            elif requiere_hecho and not any(
                misma_hoja(h, prefijo, citado)
                for citado in vinculados.get(ref[1:], []) for h in hechos
            ):
                estados["sin_hecho"].append(ref)
            elif grail and not requiere_hecho and any(
                h.get("historico") for h in vinculados.get(ref[1:], [])
            ) and not any(
                h.get("ruta", "").startswith(prefijo) for h in vinculados.get(ref[1:], [])
            ):
                # Una cita puede incluir varios cierres. Una fila vigente sin
                # vínculo no acredita el hecho de otra fila de la misma cita.
                estados["sin_hecho"].append(ref)
            elif bodega and meta.get("identificador") and not any(
                h["ruta"].startswith(prefijo) for h in vinculados.get(ref[1:], [])
            ):
                estados["sin_hecho"].append(ref)
            else:
                estados["confirmada"].append(ref)
    for variantes in valores.values():
        if len(variantes) > 1:
            estados["contradiccion"].extend(sorted(set().union(*variantes.values())))
    prioridad = [
        "contradiccion",
        "confirmada",
        "recuperada",
        "sin_desglose",
        "sin_conciliar",
        "sin_cotizacion",
        "sin_cita",
        "memoria_desactivada",
        "sincronizacion",
        "otra_pagina",
        "truncamiento",
        "sin_hecho",
        "sin_hechos",
        "historica",
        "no_disponible",
        "sin_resultados",
    ]
    clave = next((k for k in prioridad if estados[k]), "sin_consulta")
    return {
        "id": meta["id"],
        "objetivo": meta["objetivo"],
        "estado": clave,
        "detalle": ("Lectura limitada por permisos o privacidad"
                    if clave == "no_disponible" and estados["filtrado"] else ESTADOS[clave]),
        "referencias": list(dict.fromkeys(estados[clave])),
    }


def por_escenario(meta, pasos, citas, vinculados, personas):
    if not personas or meta["herramientas"] != ["simular_dotacion"] or not meta.get("indicador"):
        return revisar(meta, pasos, citas, vinculados)
    # Una simulación adicional de referencia no puede cubrir la magnitud
    # ausente en el escenario solicitado. Comparar todos los extremos.
    resultados = []
    for n in personas:
        escenario = [
            p
            for p in pasos
            if p["solicitud"]["herramienta"] == "simular_dotacion"
            and p["solicitud"]["argumentos"].get("personas") == n
        ]
        item = revisar(meta, escenario, citas, vinculados)
        if item["estado"] not in ("confirmada", "recuperada"):
            item["detalle"] += f" · {n} personas"
            return item
        resultados.append(item)
    return {**resultados[0], "referencias": [r for m in resultados for r in m["referencias"]]}


def evaluar(metas, pasos, citas=None, vinculados=None, texto="", personas=()):
    balance = [por_escenario(m, pasos, citas, vinculados or {}, personas) for m in metas]
    if citas is not None:
        # Una única mención de la misma herramienta no acredita varias
        # subpreguntas sin indicador. Reservar una frase citada por objetivo.
        segmentos = []
        inicio = 0
        for numero, grupo in enumerate(CITAS.finditer(texto), 1):
            contenido = normalizar(texto[inicio : grupo.start()]).strip(" .-*\n")
            inicio = grupo.end()
            if contenido:
                segmentos.append((numero, contenido, set(re.findall(r"E[0-9]+", grupo[0]))))
        inventarios = {
            p["solicitud"]["referencia"] for p in pasos if p["solicitud"]["herramienta"] == "consultar_bodega"
        }
        propias = set()
        for paso in pasos:
            datos = next(iter(paso["datos"].values()))
            origen = datos.get("fuente")
            if ((isinstance(origen, dict) and "obra" in origen)
                    or any(str(e.get("fuente", "")).startswith("memoria_obra:")
                           for e in datos.get("evidencias", []))):
                propias.add(paso["solicitud"]["referencia"])
        usados = set()
        for meta, item in zip(metas, balance):
            if (item["estado"] == "confirmada" and alcance_obra.subcontrato(meta)
                    and respaldo_contrato.pendiente(texto)):
                item.update(estado="sin_hecho", detalle=ESTADOS["sin_hecho"])
            if item["estado"] != "confirmada" or meta.get("indicador"):
                continue
            for numero, frase, referencias in segmentos:
                fuentes = referencias.intersection(item["referencias"])
                if frase in usados or not fuentes:
                    continue
                usados.add(frase)
                # Cada frase debe tener respaldo propio. Las metas cualitativas
                # de bodega exigen una relación contrastada con el saldo.
                # Una cifra de stock real por sí sola no confirma la suficiencia.
                if not any(
                    h.get("segmento") == numero
                    and h["indicador"] != "corte"
                    and (h["indicador"] != "sin_orden_firmada" or not meta.get("identificador")
                         or h.get("orden") == meta["identificador"].upper())
                    and (ref not in inventarios or h.get("relacion"))
                    and (ref not in propias or h.get("relacion") or h["indicador"] == "referencia_documental")
                    for ref in fuentes
                    for h in (vinculados or {}).get(ref[1:], [])
                ):
                    item.update(estado="solo_cita", detalle=ESTADOS["solo_cita"])
                break
            else:
                item.update(estado="sin_desglose", detalle=ESTADOS["sin_desglose"])
    return balance


def orientar(balance, disponibles):
    faltan = [
        m["id"] + " · " + m["detalle"]
        for m in balance
        if m["estado"] not in ("confirmada", "recuperada", "solo_cita")
    ]
    if not faltan:
        return ""
    estados = {m["estado"] for m in balance}
    indicaciones = {
        "sin_resultados": "Reformula la búsqueda o cambia los filtros.",
        "otra_pagina": "Continúa la consulta con los mismos filtros y desde igual a siguiente.",
        "truncamiento": "Acota los filtros para recuperar un resultado más breve.",
        "sin_hechos": "Consulta otra fuente autorizada o solicita la medición que falta.",
        "memoria_desactivada": "Busca otra fuente autorizada. No pidas esperar ni reintentar.",
        "sincronizacion": "Usa otra fuente autorizada o deja pendiente la sincronización.",
        "no_disponible": "Busca otra fuente autorizada para esa meta o explicita la indisponibilidad.",
        "sin_cotizacion": "Mantén los plazos comprobados. Para los importes pendientes hace falta cotización.",
        "sin_conciliar": "Señala la conciliación pendiente y omite los importes sin ajustar.",
    }
    ruta = (
        "No repitas consultas. " + " ".join(v for k, v in indicaciones.items() if k in estados)
        if disponibles
        else "Sin más herramientas. Cita los hechos confirmados y explicita los límites."
    )
    return (
        "Objetivos por resolver. "
        + ". ".join(faltan)
        + ". "
        + ruta
        + (
            " Distingue antecedentes históricos del estado actual. Una búsqueda vacía no demuestra inexistencia. "
            "No deduzcas causas ni resuelvas contradicciones sin evidencia."
        )
    )


def simulaciones(pasos, personas):
    """Reconstruir solo valores de las simulaciones ejecutadas y auditadas."""
    lineas = {}
    for paso in pasos:
        solicitud = paso["solicitud"]
        n = solicitud["argumentos"].get("personas")
        if solicitud["herramienta"] != "simular_dotacion" or n not in personas:
            continue
        datos = paso["datos"].get("S05", {})
        if datos.get("personas") != n or datos.get("alza_aplicada") is False or not datos.get("entrega"):
            continue
        medidas = [f"entrega proyectada para el {datos['entrega']}"]
        for clave, nombre in (("utilidad", "utilidad"), ("refuerzo", "refuerzo total"),
                              ("extension", "extensión"), ("costo_dia_atraso_clp", "por día de atraso")):
            if type(datos.get(clave)) is int:
                monto = f"${datos[clave]:,}".replace(",", ".")
                medidas.append(f"{nombre} {monto}")
        if not datos.get("tiene_cotizacion", datos.get("cotizacion_disponible")):
            medidas.append("sin cotización para calcular la utilidad")
        if datos.get("alza_materiales_pct"):
            medidas.append(f"alza de materiales del {datos['alza_materiales_pct']} % en {datos['alcance']}")
        ref = solicitud["referencia"]
        lineas[n] = (ref, f"- {n} personas, " + ", ".join(medidas) + f" [{ref}].")
    return [lineas[n] for n in personas if n in lineas]


def _medida(h):
    campo = h["indicador"].replace("_", " ")
    valor = h.get("valor")
    unidad = h.get("unidad", "")
    historico = h.get("historico")
    if campo == "atraso":
        frase = f"El atraso era de {valor} días" if historico else f"Atraso de {valor} días"
    elif campo == "entrega":
        frase = f"La entrega se proyectaba para {valor}" if historico else f"Entrega proyectada para {valor}"
    elif campo == "personas":
        frase = f"Se consideraban {valor} personas" if historico else f"La dotación es de {valor} personas"
    else:
        medida = str(valor)
        if unidad and unidad != campo:
            medida += " " + ("CLP" if unidad == "clp" else unidad)
        if campo.endswith(" clp"):
            campo = campo[:-4]
        frase = f"{campo.capitalize()} de {medida}"
    for k in ("partida", "orden"):
        if h.get(k):
            frase += f" en {h[k]}"
    if h.get("corte"):
        frase += f" al {h['corte']}"
    if historico:
        frase = "En un cierre anterior, " + frase[0].lower() + frase[1:]
    return frase


def promesa_vigente(pasos):
    """La evaluación autorizada ya contiene el dictamen y sus restricciones."""
    for paso in pasos:
        sol = paso["solicitud"]
        datos = paso["datos"].get("C01", {})
        if sol["herramienta"] != "evaluar_promesa" or datos.get("obra") != "DEMO-01":
            continue
        ref = sol["referencia"]
        lineas = [
            f"La promesa está {datos['promesa'].lower()}. El cierre vigente con {datos['personas']} personas "
            f"proyecta la entrega para {datos['entrega']}, con {datos['atraso']} días de atraso [{ref}].",
            f"Partidas sin holgura en la ruta crítica: {', '.join(datos['criticas'])} [{ref}].",
        ]
        if datos["reforzar_no_cambia_entrega"]:
            lineas.append(f"Reforzar {frente_demo.PARTIDA} no cambia la entrega [{ref}].")
        if datos["responsables_pendientes"]:
            pendientes = ", ".join(f"{tema} ({quien})" for tema, quien in datos["responsables_pendientes"].items())
            lineas.append(f"Falta confirmar {pendientes} [{ref}].")
        return ref, "\n".join(lineas)


def validar_vigencia(texto, hechos):
    """Una fecha coincidente no convierte un antecedente en el cierre vigente."""
    segmentos = {h.get("segmento") for filas in hechos.values() for h in filas if h.get("historico")}
    inicio = 0
    for i, cita in enumerate(CITAS.finditer(texto), 1):
        frase = normalizar(texto[inicio:cita.start()])
        inicio = cita.end()
        if i in segmentos and not re.search(
                r"\b(anterior(?:es)?|historic[ao]s?|original(?:es)?|linea base|previos?|previas?)\b", frase):
            raise ValueError("Indica en la misma frase que el dato corresponde a un cierre anterior.")


def _clasificacion(pasos, refs):
    """Publicar las filas del motor en el orden recibido, sin inventar desvíos."""
    for paso in pasos:
        sol = paso["solicitud"]
        if sol["herramienta"] != "ranking_partidas" or sol["referencia"] not in refs:
            continue
        datos = paso["datos"].get("RANK", {})
        if sol.get("argumentos", {}).get("indicador") != "desvio_clp" or datos.get("unidad") != "CLP":
            continue
        ref = sol["referencia"]
        filas = datos.get("partidas", [])
        if not filas or not all(type(f.get("desvio_clp")) is int for f in filas):
            continue
        return [f"Desvíos proyectados al {datos['corte']} de mayor a menor [{ref}]."] + [
            f"- {f['partida']}, {f['desvio_clp']} CLP [{ref}]." for f in filas
        ]
    return []


def informe(balance, hechos, texto="", *, revalidados=False, incluir_estados=True, metas=(), pasos=()):
    """Conservar las mediciones comprobadas aunque varias metas compartan una cita."""
    por_ref = defaultdict(list)
    for item in balance:
        for ref in item["referencias"]:
            por_ref[ref].append(item)
    # Una frase libre no se puede atribuir por su cita cuando hay varias metas.
    # En ese caso reconstruir únicamente las hojas comprobadas de cada objetivo.
    exclusivas = {ref for ref, items in por_ref.items()
                  if sum(m["estado"] == "confirmada" for m in items) == 1
                  and all(m["estado"] in ("confirmada", "sin_cotizacion") for m in items)}
    lineas, cubiertos = [], set()
    for linea in texto.splitlines():
        for parte in re.split(r"(?<=\]\.)\s+|(?<=\.\])\s+", linea):
            citas = set(re.findall(r"\[(E[0-9]+)\]", parte))
            if citas and citas <= exclusivas and not any(
                h.get("historico") for r in citas for h in hechos.get(r[1:], [])
            ):
                lineas.append(parte)
                cubiertos.update(m["id"] for r in citas for m in por_ref[r] if m["estado"] == "confirmada")
    if any(item["estado"] == "memoria_desactivada" for item in balance):
        lineas.append("Memoria documental desactivada. No se pudo verificar la documentación pendiente.")
    planes = {m["id"]: m for m in metas}
    cierres = {p["solicitud"]["referencia"]: p["datos"]["C01"] for p in pasos
               if p["solicitud"]["herramienta"] in ("cierre", "evaluar_promesa") and "C01" in p["datos"]}
    for item in balance:
        refs = item["referencias"]
        if item["estado"] != "confirmada":
            if item["estado"] in ("recuperada", "sin_hecho", "sin_cita", "sin_desglose"):
                clasificacion = _clasificacion(pasos, refs)
                if clasificacion:
                    lineas.extend(t for t in clasificacion if t not in lineas)
                    cubiertos.add(item["id"])
                    continue
            if incluir_estados:
                lineas.append(item["id"] + " · " + item["detalle"] + " " + " ".join("[" + r + "]" for r in refs))
            continue
        meta = planes.get(item["id"])
        for ref in refs:
            if ref in exclusivas and item["id"] in cubiertos:
                continue
            pendientes = cierres.get(ref, {}).get("condiciones_pendientes", [])
            if pendientes and re.search(r"restriccion|condicion|respaldo", normalizar(item.get("objetivo", ""))):
                responsables = cierres[ref].get("responsables_pendientes", {})
                temas = [f"{tema} ({responsables[tema]})" if tema in responsables else tema for tema in pendientes]
                linea = "Falta confirmar " + ", ".join(temas) + f" [{ref}]."
                if linea not in lineas:
                    lineas.append(linea)
                cubiertos.add(item["id"])
            for h in hechos.get(ref[1:], []):
                if h.get("historico") and not (meta and meta.get("historica")):
                    continue
                if meta and meta.get("indicador"):
                    if not indicador(meta, h["indicador"]) or revisar(
                        meta, pasos, [ref[1:]], {ref[1:]: [h]}
                    )["estado"] != "confirmada":
                        continue
                elif not revalidados and any(m["estado"] != "confirmada" for m in por_ref[ref]):
                    continue
                linea = _medida(h) + f" [{ref}]."
                if linea not in lineas:
                    lineas.append(linea)
                cubiertos.add(item["id"])
        if item["id"] not in cubiertos:
            tema = item.get("objetivo", "este objetivo").strip().rstrip(".")
            lineas.append(f"Hay respaldo para «{tema}». Revisa el detalle para ver la fuente.")
    if incluir_estados and not cubiertos:
        lineas.insert(0, "Investigación parcial. Revisa los resultados por objetivo.")
    return "\n".join(lineas)
