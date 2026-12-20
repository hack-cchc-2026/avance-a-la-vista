"""Vigilancia de la cartera sin sesión de navegador. Solo registra hallazgos."""
from contextlib import closing
from datetime import date
import hashlib
import json
import logging
import threading
import time

import gateway
import informe_agente
import herramienta_grail
import procedencia_obra
import memoria_ejecutiva
from obras import cadena, exigir, numero, validar


def preparar(con):
    con.executescript("""
        CREATE TABLE IF NOT EXISTS vigilancia(
          obra INTEGER PRIMARY KEY, autoriza INTEGER, ultima_llamada TEXT,
          procesado INTEGER, dia TEXT, actualizado TEXT, estado TEXT);
        CREATE TABLE IF NOT EXISTS permisos_vigilancia(
          obra INTEGER PRIMARY KEY, cuenta INTEGER, permiso TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS casos(
          id INTEGER PRIMARY KEY, obra INTEGER, partida TEXT, huella TEXT,
          revision INTEGER, fuente INTEGER, estado TEXT, detalle TEXT,
          fecha TEXT DEFAULT CURRENT_TIMESTAMP, cierre TEXT, autor TEXT, evidencia TEXT);
        CREATE INDEX IF NOT EXISTS casos_obra ON casos(obra,partida,id);
    """)


def estado(con,oid,codigo):
    config = con.execute("SELECT * FROM vigilancia WHERE obra=?",(oid,)).fetchone()
    casos = [dict(r) for r in con.execute("""SELECT * FROM casos WHERE obra=? AND partida=?
        ORDER BY id DESC LIMIT 8""",(oid,codigo))]
    for r in casos:
        r["detalle"] = json.loads(r["detalle"])
    return dict(casos=casos,flash=bool(config and permiso(con,oid,config["autoriza"])),
                actualizado=config["actualizado"] if config else None,
                estado=config["estado"] if config else None)


def permiso(con,oid,uid):
    fila = con.execute("""SELECT p.permiso FROM permisos_vigilancia p
        JOIN vigilancia v ON v.obra=p.obra AND v.autoriza=p.cuenta
        JOIN cuentas c ON c.id=p.cuenta JOIN proyectos o ON o.id=p.obra
        WHERE p.obra=? AND p.cuenta=? AND c.activa=1 AND c.rol='administrador'
        AND o.archivada=0""",(oid,uid)).fetchone()
    return fila[0] if fila else None


def configurar(con,b,u):
    import gestion
    gestion.permitir(gestion.admin(u))
    flash = b.get("flash")
    exigir(type(flash) is bool,"Elige el modo de investigación.")
    if flash:
        exigir(b.get("consentimiento") is True and any(p["id"]=="deepseek" for p in gateway.opciones()),
               "Configura el servicio externo y autoriza el envío de indicadores.")
    con.execute("DELETE FROM permisos_vigilancia WHERE obra=?",(b["id"],))
    if flash:
        exigir(b.get("ciclo_agente") is True,"Autoriza hasta cinco llamadas por ciclo diario.")
        # Los permisos antiguos solo cubren las alertas estructuradas.
        alcance = "grail:" if b.get("consultar_grail") is True else ""
        con.execute("INSERT INTO permisos_vigilancia VALUES(?,?,? || hex(randomblob(16)))",
                    (b["id"],u["id"],alcance))
    con.execute("""INSERT INTO vigilancia(obra,autoriza) VALUES(?,?)
        ON CONFLICT(obra) DO UPDATE SET autoriza=excluded.autoriza,procesado=NULL""",
        (b["id"],u["id"] if flash else None))


def anotar(con,oid,rev,codigo,caso,estado,autor,local=None):
    from agentes_obra import registrar
    registrar(con,oid,rev,codigo,autor,"investigacion",dict(caso=caso,estado=estado),local)


def cerrar(con,b,u):
    import gestion
    caso = numero(b.get("caso"),1)
    motivo = cadena(b.get("evidencia"),5,300)
    fila = con.execute("""UPDATE casos SET estado='revisado',autor=?,evidencia=?,cierre=CURRENT_TIMESTAMP
        WHERE id=? AND obra=? AND partida=? AND estado='abierto' AND fuente=?""",
        (u["usuario"],motivo,caso,b["id"],b["partida"],b["cursor"]))
    gestion.permitir(fila.rowcount==1,"Actualiza la investigación antes de cerrarla.",409)
    con.execute("UPDATE vigilancia SET procesado=NULL WHERE obra=?",(b["id"],))
    anotar(con,b["id"],b["revision"],b["partida"],caso,"revisado",u["usuario"],dict(evidencia=motivo))


