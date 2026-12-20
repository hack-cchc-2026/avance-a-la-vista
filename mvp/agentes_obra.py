"""Controller para proyectos de la cartera. No importa el motor de la demo."""
from contextlib import closing
from datetime import date
import json
import re
import uuid

import sugerencias
import archivo
import actas_grail
import resguardo
import evidencia_obra
import documentos
import decisiones
import dialogo_obra
import gateway
import extraccion_obra
import indice_obra
import indice_costo
import productividad
import abastecimiento
import avance_obra
import cambios_contrato
import despachos
import estado_pago
import lectura_acta
import muestras_obra
import memoria_temporal
import memoria_cartera
import correcciones
import validacion_plazo
import efectividad
import seguimiento
from obras import cadena, exigir, numero, validar


def preparar(con):
    con.executescript("""
        CREATE TABLE IF NOT EXISTS memoria_obra(
            id INTEGER PRIMARY KEY, obra INTEGER NOT NULL, revision INTEGER NOT NULL,
            partida TEXT NOT NULL, tipo TEXT NOT NULL, autor TEXT NOT NULL,
            fecha TEXT DEFAULT CURRENT_TIMESTAMP, contenido TEXT NOT NULL, resumen TEXT NOT NULL,
            proyecto TEXT NOT NULL, observacion TEXT);
        CREATE INDEX IF NOT EXISTS por_partida ON memoria_obra(obra,partida,id);
        CREATE TABLE IF NOT EXISTS dialogos(
            id INTEGER PRIMARY KEY, obra INTEGER NOT NULL, cuenta INTEGER NOT NULL,
            partida TEXT NOT NULL, turno TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS por_hilo ON dialogos(obra,cuenta,partida,id);
        CREATE INDEX IF NOT EXISTS por_dialogo ON dialogos(obra,cuenta,partida,json_extract(turno,'$.hilo'),id);
    """)
    memoria_cartera.preparar(con)
    correcciones.preparar(con)
    extraccion_obra.preparar(con)
    seguimiento.preparar(con)
    # Incorporar las obras existentes sin activar DEMO-01.
    with con:
        con.execute("BEGIN IMMEDIATE")
        for oid,rev,contenido in con.execute("""SELECT id,revision,contenido FROM proyectos p
            WHERE id>0 AND NOT EXISTS(SELECT 1 FROM memoria_obra m WHERE m.obra=p.id)""").fetchall():
            revision(con,oid,rev,"sistema",json.loads(contenido),"inicial")


def registrar(con,oid,rev,codigo,autor,tipo,resumen,local=None):
    clave = con.execute("SELECT proyecto FROM memoria_obra WHERE obra=? LIMIT 1",(oid,)).fetchone()
    con.execute("""INSERT INTO memoria_obra(obra,revision,partida,autor,tipo,resumen,contenido,proyecto)
        VALUES(?,?,?,?,?,?,?,?)""",(oid,rev,codigo,autor,tipo,json.dumps(resumen),
        json.dumps(local or {}),clave[0] if clave else uuid.uuid4().hex))


def revision(con,oid,rev,autor,obra,accion):
    datos = {k:obra[k] for k in ("presupuesto","costo","entrega","atraso")}
    registrar(con,oid,rev,"",autor,"programa",dict(datos,accion=accion,partidas=len(obra["partidas"])))


def proteger(con,oid,nueva):
    # Un código con historial conserva su unidad y no puede desaparecer.
    anterior = json.loads(con.execute("SELECT contenido FROM proyectos WHERE id=?",(oid,)).fetchone()[0])
    unidades = {p["codigo"]:p["unidad"] for p in nueva["partidas"]}
    usados = {r[0] for r in con.execute("""SELECT partida FROM memoria_obra WHERE obra=? AND partida!=''
        UNION SELECT partida FROM dialogos WHERE obra=?""",(oid,oid))}
    for p in anterior["partidas"]:
        if p["codigo"] in usados:
            exigir(unidades.get(p["codigo"])==p["unidad"],
                   "Conserva el código y la unidad de "+p["codigo"]+". Tiene antecedentes vinculados.")


def entrada(registros):
    return next(r["id"] for r in registros if r["tipo"]!="investigacion")


