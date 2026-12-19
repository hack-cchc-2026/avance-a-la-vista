"""Consulta transversal de solo lectura sobre las obras activas de la sesión."""
from contextlib import closing
from datetime import date
import json
import re

import agentes_obra
import gateway
import indice_obra
import seguimiento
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


def revisar(con,r,hoy,foco):
    oid = r["id"]
    obra = validar(json.loads(r["contenido"]))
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
            if texto.endswith("vencida sin verificación."):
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
    if principal:
        principal["gemelos"] = {agentes_obra.ROLES[k]:v for k,v in principal["gemelos"].items()}
        principal["grail"] = bool(con.execute(
            "SELECT observacion FROM memoria_obra WHERE obra=? AND id=?",(oid,principal["fuente"])).fetchone()[0])
    return dict(id=oid,nombre=obra["nombre"],revision=r["revision"],partidas=len(informes),
                atraso=obra["atraso"],entrega=obra["entrega"],desvio=obra["costo"]-obra["presupuesto"],
                utilidad=obra["utilidad"],cumplidas=sum(x[3] for x in historial),verificadas=len(historial),
                alertas=len(hallazgos),revisadas=revisadas,principal=principal)


def consultar(sid,foco):
    import gestion
    with closing(gestion.conectar()) as con,con:
        con.execute("BEGIN")
        u = gestion.actual(con,sid)
        gestion.permitir(u,"Inicia sesión.",401)
        hoy = date.today().isoformat()
        obras = [revisar(con,r,hoy,foco) for r in con.execute(
            "SELECT * FROM proyectos WHERE id>0 AND archivada=0 ORDER BY id") if gestion.acceso(u,r["id"])]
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
    flash = b.get("flash",False)
    exigir(type(flash) is bool,"Modo inválido.")
    foco = interpretar(pregunta)
    llamadas = []
    modo = "Reglas locales"
    seleccion = None
    datos = consultar(sid,foco)
    if flash:
        gestion.permitir(datos["rol"]!="lector")
        exigir(b.get("consentimiento") is True,"Autoriza la consulta a Flash.")
        try:
            plan = gateway.solicitar("deepseek",
                "Elige un foco para investigar la pregunta. Devuelve solo JSON con la clave foco y un valor de "
                +json.dumps(FOCOS,ensure_ascii=False)+". Usa las claves como valores, general para varias áreas.",
                pregunta,{"type":"object"},registro=llamadas)
            nuevo = plan.get("foco") if isinstance(plan,dict) else None
            if not isinstance(nuevo,str) or nuevo not in FOCOS:
                raise gateway.NoDisponible()
            foco = nuevo
            datos = consultar(sid,foco)
            modo = "DeepSeek Flash · planificación"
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
                modo = "DeepSeek Flash · planificación y prioridad"
        except gateway.NoDisponible:
            modo = "Flash sin respuesta válida · reglas locales"
            foco = interpretar(pregunta)
            datos = consultar(sid,foco)
        # La llamada se hace fuera de la transacción. Descartar recomendaciones obsoletas.
        actual = consultar(sid,foco)
        gestion.permitir(comparable(actual)==comparable(datos),"La cartera cambió. Repite la consulta.",409)
        datos = actual
    pendientes = [o for o in datos["obras"] if o["principal"]]
    primera = next((o for o in pendientes if o["id"]==seleccion),pendientes[0] if pendientes else None)
    return dict(**datos,pregunta=pregunta,foco=FOCOS[foco],modo=modo,llamadas=llamadas,
                prioridad=primera["id"] if primera else None,pendientes=len(pendientes),
                flash=datos["rol"]!="lector" and any(p["id"]=="deepseek" for p in gateway.opciones()))