def fuente(con,oid):
    return con.execute("""SELECT COALESCE(MAX(id),0) FROM memoria_obra
        WHERE obra=? AND tipo!='investigacion'""",(oid,)).fetchone()[0]


def analizar(con,oid,obra,hoy):
    from agentes_obra import investigar, abierta
    filas = con.execute("""SELECT id,partida,revision,tipo,resumen,observacion FROM memoria_obra
         WHERE obra=? AND tipo!='investigacion' ORDER BY id DESC""",(oid,))
    grupos = {}
    for r in filas:
        grupos.setdefault(r["partida"],[]).append(dict(id=r["id"],revision=r["revision"],
            tipo=r["tipo"],datos=json.loads(r["resumen"]),verificada=bool(r["observacion"])))
    programa = grupos[""][0]
    # En una obra sintética la fecha de observación es el corte, aunque el
    # proceso en segundo plano vuelva a revisar la obra con el reloj del PC.
    import muestras_obra
    sintetico = procedencia_obra.sintetico(con,oid)
    if sintetico:
        hoy = muestras_obra.fecha_corte(con,oid,programa["revision"]) or hoy
    informes = {}
    for p in obra["partidas"]:
        k = p["codigo"]
        registros = grupos.get(k,[])
        ultimo = max(registros[0]["id"] if registros else 0,programa["id"])
        fichas,alertas = investigar(obra,p,registros)
        compromiso = abierta(registros)
        if compromiso and compromiso["datos"]["meta"]<hoy:
            alertas.insert(0,dict(rol="direccion",detalle=f"Promesa #{compromiso['id']} vencida sin verificación.",
                                  paso="Solicita el acta de aceptación o registra el incumplimiento con respaldo."))
        roles = list(dict.fromkeys(a["rol"] for a in alertas))
        if roles:
            for rol in ("terreno","direccion"):
                if len(roles)<2 and rol not in roles:
                    roles.append(rol)
        informe = dict(sintetico=sintetico,alertas=alertas,fuentes={x:fichas[x] for x in roles},prioridad=0,
                       planificador="local",llamadas=[])
        huella = hashlib.sha256(json.dumps([alertas,informe["fuentes"]],sort_keys=True).encode()).hexdigest()
        informes[k] = (ultimo,huella,informe)
    return informes


def priorizar(informes,revisar,grail=None):
    alertas = [(k,i,a) for k,(_,_,d) in informes.items() for i,a in enumerate(d["alertas"])][:16]
    opciones = {"alerta_"+str(n):fila for n,fila in enumerate(alertas,1)}
    fuentes = {clave:dict(rol=a["rol"],hallazgo=a["detalle"],sintetico=informes[k][2]["sintetico"])
               for clave,(k,_,a) in opciones.items()}
    try:
        resultado = informe_agente.analizar("Contrasta las alertas de ejecución y prioriza la más urgente.",
                                            fuentes,revisar,grail=grail)
    except ValueError:
        return "No se obtuvo una prioridad verificada del agente."
    k,i,_ = opciones[resultado["orden"][0]]
    llamadas = resultado["llamadas"]
    informes[k][2].update(prioridad=i,planificador=gateway.nombre_modelo(llamadas),
                          llamadas=llamadas,analisis=resultado)
    return "Se priorizó "+k


def anteriores_obra(con,oid):
    return {f["partida"]:f for f in con.execute("""SELECT * FROM casos WHERE id IN
            (SELECT max(id) FROM casos WHERE obra=? GROUP BY partida)""",(oid,))}


def registrar_informes(con,oid,revision,informes,anteriores):
    for k,(entrada,huella,info) in informes.items():
        previo = anteriores.get(k)
        if previo and previo["huella"]==huella and previo["estado"]!="superado":
            if previo["estado"]=="abierto":
                if info["planificador"]=="local":
                    info = json.loads(previo["detalle"])
                con.execute("""UPDATE casos SET fuente=?,revision=?,detalle=?
                    WHERE id=? AND estado='abierto'""",(entrada,revision,json.dumps(info),previo["id"]))
            continue
        if previo and previo["estado"] in ("abierto","revisado"):
            con.execute("""UPDATE casos SET estado='superado',cierre=COALESCE(cierre,CURRENT_TIMESTAMP)
                WHERE id=? AND estado=?""",(previo["id"],previo["estado"]))
            anotar(con,oid,revision,k,previo["id"],"superado","Controller")
        if info["alertas"]:
            caso = con.execute("""INSERT INTO casos(obra,partida,revision,fuente,huella,estado,detalle)
                VALUES(?,?,?,?,?,'abierto',?)""",(oid,k,revision,entrada,huella,json.dumps(info))).lastrowid
            anotar(con,oid,revision,k,caso,"abierto","Controller")