def contexto(con,b,sid):
    import gestion
    u = gestion.actual(con,sid)
    gestion.permitir(u,"Inicia sesión.",401)
    if "cuenta_activa" in b:
        # La cookie puede haber cambiado en otra pestaña con acceso a la misma obra.
        gestion.permitir(numero(b["cuenta_activa"],1) == u["id"], "Cambió la cuenta.", 403)
    oid = numero(b.get("id"),1)
    gestion.permitir(gestion.acceso(u,oid))
    fila = con.execute("SELECT * FROM proyectos WHERE id=?",(oid,)).fetchone()
    gestion.permitir(fila and fila["revision"]==numero(b.get("revision"),1),
                     "La obra cambió. Vuelve a abrirla desde la cartera.",409)
    if b.get("accion")!="ver":
        gestion.permitir(u["rol"]!="lector" and not fila["archivada"])
    obra = validar(json.loads(fila["contenido"]))
    codigo = cadena(b.get("partida"),1,20)
    partida = next((p for p in obra["partidas"] if p["codigo"]==codigo),None)
    exigir(partida,"La partida no pertenece a esta obra.")
    registros = [dict(id=r["id"],tipo=r["tipo"],revision=r["revision"],autor=r["autor"],
                      fecha=r["fecha"],verificada=bool(r["observacion"]),datos=json.loads(r["resumen"]),
                      **json.loads(r["contenido"])) for r in con.execute(
        """SELECT * FROM memoria_obra WHERE obra=? AND partida IN ('',?) ORDER BY id DESC""",(oid,codigo))]
    cursor = entrada(registros)
    if b["accion"]!="ver":
        gestion.permitir(type(b.get("cursor")) is int and b.get("cursor")==cursor,"Cambió la memoria. Actualiza el Controller.",409)
    return u,obra,partida,registros


def hechos(fragmentos,p,corte,otras=()):
    resultado = list(lectura_acta.hechos(lectura_acta.leer(fragmentos, p, corte, otras)))
    lineas, _, _, _ = lectura_acta.alcance(fragmentos, p["codigo"], corte, otras)
    for ref,t in lineas.items():
        t = t.rstrip(".")
        if t.startswith(corte):
            t = t[len(corte):].strip()
        prefijo = re.match(re.escape(p["codigo"].lower())+r"(?:[.:·|,]\s*|\s+)",t)
        if not prefijo:
            continue
        frase = t[prefijo.end():].strip()
        if frase.startswith("avance "):
            continue  # El lector compartido separa los seis conceptos y su unidad.
        patrones = dict(archivo.PATRONES,suministro=r"(?:suministro|despacho) (confirmado|pendiente)")
        for campo,patron in patrones.items():
            m = re.fullmatch(patron,frase)
            if not m:
                continue
            if campo=="placa":
                valor = "confirmada" if m[1]=="confirmada" else "sin confirmar"
            elif campo=="suministro":
                valor = m[1]
            elif len(m[1])<=12:
                valor = int(m[1])
            else:
                continue
            resultado.append(dict(ref=ref,campo=campo,valor=valor))
    return resultado


def contrastar(nuevos,registros,corte):
    diferencias = []
    for r in evidencia_obra.vigentes(registros):
        if r["datos"]["corte"]!=corte:
            continue
        for h in nuevos:
            for otro in r["datos"]["hechos"]:
                # Un abono en dinero y una cantidad pagada no son mediciones alternativas.
                if h["campo"] in avance_obra.INDICADORES and h.get("unidad") != otro.get("unidad"):
                    continue
                if h["campo"] not in avance_obra.INDICADORES and h.get("metodo") == "documental":
                    continue  # Un contrato o turno distinto requiere conciliación por entidad.
                if h["campo"]==otro["campo"] and h["valor"]!=otro["valor"]:
                    diferencias.append(dict(anterior=r["id"],ref_anterior=otro["ref"],antes=otro["valor"],**h))
                    exigir(len(diferencias)<=100,"Demasiadas diferencias. Divide el acta por tema.")
    return diferencias


def abierta(registros):
    for r in registros:
        if r["tipo"] in ("promesa","resultado"):
            return r if r["tipo"]=="promesa" else None


