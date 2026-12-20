"""Ensayos sintéticos por semana, separados de las obras del usuario."""
import csv
from datetime import date, timedelta
import io
import json

import agentes_obra
import evolucion
import seguimiento
from obras import exigir, numero, validar

ESCENARIOS = {"recuperacion":"Recuperación de plazo", "ruta":"Cambio de ruta crítica",
              "margen":"Pérdida de margen"}
INICIO = date(2030,1,7)
FRENTES = {"EST":("Estructuras metálicas",200000,28,8),
           "ELE":("Instalación eléctrica",120000,25,4),
           "SAN":("Red sanitaria",80000,21,3)}
CAMPOS = ("escenario;fecha;partida;avance_acumulado;costo_real_clp;costo_pendiente_clp;"
          "dias_restantes;personas;suministro").split(";")


def preparar(con):
    con.execute("""CREATE TABLE IF NOT EXISTS ensayos_semana(
        obra INTEGER PRIMARY KEY, escenario TEXT, revision INTEGER, historial TEXT)""")


def inicial(caso):
    filas = [dict(codigo=k,actividad=t,unidad="un",precio=p,cantidad=100,real=0,
                  pendiente=p*100,dias=d,avance=0) for k,(t,p,d,_) in FRENTES.items()]
    filas.append(dict(codigo="REC",actividad="Pruebas y recepción",unidad="gl",cantidad=1,
                      precio=2000000,real=0,pendiente=2000000,dias=4,avance=0,pre=list(FRENTES)))
    return validar(dict(nombre="Ensayo · "+ESCENARIOS[caso],ubicacion="Centro comunitario · Rancagua",
                        inicio=str(INICIO),termino="2030-02-07",contrato=53000000,
                        generales=4000000,partidas=filas))


def leer(texto,caso,fecha,obra,n):
    exigir(isinstance(texto,str) and len(texto)<=16000,"El CSV debe tener hasta 16.000 caracteres.")
    try:
        filas = list(csv.reader(io.StringIO(texto.lstrip("\ufeff")),delimiter=";",strict=True))
    except csv.Error:
        raise ValueError("CSV mal formado.") from None
    exigir(len(filas)==4 and filas[0]==CAMPOS,"Usa la plantilla con los tres frentes y separador ;")
    partidas = {p["codigo"]:p for p in obra["partidas"]}
    datos = {}
    for i,f in enumerate(filas[1:],2):
        exigir(len(f)==9 and f[:2]==[caso,fecha],"Revisa escenario y fecha. Se espera "+caso+" del "+fecha)
        k = f[2]
        exigir(k in FRENTES and k not in datos,"Partida desconocida o repetida.")
        exigir(all(x.isascii() and x.isdigit() and len(x)<=12 for x in f[3:8]),"Usa enteros positivos o cero en "+k)
        avance,real,etc,dias,personas = map(int,f[3:8])
        p = partidas[k]
        exigir(p["avance"]<=avance<=100 and p["real"]<=real,"Acumulado inválido en "+k)
        exigir((avance==100 and dias==etc==0) or (avance<100 and 0<dias<=365),"Revisa saldo y días en "+k)
        exigir(f[8] in ("pendiente","confirmado") and personas<=500,"Revisa suministro y personal en "+k)
        if p["avance"]<100:
            p["dias"] = n*7+dias
        p.update(avance=avance,real=real,pendiente=etc)
        datos[k] = dict(fila=i,personas=personas,suministro=f[8],dias=dias)
    return validar(obra),datos


