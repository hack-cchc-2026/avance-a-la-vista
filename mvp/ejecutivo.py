"""Consulta transversal de solo lectura sobre las obras activas de la sesión."""
from contextlib import closing
from datetime import date
import json
import informe_agente
import herramienta_grail

import agentes_obra
import decisiones
import gateway
import indice_obra
import procedencia_obra
import intervencion
import seguimiento
import tendencias
import memoria_ejecutiva
from obras import cadena, exigir, validar

FOCOS = {"general":"Intervenciones", "direccion":"Plazos y promesas",
         "administracion":"Costos", "bodega":"Suministros", "terreno":"Terreno"}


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
                sintetico=procedencia_obra.sintetico(con,oid),
                tareas=decisiones.cartera(con,oid),tendencia=tendencia,impacto=intervencion.impacto(con,oid,tendencia),
                atraso=obra["atraso"],entrega=obra["entrega"],desvio=obra["costo"]-obra["presupuesto"],
                utilidad=obra["utilidad"],cumplidas=sum(x[3] for x in historial),verificadas=len(historial),
                alertas=len(hallazgos),revisadas=revisadas,principal=principal)


def consultar(sid,foco,continuar=None,sintetico=None):
    import gestion
    with closing(gestion.conectar()) as con,con:
        con.execute("BEGIN")
        u = gestion.actual(con,sid)
        gestion.permitir(u,"Inicia sesión.",401)
        hoy = date.today().isoformat()
        filas = [r for r in con.execute("SELECT * FROM proyectos WHERE id>0 AND archivada=0 ORDER BY id")
                 if gestion.acceso(u,r["id"])]
        # El alcance del informe se decide tras aplicar permisos. Nunca mezclar prioridades
        # o enviar indicadores de una simulación en una consulta de cartera operativa.
        origenes = {r["id"]: procedencia_obra.sintetico(con,r["id"]) for r in filas}
        if sintetico is None:
            sintetico = bool(filas) and all(origenes.values())
        filas = [r for r in filas if origenes[r["id"]] is sintetico]
        if continuar is not None:
            previo = memoria_ejecutiva.retomar(con,u,{r["id"] for r in filas},continuar)
            filas = [r for r in filas if r["id"]==previo["obra"]]
        obras = [revisar(con,r,hoy,foco) for r in filas]
        obras.sort(key=lambda o:((o["principal"] or {}).get("nivel",4),-o["atraso"],-o["desvio"],o["id"]))
        return dict(fecha=hoy,obras=obras,rol=u["rol"],cuenta=u["id"],
                    sintetico=sintetico, otro_origen=any(v is not sintetico for v in origenes.values()))


def comparable(datos):
    # Proyectar la entrada en GRAIL o asignar número de caso no cambia la recomendación.
    def indicadores(o):
        a = {k:v for k,v in (o["principal"] or {}).items() if k not in ("grail","caso")}
        return dict(o,principal=a)
    return dict(datos,obras=[indicadores(o) for o in datos["obras"]])


def operar(b,sid):
    import gestion
    exigir(isinstance(b,dict),"Consulta inválida.")
    foco = b.get("foco","general")
    exigir(isinstance(foco,str) and foco in FOCOS,"Filtro inválido.")
    flash = b.get("flash",False)
    exigir(type(flash) is bool and ("pregunta" not in b or flash),
           "Para preguntas libres autoriza al agente. También puedes filtrar la cartera.")
    pregunta = cadena(b.get("pregunta","¿Qué obras requieren intervención hoy?"),3,400) if flash else FOCOS[foco]
    continuar = b.get("continuar")
    exigir(continuar is None or (type(continuar) is int and continuar>0 and ("pregunta" in b or "foco" in b)),
           "Elige una consulta anterior.")
    if "borrar" in b:
        exigir(len(b)==1 and b["borrar"] is True,"Acción inválida.")
    exigir("sintetico" not in b or type(b["sintetico"]) is bool,"Revisa la procedencia solicitada.")
    datos = consultar(sid,foco,continuar,b.get("sintetico"))
    modo = "Indicadores"
    seleccion = None
    analisis = {}
    if flash:
        gestion.permitir(datos["rol"]!="lector")
        exigir(b.get("consentimiento") is True,"Autoriza la consulta al servicio externo.")

        def revisar_cartera():
            actual = consultar(sid,foco,continuar,b.get("sintetico"))
            gestion.permitir(comparable(actual)==comparable(datos),"La cartera cambió. Repite la consulta.",409)

        opciones = {"obra_"+str(i):o for i,o in enumerate(datos["obras"][:16],1)}
        fuentes = {}
        for clave,o in opciones.items():
            a = o["principal"] or {}
            fuentes[clave] = dict(sintetico=o["sintetico"], atraso_dias=o["atraso"],desvio_clp=o["desvio"],entrega=o["entrega"],
                utilidad_clp=o["utilidad"],alertas=o["alertas"],motivo=a.get("motivo"),exceso_clp=a.get("exceso"))
        analisis = informe_agente.analizar("Compara los indicadores del foco "+FOCOS[foco]+". "+pregunta,
                                           fuentes,revisar_cartera,
                                           grail=herramienta_grail.cartera(sid, opciones, revisar_cartera))
        seleccion = opciones[analisis["orden"][0]]["id"]
        for evidencia in analisis["evidencias"].values():
            evidencia["obra"] = opciones[evidencia["clave"]]["id"]
        modo = gateway.nombre_modelo(analisis["llamadas"])
    pendientes = [o for o in datos["obras"] if o["principal"]]
    primera = next((o for o in pendientes if o["id"]==seleccion),pendientes[0] if pendientes and not flash else None)
    resultado = dict(**datos,continuar=continuar,pregunta=pregunta,foco=FOCOS[foco],modo=modo,llamadas=analisis.get("llamadas",[]),
                analisis=analisis,filtros=FOCOS,
                prioridad=primera["id"] if primera else None,pendientes=len(pendientes),
                flash=datos["rol"]!="lector" and gestion.flash_configurado())
    return memoria_ejecutiva.completar(sid,b,resultado,primera)