def guardar(con,b,u,p,registros,doc=None,otras=()):
    oid,rev,accion = b["id"],b["revision"],b["accion"]
    promesa = abierta(registros)
    local = {}
    if accion in correcciones.ACCIONES:
        return correcciones.operar(con,dict(b,partida=p["codigo"]),u,registros)
    if accion=="preferencia":
        exigir(b.keys()=={"id","revision","partida","cursor","accion","formato"},"Revisa la preferencia.")
        return memoria_cartera.cambiar_preferencia(con,(u["id"],oid,p["codigo"]),b["formato"])
    if accion=="seguimiento":
        return seguimiento.configurar(con,b,u)
    if accion=="cerrar":
        return seguimiento.cerrar(con,b,u)
    if accion=="acta":
        corte = date.fromisoformat(cadena(b.get("corte"),10,10)).isoformat()
        fragmentos = doc["fragmentos"]
        resguardo.exigir_publico((fragmentos,b["archivo"]["nombre"]))
        huella = actas_grail.huella(fragmentos)
        vigentes = evidencia_obra.vigentes(registros)
        sustituye = b.get("sustituye")
        if sustituye is not None:
            numero(sustituye,1)
            exigir(any(r["id"]==sustituye and r["datos"]["corte"]==corte and
                       "dotacion_plan" not in r["datos"] for r in vigentes),
                   "Selecciona un documento vigente de la misma fecha y partida.")
        exigir(not any(r.get("huella")==huella and r["datos"]["corte"]==corte
                       and (sustituye is None or r["id"]==sustituye) for r in vigentes),
               "Este documento ya está registrado en la misma fecha.")
        valores = hechos(fragmentos,p,corte,otras)
        adicionales,llamadas = extraccion_obra.aceptar(con,b,u,fragmentos)
        valores.extend(adicionales)
        anteriores = [r for r in vigentes if r["id"]!=sustituye]
        datos = dict(corte=corte,hechos=valores,diferencias=contrastar(valores,anteriores,corte))
        if sustituye is not None:
            exigir(valores,"La corrección debe aportar datos comparables de la partida.")
            datos["sustituye"] = sustituye
        local = dict(fragmentos=fragmentos,llamadas=llamadas,huella=huella,nombre=cadena(b["archivo"]["nombre"],1,160))
    elif accion=="anulacion":
        import gestion
        gestion.permitir(gestion.admin(u))
        acta = numero(b.get("acta"),1)
        origen = next((r for r in evidencia_obra.vigentes(registros) if r["id"]==acta),None)
        exigir(origen and "dotacion_plan" not in origen["datos"],"Revisa el acta vigente de la partida.")
        datos = dict(corte=origen["datos"]["corte"],sustituye=acta,estado="anulada")
        local = dict(motivo=cadena(b.get("motivo"),5,300))
    elif accion in ("solicitud","resolucion"):
        datos,local = evidencia_obra.movimiento(b,registros)
    elif accion=="control":
        datos = decisiones.cerrar(b,registros)
    elif accion=="promesa":
        exigir(not promesa,"Ya existe una promesa abierta.")
        exigir(p["avance"]<p["cantidad"],"La partida ya está terminada.")
        meta = date.fromisoformat(cadena(b.get("meta"),10,10)).isoformat()
        exigir(meta>=p["inicio"],"La meta es anterior al inicio programado.")
        datos = dict(meta=meta,inicio=p["inicio"],fin=p["fin"],saldo=p["cantidad"]-p["avance"])
        local = dict(responsable=cadena(b.get("responsable"),2),evidencia=cadena(b.get("evidencia"),3,300))
        muestras_obra.emitir(con,b,u,p,datos,local)
        datos["conocimiento"] = memoria_temporal.limite_emision(con,oid)
        hasta = datos["conocimiento"]["hasta_evento"]
        vistos = memoria_temporal.anteriores(registros,datos["corte"],hasta)
        datos["variables"] = indice_obra.variables(p,meta,vistos)
        anteriores = indice_obra.historial(con,oid,hasta_evento=hasta,antes_de=datos["corte"])
        datos["pronostico"] = indice_obra.evaluar(anteriores,datos["variables"])
        indice_costo.emitir(con,oid,p,datos)
        productividad.emitir(con,b,p,datos)
        abastecimiento.emitir(b,datos,local)
    elif accion=="suministro":
        datos,local = abastecimiento.registrar(b,registros,muestras_obra.fecha_corte(con,oid,rev))
    elif accion=="productividad":
        datos,local = productividad.medir(con,b,p,registros)
    elif accion=="costo_final":
        datos,local = indice_costo.verificar(con,b,p,registros)
    elif accion=="resultado":
        exigir(promesa and type(b.get("promesa")) is int and promesa["id"]==b.get("promesa"),"Revisa la promesa abierta.")
        fecha = date.fromisoformat(cadena(b.get("fecha"),10,10)).isoformat()
        exigir(fecha>=promesa["datos"]["inicio"],"La verificación es anterior al inicio de la partida.")
        exigir(b.get("estado") in ("cumplida","incumplida"),"Revisa el resultado.")
        if b["estado"]=="cumplida":
            exigir(fecha<=promesa["datos"]["meta"] and p["avance"]==p["cantidad"],
                   "Para cumplir se requiere avance completo y aceptación dentro del plazo.")
        datos = dict(promesa=promesa["id"],estado=b["estado"],fecha=fecha)
        local = dict(evidencia=cadena(b.get("evidencia"),3,300))
        muestras_obra.verificar(con,b,p,promesa,datos)
    else:
        raise ValueError("Operación no admitida.")
    registrar(con,oid,rev,p["codigo"],u["usuario"],accion,datos,local)


