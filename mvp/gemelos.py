"""Gemelos operativos de DEMO-01. Proyecciones por rol sobre un solo cierre."""
import frente_demo
from decimal import Decimal as D, InvalidOperation

import motor
import verificador

ROLES = {
    "direccion": ("Dirección de obra", "facultad", "¿Hay presupuesto y atribuciones para el refuerzo?"),
    "administracion": ("Administración", "fabrica", "¿Siguen vigentes la fabricación y el precio ofrecido?"),
    "terreno": ("Jefatura de terreno", "personal", "¿Están confirmadas las personas y los frentes paralelos?"),
    "bodega": ("Bodega", "material", "¿Se verificaron la disponibilidad y la reposición de placa?"),
}
ESTADOS = {"si": "Confirmado", "no": "Bloqueado", "desconocido": "Por verificar"}


def clp(n):
    return "$" + f"{n:,}".replace(",", ".")


def saldos_materiales(fila):
    """El disponible ya excluye cuarentena. No compensar el faltante con material retenido."""
    k = fila["id"]
    inventario = {r["recurso_id"]: r for r in motor.db.leer("inventario")
                  if r["partida_id"] == k and r["fecha"] == str(motor.CUT)}
    consumos = {r["recurso_id"]: r for r in motor.db.leer("conciliaciones")
                if r["fecha"] <= str(motor.CUT)}
    salida = []
    for apu in motor.db.leer("apu_detalle"):
        if apu["partida_id"] != k or apu["control_bodega"] != "1":
            continue
        recurso = apu["recurso_id"]
        inv, vale = inventario.get(recurso), consumos.get(recurso)
        registro = dict(recurso=recurso, nombre=apu["nombre"], partida=k, corte=str(motor.CUT),
                        unidad=apu["unidad"], conciliado=False,
                        vigencia="historica" if fila["avance"] != motor.base[k]["avance"] else "original")
        salida.append(registro)
        if not inv or not vale or inv.get("unidad") != apu["unidad"]:
            continue
        try:
            cantidades = [D(apu["cantidad_teorica"]), D(vale["consumo_confirmado"]),
                          D(vale["saldo_terreno"]), D(inv["disponible"]), D(inv["cuarentena"])]
        except (KeyError, InvalidOperation, TypeError):
            continue
        if any(not valor.is_finite() or valor < 0 for valor in cantidades):
            continue
        teorica, consumo, terreno, disponible, cuarentena = cantidades
        requerido = max(D(0), teorica - consumo - terreno)
        falta = max(D(0), requerido - disponible)
        registro.update(conciliado=True, requerido=str(requerido), disponible=str(disponible),
                        cuarentena=str(cuarentena), faltante=str(falta))
    return salida


def materiales(recursos):
    salida = []
    for r in recursos:
        nombre, unidad = r["nombre"], r["unidad"]
        if not r["conciliado"]:
            salida.append((nombre, "Pendiente de conciliación"))
            continue
        salida.extend([(nombre + " · disponible", f"{r['disponible']} {unidad}"),
                       (nombre + " · cuarentena", f"{r['cuarentena']} {unidad}"),
                       (nombre + " · faltante al corte", f"{D(r['faltante']):.3f} {unidad}")])
    return salida


def diagnostico(rol, panel, f, recursos=None):
    c, s = panel["calculo"], panel["estado"]
    k = f["id"]
    saldo = f["total"] - f["avance"]
    if rol == "direccion":
        datos = [("Recepción H05", c["entrega"]), ("Atraso contractual", f"{c['atraso']} días"),
                 ("Utilidad proyectada", clp(c["utilidad"])),
                 ("Sin holgura", ", ".join(c["criticas"]) or "Sin partidas abiertas"),
                 ("Holgura de " + k, f"{f['holgura']} días")]
        tarea = "Revisa la ruta crítica antes de intervenir."
        if k == frente_demo.PARTIDA:
            datos.append(("Menor costo disponible", c["optima"]))
            if len({a["entrega"] for a in c["escenarios"]}) == 1:
                tarea = f"Reforzar {frente_demo.PARTIDA} no adelanta H05. Revisa " + (", ".join(c["criticas"]) or "la recepción") + "."
            elif c["id"] != c["optima"]:
                tarea = f"Compara la selección con {c['optima']} antes de decidir."
            else:
                tarea = ("Los cuatro respaldos están completos. Eleva la decisión a jefatura."
                         if len(s["checks"]) == 4 else
                         "Comprueba los cuatro respaldos antes de elevar la decisión a jefatura.")
        return datos, tarea, "Motor CPM y resultado económico"
    if rol == "administracion":
        ordenes = sorted({r["orden_id"] for r in motor.db.leer("oc_detalle") if r["partida_id"] == k})
        datos = [("Costo incurrido", clp(f["ac"])), ("Costo pendiente", clp(f["etc"])),
                 ("Costo final de la partida", clp(f["eac"])), ("OC", ", ".join(ordenes) or "Sin registro")]
        tarea = "Concilia los costos pendientes con las órdenes y respaldos."
        if k == frente_demo.PARTIDA:
            oferta = next(a for a in motor.db.ofertas if a["accion_id"] == c["id"])
            datos.extend([("Costo del refuerzo", clp(c["refuerzo"])),
                          ("Vencimiento local", oferta["vigencia_hasta_local"].replace("T", " "))])
            tarea = "Verifica vigencia y precio. La reposición ya se incluyó en el costo pendiente inicial."
            if s["decision"] and s["decision"]["resultado"] == "aprobar":
                tarea = ("Falta el acta. " if s["reloj"] == "sin_acta" else "") + (
                    f"ADM-01 debe verificar {s['decision']['meta']} m² el {frente_demo.DIA_CONTROL}.")
            if s.get("control"):
                tarea = f"Acta registrada por {s['control']['avance']} m². Concilia el costo final."
        return datos, tarea, "Cierre de costos, OC y ofertas"
    if rol == "terreno":
        datos = [("Avance aceptado", f"{f['avance']} de {f['total']} {f['unidad']}"),
                 ("Saldo", f"{saldo} {f['unidad']}"), ("Fin previsto", f["proyectado"]),
                 ("Cuadrilla", f["equipo"])]
        tarea = "Confirma capacidad y restricciones del frente."
        if k == frente_demo.PARTIDA:
            datos.extend([("Dotación simulada", str(s["personas"])), ("Meta en tres turnos", f"{c['meta']} m²"),
                          ("Al ritmo observado", f"{c['revision']} m²" if c["revision"] is not None else "Sin medición")])
            if c["revision"] is not None and c["revision"] < c["meta"]:
                tarea = "El ritmo observado no alcanza la meta. Verifica qué frente adicional puede habilitarse."
        return datos, tarea, "Avance aceptado, programa y horas aprobadas"
    datos = materiales(recursos if recursos is not None else saldos_materiales(f))
    tarea = "Contrasta los vales con el saldo físico antes de confirmar disponibilidad."
    if not datos:
        tarea = "Faltan insumos controlados para calcular el saldo. Solicita el inventario."
    if f["avance"] != motor.base[k]["avance"]:
        tarea = "El avance cambió. Concilia consumos y existencias antes de usar el saldo del corte original."
    return datos, tarea, "APU, inventario y conciliaciones del corte original"