def ciclo(oid,hoy=None):
    import gestion
    hoy = hoy or date.today().isoformat()
    with closing(gestion.conectar()) as con,con:
        con.execute("BEGIN")
        r = con.execute("SELECT * FROM proyectos WHERE id=? AND id>0 AND archivada=0",(oid,)).fetchone()
        if not r:
            return
        base = fuente(con,oid)
        cfg = con.execute("SELECT * FROM vigilancia WHERE obra=?",(oid,)).fetchone()
        if cfg and cfg["procesado"]==base and cfg["dia"]==hoy:
            return
        autorizado = cfg["autoriza"] if cfg else None
        permiso_inicial = permiso(con,oid,autorizado)
        sintetico = procedencia_obra.sintetico(con, oid)
        informes = analizar(con,oid,validar(json.loads(r["contenido"])),hoy)
        anteriores = anteriores_obra(con,oid)
    pendientes = {k:x for k,x in informes.items() if x[2]["alertas"] and
                  (k not in anteriores or anteriores[k]["huella"]!=x[1] or anteriores[k]["estado"]!="revisado")}
    modo = "Comprobación local"
    if permiso_inicial and pendientes:
        def vigente():
            with closing(gestion.conectar()) as lectura:
                lectura.execute("BEGIN")
                exigir(permiso(lectura,oid,autorizado)==permiso_inicial and fuente(lectura,oid)==base,
                       "Cambió la autorización o la obra.")

        with closing(gestion.conectar()) as con,con:
            con.execute("BEGIN IMMEDIATE")
            if fuente(con,oid)!=base:
                return
            reserva = con.execute("""UPDATE vigilancia SET ultima_llamada=? WHERE obra=? AND autoriza=?
                AND (ultima_llamada IS NULL OR ultima_llamada<?)
                AND EXISTS(SELECT 1 FROM cuentas WHERE id=? AND activa=1 AND rol='administrador')""",
                (hoy,oid,autorizado,hoy,autorizado))
        if reserva.rowcount:
            grail = None
            if permiso_inicial.startswith("grail:"):
                grail = herramienta_grail.obra(None, oid, r["revision"], vigente,
                                               vigilancia=(autorizado, permiso_inicial), sintetico=sintetico)
            modo = priorizar(pendientes,vigente,grail)
    with closing(gestion.conectar()) as con,con:
        con.execute("BEGIN IMMEDIATE")
        cfg = con.execute("SELECT * FROM vigilancia WHERE obra=?",(oid,)).fetchone()
        if permiso(con,oid,autorizado)!=permiso_inicial:
            return
        if fuente(con,oid)!=base or (cfg and (cfg["autoriza"]!=autorizado or
                (cfg["procesado"]==base and cfg["dia"]==hoy))):
            return
        registrar_informes(con,oid,r["revision"],informes,anteriores)
        memoria_ejecutiva.registrar_corte(con,r,hoy,informes)
        con.execute("""INSERT INTO vigilancia(obra,procesado,dia,actualizado,estado)
            VALUES(?,?,?,CURRENT_TIMESTAMP,?) ON CONFLICT(obra) DO UPDATE SET procesado=excluded.procesado,
            dia=excluded.dia,actualizado=excluded.actualizado,estado=excluded.estado""",(oid,base,hoy,modo))


def iniciar():
    import gestion
    def trabajar():
        while True:
            try:
                with closing(gestion.conectar()) as con,con:
                    con.execute("DELETE FROM propuestas_acta WHERE vence<=?",(int(time.time()),))
                    obras = con.execute("SELECT id FROM proyectos WHERE id>0 AND archivada=0").fetchall()
                for (oid,) in obras:
                    try:
                        ciclo(oid)
                    except Exception:
                        logging.exception("Investigación pendiente para obra %s",oid)
            except Exception:
                logging.exception("No se pudo revisar la cartera")
            time.sleep(15)
    threading.Thread(target=trabajar,daemon=True,name="controller-cartera").start()