def pesos(v):
    return "$"+f"{v:,}".replace(",",".")


ROLES = {"direccion":"Dirección de obra","terreno":"Terreno","administracion":"Administración",
         "bodega":"Bodega","memoria":"Memoria GRAIL"}
PASOS = {
    "direccion":"Confirma las predecesoras y revisa si el programa permite cumplir la fecha.",
    "terreno":"Comprueba el avance aceptado con la medición firmada y la asistencia del turno.",
    "administracion":"Concilia los costos registrados con los comprobantes y el saldo por contratar.",
    "bodega":"Solicita la orden de compra y el comprobante de recepción antes de liberar el frente.",
    "memoria":"Contrasta las citas originales con jefatura antes de modificar la obra.",
}


def investigar(o,p,registros):
    vigente = abierta(registros)
    presupuesto = p["precio"]*p["cantidad"]
    costo = p["real"]+p["pendiente"]
    saldo = p["cantidad"]-p["avance"]
    actas = evidencia_obra.vigentes(registros)
    suministros = [(r["datos"]["corte"],r["id"],h["ref"],h["valor"]) for r in actas
                   for h in r["datos"]["hechos"] if h["campo"] in ("suministro","placa")]
    ultimo = max(suministros,default=None)
    retiradas = evidencia_obra.reemplazos(registros)
    verificados = [r for r in registros if r["verificada"] and r["id"] not in retiradas
                   and (r["tipo"] != "acta" or r["datos"]["hechos"])]
    alertas = []
    if o["atraso"] and not p["holgura"]:
        alertas.append(("direccion",f"La obra termina {o['atraso']} días después del contrato y esta partida es crítica. Entrega prevista el {o['entrega']}."))
    if vigente and vigente["datos"]["meta"]<p["fin"] and saldo:
        alertas.append(("direccion",f"Promesa #{vigente['id']} para {vigente['datos']['meta']} en riesgo. Fin programado {p['fin']}."))
    if costo>presupuesto:
        alertas.append(("administracion",f"Proyección superior al presupuesto en {pesos(costo-presupuesto)}."))
    if ultimo and ultimo[3] in ("pendiente","sin confirmar"):
        alertas.append(("bodega",f"Documento #{ultimo[1]} {ultimo[2]} con suministro pendiente."))
    semanal = next((a["datos"] for a in actas if "dotacion_plan" in a["datos"]),None)
    personal = ""
    if semanal:
        cantidad = next(h["valor"] for h in semanal["hechos"] if h["campo"]=="personal")
        plan = semanal["dotacion_plan"]
        personal = f" Dotación al {semanal['corte']} · {cantidad} de {plan} personas previstas."
        if saldo and cantidad<plan:
            alertas.append(("terreno",personal.strip()+" Verificar rendimiento y asistencia."))
    controles = []
    for t in decisiones.estado(registros):
        if not t["cierre"]:
            r = t["decision"]
            aviso = "Acta pendiente" if not t["actas"] else "Acta disponible para validar"
            paso = ("Valida el avance, la fecha y el costo real contra la intervención aprobada." if t["actas"]
                    else "Registra el acta de avance y costo real acumulados en esta partida.")
            controles.append(dict(rol="direccion",detalle=f"Tarea #{r['id']} · {aviso} · control {r['datos']['fecha']}.",paso=paso))
    for caso in evidencia_obra.activos(registros):
        x = caso["dato"]
        campo = x["campo"]
        rol = {"placa":"bodega","suministro":"bodega","ac_clp":"administracion",
               "etc_clp":"administracion","dias_restantes":"direccion"}.get(campo,"terreno")
        nombre = avance_obra.ETIQUETAS.get(campo, archivo.CAMPOS.get(campo,"Suministro"))
        alertas.append((rol,f"{nombre} · {caso['corte']} · #{x['anterior']} {x['ref_anterior']} "
                        f"indica {x['antes']} y #{caso['actual']} {x['ref']} indica {x['valor']}."))
    memoria = []
    for r in verificados[:6]:
        d = r["datos"]
        if r["tipo"]=="programa":
            detalle = f"entrega {d['entrega']}, costo {pesos(d['costo'])}"
        elif r["tipo"]=="acta":
            detalle = d["corte"]+" · "+", ".join(
                f"{h['ref']} {h['campo']} {h['valor']}" + (f" {h['unidad']}" if h.get("unidad") else "")
                for h in d["hechos"][:4])
        elif r["tipo"]=="anulacion":
            detalle = f"acta #{d['sustituye']} anulada · {d['corte']}"
        elif r["tipo"] in ("solicitud","resolucion"):
            detalle = f"{d['campo']} · #{d['fuentes'][0]} y #{d['fuentes'][1]} · {d['estado']}"
        elif r["tipo"]=="decision":
            detalle = f"aprobada · meta {d['meta']} al {d['fecha']} · tope {pesos(d['tope'])}"
        elif r["tipo"]=="productividad":
            detalle = f"promesa #{d['promesa']} · {d['real']:.4f} {d['unidad']}/HH · {d['estado']}"
        elif r["tipo"]=="costo_final":
            detalle = f"promesa #{d['promesa']} · {d['estado']} · {pesos(d['real'])}"
        elif r["tipo"]=="control":
            detalle = f"tarea #{d['decision']} {d['estado']} · acta #{d['acta']}"
        elif r["tipo"]=="investigacion":
            detalle = f"caso #{d['caso']} {d['estado']}"
        else:
            detalle = d.get("meta") or d["estado"]
        memoria.append(f"#{r['id']} v{r['revision']} {r['tipo']} · {detalle}")
    fichas = {
        "direccion":f"Fin de partida {p['fin']} · Holgura {p['holgura']} días · Entrega de obra {o['entrega']} · Atraso {o['atraso']} días.",
        "terreno":f"Avance validado del programa {p['avance']} de {p['cantidad']} {p['unidad']} · Saldo por validar {saldo} {p['unidad']} · Predecesoras {', '.join(p['pre']) or 'ninguna'}."+personal,
        "administracion":f"Presupuesto de partida {pesos(presupuesto)} · Real {pesos(p['real'])} · Pendiente {pesos(p['pendiente'])} · Proyectado {pesos(costo)} · Utilidad de obra {pesos(o['utilidad'])}.",
        "bodega":(f"Última declaración de suministro · {ultimo[3]} · {ultimo[0]} · #{ultimo[1]} {ultimo[2]}."
                  if ultimo else "Sin respaldo documental de suministro para esta partida."),
        "memoria":" | ".join(memoria) or "Sin observaciones verificadas en GRAIL.",
    }
    for f in abastecimiento.estado(registros):
        detalle = f"Promesa #{f['promesa']} · necesidad {f['necesidad']} · {f['estado']}."
        if f["cumple"] is None:
            detalle += " Disponibilidad total pendiente de acreditar."
            alertas.append(("bodega",detalle))
        fichas["bodega"] += " "+detalle
    if vigente:
        fichas["direccion"] += f" Promesa vigente para el {vigente['datos']['meta']}."
    medicion = next((r for r in registros if r["tipo"]=="productividad"),None)
    if medicion:
        m = medicion["datos"]
        fichas["terreno"] += (f" Medición #{medicion['id']} al {m['corte']} · {m['real']:.4f} "
                              f"{m['unidad']}/HH frente a meta {m['meta']} · {m['estado']}.")
    pronostico = vigente["datos"].get("pronostico",{}).get("indice") if vigente else None
    if pronostico is not None:
        fichas["direccion"] += f" Índice experimental de plazo al emitir la promesa {pronostico}/100."
    return fichas,controles+[dict(rol=r,detalle=t,paso=PASOS[r]) for r,t in alertas]


