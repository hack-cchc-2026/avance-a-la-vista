"""Consulta transversal de solo lectura sobre las obras activas de la sesión."""
from contextlib import closing
from datetime import date
import json
import re

import agentes_obra
import decisiones
import gateway
import indice_obra
import intervencion
import seguimiento
import tendencias
import memoria_ejecutiva
from obras import cadena, exigir, validar

FOCOS = {"general":"Intervenciones", "direccion":"Plazos y promesas",
         "administracion":"Costos", "bodega":"Suministros", "terreno":"Terreno"}


def interpretar(texto):
    for rol, patron in (("administracion","costo|gasto|utilidad|margen|presupuesto"),
                        ("bodega","suministro|despacho|bodega|material"),
                        ("terreno","dotación|personal|terreno|operario"),
                        ("direccion","plazo|promesa|vencid|atraso|retraso|fecha")):
        if re.search(patron,texto.lower()):
            return rol
    return "general"


def revisar(con,r,hoy,foco,informes=None):
    oid = r["id"]
    obra = validar(json.loads(r["contenido"]))
    if informes is None:
        informes = seguimiento.analizar(con,oid,obra,hoy)
    anteriores = {c["partida"]:c for c in con.execute("""SELECT id,partida,estado,huella FROM casos
        WHERE id IN (SELECT max(id) FROM casos WHERE obra=? GROUP BY partida)""",(oid,))}
    historial = indice_obra.historial(con,oid)
    hallazgos = []
    revisadas = 0
    for p in obra["partidas"]:
        k = p["codigo"]
        fuente,huella,informe = informes[k]
        caso = anteriores.get(k)
        if caso and (caso["huella"]!=huella or caso["estado"]=="superado"):
            caso = None
        if caso and caso["estado"]=="revisado":
            revisadas += 1
            continue
        for a in informe["alertas"]:
            if foco not in ("general",a["rol"]):
                continue
            texto = a["detalle"]
            exceso = p["real"]+p["pendiente"]-p["precio"]*p["cantidad"]
            if texto.startswith("Tarea #"):
                nivel,motivo = 1,"Control de intervención"
            elif texto.endswith("vencida sin verificación."):
                nivel,motivo = 0,"Promesa vencida"
            elif a["rol"]=="direccion" and not p["holgura"]:
                nivel,motivo = 1,"Plazo crítico"
            elif a["rol"]=="administracion" and exceso>0:
                nivel,motivo = 2,"Sobrecosto"
            else:
                nivel,motivo = 3,agentes_obra.ROLES[a["rol"]]
            hallazgos.append(dict(nivel=nivel,motivo=motivo,partida=k,actividad=p["actividad"],
                caso=caso["id"] if caso else None,fuente=fuente,gemelos=informe["fuentes"],
                exceso=max(0,exceso),**a))
    hallazgos.sort(key=lambda x:(x["nivel"],-x["exceso"],x["partida"]))
    principal = hallazgos[0] if hallazgos else None
    tendencia = tendencias.ultimo(con,oid)
    if principal:
        principal["verificar"] = [a["detalle"] for a in informes[principal["partida"]][2]["alertas"]
                                  if a["detalle"]!=principal["detalle"] and a["rol"] in ("bodega","terreno")][:2]
        principal["alternativa"] = intervencion.parametros(
            obra,principal["partida"],tendencia["fecha"] if tendencia else None)
        principal["gemelos"] = {agentes_obra.ROLES[k]:v for k,v in principal["gemelos"].items()}
        principal["grail"] = bool(con.execute(
            "SELECT observacion FROM memoria_obra WHERE obra=? AND id=?",(oid,principal["fuente"])).fetchone()[0])
    return dict(id=oid,nombre=obra["nombre"],revision=r["revision"],partidas=len(informes),
                tareas=decisiones.cartera(con,oid),tendencia=tendencia,impacto=intervencion.impacto(con,oid,tendencia),
                atraso=obra["atraso"],entrega=obra["entrega"],desvio=obra["costo"]-obra["presupuesto"],
                utilidad=obra["utilidad"],cumplidas=sum(x[3] for x in historial),verificadas=len(historial),
                alertas=len(hallazgos),revisadas=revisadas,principal=principal)