def proyectar(panel, memoria, partida=frente_demo.PARTIDA, rol=None):
    if rol is not None and rol not in ROLES:
        raise ValueError("Gemelo desconocido.")
    f = next((r for r in panel["calculo"]["partidas"] if r["id"] == partida), None)
    if not f:
        raise ValueError("Partida desconocida.")
    s = panel["estado"]
    valido = verificador.comprobar_memoria(panel, memoria)
    fichas = []
    for codigo in ([rol] if rol else ROLES):
        nombre, clave, pregunta = ROLES[codigo]
        recursos = saldos_materiales(f) if codigo == "bodega" else None
        datos, tarea, fuente = diagnostico(codigo, panel, f, recursos)
        promesa = next((p for p in panel["promesas"] if p["partida"] == partida), None)
        if promesa:
            if codigo == "bodega":
                datos.append(("Pedido al emitir la promesa", "Confirmado" if promesa["pedido_confirmado"] else "Sin confirmar"))
            else:
                datos.append(("Fecha comprometida", promesa["meta"]))
                if promesa["resultado"]:
                    datos.append(("Aceptación", promesa["resultado"]["aceptacion"]))
                elif codigo == "direccion" and promesa["indice"] is not None:
                    datos.append(("Índice sintético al emitir", f"{promesa['indice']}/100"))
            fuente += " · promesa v" + str(promesa["version_emision"])
        estado, control, historial = "Consulta", None, []
        if valido:
            for evento in memoria["antecedentes"]:
                g = evento.get("gemelo", {})
                if (g.get("rol")==codigo and g.get("partida")==partida and g.get("clave")==clave
                        and g.get("version")==evento["version"] and g.get("respuesta") in ESTADOS):
                    historial.append(dict(version=evento["version"], estado=ESTADOS[g["respuesta"]],
                                           observacion=evento["observacion"]))
                    if len(historial)==3:
                        break
        if partida == frente_demo.PARTIDA:
            reporte = s.get("reportes", {}).get(codigo)
            estado = ESTADOS[reporte["respuesta"]] if reporte else (
                "Confirmado" if clave in s["checks"] else "Pendiente")
            if s["decision"]:
                estado = "Decisión cerrada"
                if codigo == "direccion":
                    tarea = "Decisión registrada por jefatura · " + s["decision"]["resultado"] + "."
            elif s["reloj"] != "inicio":
                estado, tarea = "Oferta vencida", "Solicita una oferta vigente antes de volver a validar."
            elif panel["calculo"]["dias"] <= 0:
                estado, tarea = "Terminada", f"{frente_demo.PARTIDA} ya no necesita refuerzo."
            else:
                control = dict(pregunta=pregunta, clave=clave)
            if reporte:
                datos.append(("Respuesta registrada", ESTADOS[reporte["respuesta"]] + f" · v{reporte['version']}"))
                ref = next((r for r in historial if r["version"] == reporte["version"]), None)
                if ref:
                    fuente += f" · GRAIL {ref['observacion']}"
                if control and reporte["respuesta"] == "no":
                    tarea = "Resuelve el bloqueo informado antes de presentar el refuerzo. " + tarea
                if control and reporte["respuesta"] == "desconocido":
                    tarea = "Solicita evidencia antes de confirmar. " + tarea
        fichas.append(dict(rol=codigo, nombre=nombre, datos=datos, tarea=tarea,
                           fuente=fuente, estado=estado, control=control, historial=historial))
        if recursos is not None:
            fichas[-1]["recursos"] = recursos
    return dict(version=panel["version"], ensayo=s["ronda"], partida=partida, fichas=fichas,
                memoria="Inconsistente" if not valido else "Pendiente" if memoria["pendientes"] else "Verificada")