def vista(con,b,u,o,p,registros):
    otros = {x["codigo"] for x in o["partidas"]} - {p["codigo"]}
    reemplazos = evidencia_obra.reemplazos(registros)
    tipos = {r["id"]:r["tipo"] for r in registros}
    for r in registros:
        if r["tipo"] == "acta":
            r["lectura"] = lectura_acta.para_vista(
                r, p, otros, tipos.get(reemplazos.get(r["id"])), b["revision"])
            r["consultables"] = 0 if r["id"] in reemplazos else len(
                actas_grail.fragmentos(r, p["codigo"], otros, r["datos"]["corte"]))
    fichas,alertas = investigar(o,p,registros)
    compromiso = abierta(registros)
    tareas = decisiones.estado(registros)
    conflictos = list(evidencia_obra.conflictos(registros))
    indice = indice_obra.estado(con,b["id"],compromiso)
    muestras = muestras_obra.resumen(con,b["id"])
    indice["abastecimiento"] = abastecimiento.estado(
        [r for r in registros if r["tipo"] != "promesa" or r["datos"].get("sintetico") is muestras["sintetico"]])
    indice["productividad"] = productividad.estado(con,b["id"],p,registros)
    indice["costo"] = indice_costo.estado(con,b["id"])
    indice["validacion"] = validacion_plazo.evaluar(muestras)
    chat = dialogo_obra.leer(con,u["id"],b["id"],p["codigo"],dialogo_obra.hilo(b),20)
    return dict(id=b["id"],revision=b["revision"],partida=p["codigo"],cursor=entrada(registros),
                unidad_fisica=p["unidad"], costo_pendiente=indice_costo.pendiente(registros),
                muestras=muestras, intervenciones=efectividad.comparar(muestras,p),
                corte=muestras_obra.fecha_corte(con,b["id"],b["revision"]),
                indice=indice,seguimiento=seguimiento.estado(con,b["id"],p["codigo"]),
                gemelos=fichas,alertas=alertas,registros=registros,abierta=compromiso,
                sugerencias=sugerencias.partida(o,p,alertas,compromiso,tareas,conflictos),
                tareas=tareas,conflictos=conflictos,reemplazos=reemplazos,
                pendientes=sum(not r["verificada"] for r in registros),chat=chat,roles=ROLES,
                preferencia=memoria_cartera.preferencia(con,u["id"],b["id"],p["codigo"]),
                proveedores=gateway.opciones(),
                **correcciones.vista(con,dict(b,partida=p["codigo"]),u,registros))