def consultar(sid,foco,continuar=None):
    import gestion
    with closing(gestion.conectar()) as con,con:
        con.execute("BEGIN")
        u = gestion.actual(con,sid)
        gestion.permitir(u,"Inicia sesión.",401)
        hoy = date.today().isoformat()
        filas = [r for r in con.execute("SELECT * FROM proyectos WHERE id>0 AND archivada=0 ORDER BY id")
                 if gestion.acceso(u,r["id"])]
        if continuar is not None:
            previo = memoria_ejecutiva.retomar(con,u,{r["id"] for r in filas},continuar)
            filas = [r for r in filas if r["id"]==previo["obra"]]
        obras = [revisar(con,r,hoy,foco) for r in filas]
        obras.sort(key=lambda o:((o["principal"] or {}).get("nivel",4),-o["atraso"],-o["desvio"],o["id"]))
        return dict(fecha=hoy,obras=obras,rol=u["rol"],cuenta=u["id"])


def comparable(datos):
    # Proyectar la entrada en GRAIL o asignar número de caso no cambia la recomendación.
    def indicadores(o):
        a = {k:v for k,v in (o["principal"] or {}).items() if k not in ("grail","caso")}
        return dict(o,principal=a)
    return dict(datos,obras=[indicadores(o) for o in datos["obras"]])


def operar(b,sid):
    import gestion
    exigir(isinstance(b,dict),"Consulta inválida.")
    pregunta = cadena(b.get("pregunta","¿Qué obras requieren intervención hoy?"),3,400)
    continuar = b.get("continuar")
    exigir(continuar is None or (type(continuar) is int and continuar>0 and "pregunta" in b),
           "Elige una consulta anterior.")
    if "borrar" in b:
        exigir(len(b)==1 and b["borrar"] is True,"Acción inválida.")
    flash = b.get("flash",False)
    exigir(type(flash) is bool,"Modo inválido.")
    foco = interpretar(pregunta)
    llamadas = []
    modo = "Reglas locales"
    seleccion = None
    datos = consultar(sid,foco,continuar)
    if flash:
        gestion.permitir(datos["rol"]!="lector")
        exigir(b.get("consentimiento") is True,"Autoriza la consulta al servicio externo.")
        try:
            plan = gateway.solicitar("deepseek",
                "Elige un foco para investigar la pregunta. Devuelve solo JSON con la clave foco y un valor de "
                +json.dumps(FOCOS,ensure_ascii=False)+". Usa las claves como valores, general para varias áreas.",
                pregunta,{"type":"object"},registro=llamadas)
            nuevo = plan.get("foco") if isinstance(plan,dict) else None
            if not isinstance(nuevo,str) or nuevo not in FOCOS:
                raise gateway.NoDisponible()
            foco = nuevo
            datos = consultar(sid,foco,continuar)
            modo = gateway.nombre_modelo(llamadas) + " · planificación"
            opciones = [o for o in datos["obras"] if o["principal"]][:16]
            if opciones:
                resumen = [dict(indice=i,atraso=o["atraso"],desvio=o["desvio"],
                                hallazgo=o["principal"]["detalle"]) for i,o in enumerate(opciones)]
                resp = gateway.solicitar("deepseek",
                    'Elige la intervención más urgente según la pregunta y las evidencias. Devuelve solo JSON {"indice":0}.',
                    json.dumps(dict(pregunta=pregunta,opciones=resumen),ensure_ascii=False),
                    {"type":"object"},registro=llamadas)
                n = resp.get("indice") if isinstance(resp,dict) else None
                if type(n) is not int or not 0<=n<len(opciones):
                    raise gateway.NoDisponible()
                seleccion = opciones[n]["id"]
                modo = gateway.nombre_modelo(llamadas) + " · planificación y prioridad"
        except gateway.NoDisponible:
            modo = "Servicio sin respuesta válida · reglas locales"
            foco = interpretar(pregunta)
            datos = consultar(sid,foco,continuar)
        # La llamada se hace fuera de la transacción. Descartar recomendaciones obsoletas.
        actual = consultar(sid,foco,continuar)
        gestion.permitir(comparable(actual)==comparable(datos),"La cartera cambió. Repite la consulta.",409)
        datos = actual
    pendientes = [o for o in datos["obras"] if o["principal"]]
    primera = next((o for o in pendientes if o["id"]==seleccion),pendientes[0] if pendientes else None)
    resultado = dict(**datos,continuar=continuar,pregunta=pregunta,foco=FOCOS[foco],modo=modo,llamadas=llamadas,
                prioridad=primera["id"] if primera else None,pendientes=len(pendientes),
                flash=datos["rol"]!="lector" and gestion.flash_configurado())
    return memoria_ejecutiva.completar(sid,b,resultado,primera)