def acta(con,oid,rev,u,p,fecha,x):
    k = p["codigo"]
    lineas = [f"Avance validado {p['avance']} un",f"Costo real {p['real']} CLP",
              f"Costo pendiente {p['pendiente']} CLP",f"Días restantes {x['dias']}",
              f"Terreno confirma {x['personas']} personas","Despacho "+x["suministro"]]
    fragmentos = {f"F{i}":dict(origen=f"Fila {x['fila']}",texto=k+". "+t+".") for i,t in enumerate(lineas,1)}
    hechos = agentes_obra.hechos(fragmentos,p,fecha)
    exigir(len(hechos)==6,"No se pudo interpretar el corte de "+k)
    anteriores = [dict(id=r[0],tipo=r[2],datos=json.loads(r[1])) for r in con.execute(
        "SELECT id,resumen,tipo FROM memoria_obra WHERE obra=? AND partida=? AND tipo IN ('acta','anulacion')",(oid,k))]
    diferencias = agentes_obra.contrastar(hechos,anteriores,fecha)
    agentes_obra.registrar(con,oid,rev,k,u["usuario"],"acta",
        dict(corte=fecha,hechos=hechos,diferencias=diferencias,dotacion_plan=FRENTES[k][3]),
        dict(nombre="Corte semanal "+fecha+".csv",fragmentos=fragmentos))


def operar(con,b,u):
    import gestion
    gestion.permitir(gestion.admin(u))
    if b.get("accion")=="crear":
        caso = b.get("escenario")
        exigir(isinstance(caso,str) and caso in ESCENARIOS,"Escenario desconocido.")
        oid = gestion.guardar(con,dict(accion="guardar",obra=inicial(caso)),u,semanal=True)
        con.execute("INSERT INTO ensayos_semana VALUES(?,?,1,'[]')",(oid,caso))
        return dict(id=oid, sintetico=True)
    oid = numero(b.get("id"),1)
    r = con.execute("""SELECT e.*,p.contenido,p.revision AS actual FROM ensayos_semana e
        JOIN proyectos p ON p.id=e.obra WHERE e.obra=? AND p.archivada=0""",(oid,)).fetchone()
    gestion.permitir(r,"Selecciona un ensayo semanal activo.",409)
    caso,rev = r["escenario"],r["revision"]
    historial = json.loads(r["historial"])
    n = len(historial)+1
    if b.get("accion")=="ver":
        return dict(escenario=caso,sintetico=True,historial=historial,base=inicial(caso),cortes=evolucion.serie(con,oid),
                    vigente=rev==r["actual"],siguiente=str(INICIO+timedelta(days=n*7-1)) if n<=4 else None)
    exigir(b.get("accion")=="cargar" and n<=4,"Corte no disponible.")
    gestion.permitir(rev==r["actual"]==numero(b.get("revision"),1) and b.get("semana")==n,
                     "Cambió el ensayo. Actualiza la cartera.",409)
    fecha = str(INICIO+timedelta(days=n*7-1))
    texto = b.get("csv")
    exigir(isinstance(texto,str) and texto.strip(),"Selecciona el CSV del corte semanal.")
    obra,datos = leer(texto,caso,fecha,json.loads(r["contenido"]),n)
    gestion.guardar(con,dict(id=oid,revision=rev,accion="guardar",obra=obra),u)
    for p in obra["partidas"]:
        if p["codigo"] in datos:
            acta(con,oid,rev+1,u,p,fecha,datos[p["codigo"]])
    informes = seguimiento.analizar(con,oid,obra,fecha)
    seguimiento.registrar_informes(con,oid,rev+1,informes,seguimiento.anteriores_obra(con,oid))
    alertas = [dict(partida=k,**a) for k,(_,_,d) in informes.items() for a in d["alertas"]]
    criticas = [p["codigo"] for p in obra["partidas"] if not p["holgura"] and p["codigo"] in datos]
    historial.append(dict(fecha=fecha,revision=rev+1,alertas=alertas,criticas=criticas,csv=texto,
                          **{k:obra[k] for k in ("avance_pct","entrega","atraso","costo","utilidad")}))
    con.execute("UPDATE ensayos_semana SET revision=?,historial=? WHERE obra=?",
                (rev+1,json.dumps(historial),oid))
    evolucion.analizar(con,oid)
    return dict(id=oid, sintetico=True)