def _citas_terreno(paso, vista):
    """Abrir solo la medición vinculada por el verificador, en la vista autorizada."""
    datos = paso["datos"]["R04"]
    origen = datos["fuente"]
    if (origen["obra"] != vista["id"] or origen["revision"] != vista["revision"]
            or datos["partida"] != vista["partida"]):
        return
    actas = {r["id"]: r for r in vista["registros"] if r["tipo"] == "acta"
             and r["revision"] == vista["revision"] and r["consultables"]}
    for h in paso.get("hechos", []):
        m = re.fullmatch(r"/mediciones/(\d+)/valor", h["ruta"])
        if not m or int(m[1]) >= len(datos["mediciones"]):
            continue
        medida = datos["mediciones"][int(m[1])]
        fuente = medida["fuente"]
        acta = actas.get(fuente["evento"])
        if (fuente["tipo"] != "acta" or not acta or fuente["revision"] != vista["revision"]
                or medida["partida"] != vista["partida"]):
            continue
        if any(f.get("campo") == medida["indicador"] and f["ref"] == fuente["ref"]
               and f["folio"] == fuente.get("folio") and f["vigencia"] == "vigente"
               and f["valor"] == medida["valor"] and f["unidad"] == medida["unidad"]
               and f["corte"] == medida["corte"] and not f.get("sector") for f in acta["lectura"]):
            yield dict(acta=acta["id"], ref=fuente["ref"], folio=fuente.get("folio"),
                       cita=paso["solicitud"]["referencia"])


def _consulta(b,v,revisar,sid,*,perfil=None):
    import agente_obra_nativo
    import harness
    pregunta = cadena(b.get("pregunta"),2,500)
    exigir(b.get("consentimiento") is True,"Autoriza la consulta al servicio externo.")
    proveedor = cadena(b.get("proveedor"),1,32)
    exigir(proveedor != "reglas" and proveedor in {x["id"] for x in v["proveedores"]},
           "Servicio no disponible.")
    compartir = b.get("compartir_texto") is True
    import clasificacion_partidas
    catalogo, vigente, ausentes = agente_obra_nativo.capacidades(
        sid, v["id"], v["revision"], texto_partida=v["partida"] if compartir else None, pregunta=pregunta)

    def controlar():
        revisar()
        vigente()

    def memoria():
        return dict(partida=v["partida"], sintetico=v["muestras"]["sintetico"], resumen=v["gemelos"]["memoria"],
                    alertas=[a["detalle"] for a in v["alertas"]][:12])

    catalogo["memoria_partida"] = harness.Herramienta(
        "Resumen de actas, discrepancias y alertas de la partida seleccionada.",{},(),memoria,"MEM")
    hilo = dialogo_obra.hilo(b)
    historial = dialogo_obra.historial(v,proveedor,hilo,compartir,catalogo)
    solicitud = f"Partida seleccionada {v['partida']}. {pregunta}"
    if v.get("preferencia"):
        formato = v["preferencia"]["formato"]
        solicitud = f"Formato preferido por el usuario si no indica otro: {formato}. " + solicitud
    # Usar solo la unidad de la ficha autorizada de esta revisión. La pregunta
    # sigue intacta en el historial y el verificador contrasta la unidad con el acta.
    unidad_fisica = v["unidad_fisica"]
    if re.fullmatch(r"[a-zA-Zµ°²³%]+[23]?(?:/[a-zA-Z]+)?", unidad_fisica) and not resguardo.reservado(unidad_fisica):
        solicitud = f"Unidad física de {v['partida']} en la ficha: {unidad_fisica}. " + solicitud

    def eventos():
        for paso in clasificacion_partidas.investigar_con_catalogo(
                harness.investigar, solicitud, historial, catalogo, controlar, ausentes, proveedor=perfil or proveedor):
            if paso["tipo"] == "resultado":
                yield dict(tipo="resultado", turno=_turno(paso, v, pregunta, proveedor, compartir, hilo))
                return
            # No publicar borradores, texto de actas ni datos de herramientas aún sin verificar.
            yield {k:paso[k] for k in ("tipo","ms","codigo") if k in paso}
        raise ValueError("La consulta terminó sin respuesta.")

    return eventos()


def consultar(b,v,revisar,sid):
    """El evaluador de la cartera consume el mismo resultado que el diálogo en vivo."""
    return next(e["turno"] for e in _consulta(b,v,revisar,sid) if e["tipo"] == "resultado")


def _turno(resultado,v,pregunta,proveedor,compartir,hilo):
    pasos, citas = [], []
    for paso in resultado["pasos"]:
        s = paso["solicitud"]
        if s["referencia"] in resultado["referencias"] and "mediciones" in paso["datos"].get("R04", {}):
            for cita in _citas_terreno(paso, v):
                if cita not in citas:
                    citas.append(cita)
        # Una búsqueda puede traer varios folios. Una cifra respaldada abre
        # exclusivamente las filas asociadas por el verificador en ese paso.
        filas_citadas = {int(m[1]) for h in paso.get("hechos", [])
                         if (m := re.match(r"^/evidencias/(\d+)/", h["ruta"]))}
        evidencias = paso["datos"].get("GRAIL", {}).get("evidencias", [])
        conciliacion = next((paso["datos"][k] for k in ("EP", "CC", "INV", "DS", "RT", "AC", "PP") if k in paso["datos"]), {})
        if s["referencia"] in resultado["referencias"] and conciliacion.get("partida") == v["partida"]:
            fuentes = conciliacion.get("fuentes", {}).values()
            if "EP" in paso["datos"]:
                fuentes = estado_pago.fuentes_citadas(conciliacion, paso.get("hechos"))
            elif "CC" in paso["datos"]:
                fuentes = cambios_contrato.fuentes_citadas(conciliacion, paso.get("hechos"))
            elif "DS" in paso["datos"]:
                fuentes = despachos.fuentes_citadas(conciliacion, paso.get("hechos"))
            elif "RT" in paso["datos"] and not any(
                    h["indicador"] == "correccion_declarada" for h in paso.get("hechos", [])):
                fuentes = [f for k, f in conciliacion.get("fuentes", {}).items() if k != "declaracion"]
            for f in fuentes:
                cita = dict(acta=f["evento"], ref=f["ref"], folio=f["folio"], cita=s["referencia"])
                if cita not in citas:
                    citas.append(cita)
        for indice, e in enumerate(evidencias):
            if not e.get("fragmento"):
                continue
            # El diálogo conserva el localizador. La vista abre el original
            # en la partida autorizada sin duplicar el texto de búsqueda.
            e.pop("contenido", None)
            e.pop("vecinos", None)
            e.get("ubicacion", {}).pop("asunto", None)
            if (s["referencia"] in resultado["referencias"] and e["partida"] == v["partida"]
                    and (indice in filas_citadas or (not filas_citadas and len(evidencias) == 1))):
                citas.append(dict(acta=e["evento"], ref=e["fragmento"], folio=e["folio"], cita=s["referencia"]))
        pasos.append(dict(rol=s["herramienta"],referencia=s["referencia"],argumentos=s["argumentos"],
                          ronda=paso["ronda"],dato=json.dumps(paso["datos"],ensure_ascii=False)))
    return dict(pregunta=pregunta,proveedor=proveedor,revision=v["revision"],cursor=v["cursor"],
                suficiencia=resultado.get("suficiencia",[]), parcial=resultado.get("parcial"),
                compartir_texto=compartir,citas_actas=citas,hilo=hilo,
                nativo=True,metas=resultado["metas"],conclusion=resultado["texto"],aclaracion=resultado["aclaracion"],
                llamadas=resultado["llamadas"],pasos=pasos,referencias=resultado["referencias"])


def operar(b,sid,*,en_vivo=False):
    import gestion
    exigir(isinstance(b,dict) and isinstance(b.get("accion"),str),"Solicitud inválida.")
    accion = b["accion"]
    if en_vivo:
        exigir(accion == "chat" and "cuenta_activa" in b, "Revisa la consulta.")

    def revisar():
        with closing(gestion.conectar()) as lectura:
            lectura.execute("BEGIN")
            return contexto(lectura,b,sid)

    doc = None
    if accion in ("acta","extraer"):
        u,o,p,_ = revisar()
        # El lector de PDF puede necesitar varios segundos. No bloquear la cartera.
        doc = documentos.extraer(b.get("archivo"))
        if accion=="extraer":
            exigir(b.get("consentimiento") is True,"Autoriza enviar los fragmentos al servicio externo.")
            corte = date.fromisoformat(cadena(b.get("corte"),10,10)).isoformat()
            locales = hechos(doc["fragmentos"],p,corte,{x["codigo"] for x in o["partidas"]}-{p["codigo"]})
            revisar()
            resultado = extraccion_obra.proponer(doc,o,p,corte,locales)
            with closing(gestion.conectar()) as con,con:
                con.execute("BEGIN IMMEDIATE")
                actual,_,_,_ = contexto(con,b,sid)
                return extraccion_obra.reservar(con,b,actual,doc,resultado)
    with closing(gestion.conectar()) as con,con:
        con.execute("BEGIN" if accion in ("ver","chat") else "BEGIN IMMEDIATE")
        u,o,p,registros = contexto(con,b,sid)
        if accion not in ("ver","chat"):
            datos = {k:valor for k,valor in b.items() if k != "cuenta_activa"}
            guardar(con,datos,u,p,registros,doc,{x["codigo"] for x in o["partidas"]}-{p["codigo"]})
            u,o,p,registros = contexto(con,dict(b,accion="ver"),sid)
        v = vista(con,b,u,o,p,registros)
    if accion!="chat":
        return v
    if en_vivo:
        b = b.copy()
        autorizado = b.pop("perfil", None)
        exigir(isinstance(autorizado, dict) and autorizado.keys() == {"modelo","externo"}
               and isinstance(autorizado["modelo"], str) and type(autorizado["externo"]) is bool,
               "Revisa el proveedor de IA.")
        perfil = gateway.PerfilAutorizado(id=cadena(b.get("proveedor"),1,32), **autorizado)
        gestion.permitir(any(p["id"] == perfil.id and p["modelo"] == perfil.modelo
                             and p["externo"] == perfil.externo for p in v["proveedores"]),
                         "Cambió el proveedor de IA. Actualiza antes de volver a consultar.", 409)
    exigir(b.keys() <= {"id","revision","partida","accion","cursor","pregunta","proveedor","cuenta_activa",
                        "consentimiento","compartir_texto","hilo"}, "Revisa los campos de la consulta.")
    # No retener bloqueos mientras el proveedor planifica y ordena la evidencia.
    if not en_vivo:
        return _guardar_dialogo(b,sid,u["id"],consultar(b,v,revisar,sid))
    eventos = _consulta(b,v,revisar,sid,perfil=perfil)

    def flujo():
        for paso in eventos:
            if paso["tipo"] == "resultado":
                actual = _guardar_dialogo(b,sid,u["id"],paso["turno"])
                paso = dict(tipo="resultado", chat=actual["chat"])
            yield dict(paso, cuenta_activa=u["id"], partida=v["partida"], cursor=v["cursor"],
                       obra=v["id"], revision=v["revision"])

    return flujo()


def _guardar_dialogo(b,sid,cuenta,turno):
    import gestion
    with closing(gestion.conectar()) as con,con:
        con.execute("BEGIN IMMEDIATE")
        actual,o,p,registros = contexto(con,b,sid)
        gestion.permitir(actual["id"]==cuenta)
        con.execute("INSERT INTO dialogos(obra,cuenta,partida,turno) VALUES(?,?,?,?)",
                    (b["id"],cuenta,p["codigo"],json.dumps(turno)))
        return vista(con,b,actual,o,p,registros)
