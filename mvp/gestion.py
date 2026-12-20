"""Cartera, permisos por obra y sesiones locales de OdinIA."""
from contextlib import closing
from http.cookies import SimpleCookie, CookieError
import hashlib
import json
import logging
import os
import secrets
import sqlite3
import time
import traceback
from urllib.parse import urlsplit

import instalacion
import despliegue
import gateway
import perfil_ia
import procedencia_obra
import agentes_obra
import correcciones
import evolucion
import causas_corte
import ofertas_obra
from obras import exigir, cadena, numero, validar

ROLES = ("administrador","editor","lector")
COOKIE = "odinia_sid"
VIGENCIA = 8*3600


class Acceso(Exception):
    def __init__(self,mensaje,codigo=403):
        super().__init__(mensaje)
        self.codigo = codigo


def permitir(valor, mensaje="No tienes permiso para esta operación.",codigo=403):
    if not valor:
        raise Acceso(mensaje,codigo)


def ruta_gestion():
    db = os.environ.get("OBRA_DB",str(instalacion.ROOT/"ensayos.sqlite3"))
    return db+".gestion.sqlite3"


def conectar():
    con = sqlite3.connect(ruta_gestion(),timeout=10)
    con.row_factory = sqlite3.Row
    return con


def preparar(al_abrir=None):
    instalacion.preparar(al_abrir)
    with closing(conectar()) as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS cuentas(
            id INTEGER PRIMARY KEY, usuario TEXT UNIQUE, nombre TEXT, sal BLOB, clave BLOB,
            rol TEXT, activa INTEGER, obras TEXT, revision INTEGER, fallos INTEGER DEFAULT 0,
            bloqueo INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS sesiones(id TEXT PRIMARY KEY, cuenta INTEGER, vence INTEGER);
        CREATE TABLE IF NOT EXISTS proyectos(id INTEGER PRIMARY KEY, revision INTEGER,
            archivada INTEGER, contenido TEXT);
        CREATE TABLE IF NOT EXISTS cambios(id INTEGER PRIMARY KEY, obra INTEGER, revision INTEGER,
            autor TEXT, accion TEXT, fecha TEXT DEFAULT CURRENT_TIMESTAMP, contenido TEXT);
        """)
        agentes_obra.preparar(con)
        import semanal
        semanal.preparar(con)
        procedencia_obra.preparar(con)
        causas_corte.preparar(con)
        evolucion.preparar(con)
        ofertas_obra.preparar(con)
        import memoria_ejecutiva
        memoria_ejecutiva.preparar(con)


def derivar(clave,sal):
    return hashlib.pbkdf2_hmac("sha256",clave.encode(),sal,600000)


def credencial(clave):
    exigir(isinstance(clave,str) and 12<=len(clave)<=128 and clave.strip(),"Usa entre 12 y 128 caracteres de contraseña.")
    sal = secrets.token_bytes(16)
    return sal,derivar(clave,sal)


def sesion(cabecera):
    cookies = SimpleCookie()
    try:
        cookies.load(cabecera or "")
    except CookieError:
        return ""
    if COOKIE not in cookies:
        return ""
    return hashlib.sha256(cookies[COOKIE].value.encode()).hexdigest()


def actual(con,sid):
    return con.execute("""SELECT c.* FROM cuentas c JOIN sesiones s ON c.id=s.cuenta
        WHERE s.id=? AND s.vence>? AND c.activa=1""",(sid,int(time.time()))).fetchone()


def publico(u):
    return dict(id=u["id"],usuario=u["usuario"],nombre=u["nombre"],rol=u["rol"],
                activa=bool(u["activa"]),obras=json.loads(u["obras"]),revision=u["revision"])


def admin(u):
    return u["rol"]=="administrador"


def acceso(u,obra):
    return admin(u) or obra in json.loads(u["obras"])


def cuenta(con,b,yo=None):
    nuevo = b.get("id") is None
    if yo is None:
        permitir(nuevo and not con.execute("SELECT 1 FROM cuentas").fetchone(),"Ya hay un administrador.",409)
        b = dict(b,rol="administrador",activa=True,obras=[])
    else:
        permitir(admin(yo))
    nombre = cadena(b.get("nombre"),2)
    usuario = cadena(b.get("usuario"),3,64).casefold()
    exigir(all(c.isalnum() or c in '._-@' for c in usuario),"Revisa el identificador de usuario.")
    rol = b.get("rol")
    activa = b.get("activa")
    obras = b.get("obras")
    exigir(rol in ROLES and type(activa) is bool and isinstance(obras,list),"Revisa el rol, el estado y las obras.")
    ids = {r[0] for r in con.execute("SELECT id FROM proyectos")}
    exigir(all(type(i) is int and i in ids for i in obras),"Obra desconocida.")
    permisos = json.dumps([] if rol=="administrador" else sorted(set(obras)))
    if nuevo:
        sal,clave = credencial(b.get("clave"))
        con.execute("INSERT INTO cuentas(usuario,nombre,sal,clave,rol,activa,obras,revision) VALUES(?,?,?,?,?,?,?,1)",
                    (usuario,nombre,sal,clave,rol,activa,permisos))
    else:
        uid = numero(b["id"],1)
        permitir(uid!=yo["id"] or (rol=="administrador" and activa),"Conserva tu acceso de administrador.")
        antes = con.execute("SELECT * FROM cuentas WHERE id=?",(uid,)).fetchone()
        permitir(antes and antes["revision"]==b.get("revision"),"La cuenta cambió. Actualiza la vista.",409)
        sal,clave = credencial(b["clave"]) if b.get("clave") else (antes["sal"],antes["clave"])
        con.execute("""UPDATE cuentas SET nombre=?,usuario=?,rol=?,activa=?,obras=?,sal=?,clave=?,
                       revision=revision+1,fallos=0,bloqueo=0 WHERE id=?""",
                    (nombre,usuario,rol,activa,permisos,sal,clave,uid))
        correcciones.retirar_permisos(con,uid,rol,activa,obras)
        if not activa or rol!="administrador":
            con.execute("UPDATE vigilancia SET autoriza=NULL,procesado=NULL WHERE autoriza=?",(uid,))
        con.execute("DELETE FROM sesiones WHERE cuenta=?",(uid,))


def entrar(con,b,sid):
    ahora = int(time.time())
    nombre = cadena(b.get("usuario"),3,64).casefold()
    u = con.execute("SELECT * FROM cuentas WHERE usuario=?",(nombre,)).fetchone()
    clave = b.get("clave")
    permitir(isinstance(clave,str) and len(clave)<=128,"Credenciales inválidas.",401)
    if u and u["bloqueo"]>ahora:
        raise Acceso("Demasiados intentos. Espera un minuto.",429)
    prueba = derivar(clave,u["sal"] if u else bytes(16))
    if not u or not u["activa"] or not secrets.compare_digest(prueba,u["clave"]):
        if u:
            con.execute("""UPDATE cuentas SET fallos=(fallos+1)%5,
                bloqueo=CASE WHEN fallos>=4 THEN ? ELSE 0 END WHERE id=?""",(ahora+60,u["id"]))
            con.commit()
        raise Acceso("Credenciales inválidas.",401)
    con.execute("UPDATE cuentas SET fallos=0,bloqueo=0 WHERE id=?",(u["id"],))
    token = secrets.token_urlsafe(32)
    con.execute("DELETE FROM sesiones WHERE id=? OR vence<=?",(sid,ahora))
    con.execute("INSERT INTO sesiones VALUES(?,?,?)",(sesion(COOKIE+"="+token),u["id"],ahora+VIGENCIA))
    return token


def guardar(con,b,u,origen=None,*,semanal=False):
    oid = b.get("id")
    accion = b.get("accion")
    permitir(u["rol"]!="lector")
    if oid is None:
        permitir(admin(u) and accion=="guardar")
        nueva = validar(b.get("obra"))
        ensayo = procedencia_obra.declaracion(b)
        if origen:
            nueva["cchc"] = origen
        contenido = json.dumps(nueva,ensure_ascii=False)
        oid = con.execute("INSERT INTO proyectos VALUES(NULL,1,0,?)",(contenido,)).lastrowid
        tipo = "cchc" if origen else "semanal" if semanal else "sintetica" if ensayo else "ficha"
        procedencia_obra.registrar(con, oid, tipo)
        rev = 1
    else:
        numero(oid,1)
        permitir(acceso(u,oid))
        antes = con.execute("SELECT * FROM proyectos WHERE id=?",(oid,)).fetchone()
        permitir(antes and antes["revision"]==b.get("revision"),"La obra cambió. Actualiza la vista.",409)
        declarado = procedencia_obra.declaracion(b)
        exigir(declarado is None or declarado is procedencia_obra.sintetico(con, oid),
               "La procedencia de la obra se conserva en todas sus revisiones.")
        rev = antes["revision"]+1
        if accion=="guardar":
            permitir(not antes["archivada"])
            nueva = validar(b.get("obra"))
            base = json.loads(antes["contenido"]).get("cchc")
            if base:
                nueva["cchc"] = base
            agentes_obra.proteger(con,oid,nueva)
            contenido = json.dumps(nueva,ensure_ascii=False)
        else:
            permitir(admin(u) and accion in ("archivar","restaurar"))
            contenido = antes["contenido"]
        con.execute("UPDATE proyectos SET revision=?,archivada=?,contenido=? WHERE id=?",
                    (rev,accion=="archivar",contenido,oid))
    con.execute("INSERT INTO cambios(obra,revision,autor,accion,contenido) VALUES(?,?,?,?,?)",
                (oid,rev,u["usuario"],accion,contenido))
    ficha = json.loads(contenido)
    if accion=="guardar":
        evolucion.marcar(con,oid,rev,b.get("corte"),ficha)
    agentes_obra.revision(con,oid,rev,u["usuario"],ficha,accion)
    if accion=="guardar" and b.get("corte"):
        evolucion.analizar(con,oid)
    return oid


def flash_configurado():
    """Inspecciona la configuración local sin contactar con el proveedor."""
    try:
        perfil = gateway.configuracion().get("deepseek")
    except gateway.NoDisponible:
        return False
    if not perfil or not perfil.get("modelo"):
        return False
    if perfil.get("cifrado"):
        try:
            return bool(perfil_ia.clave(perfil))
        except ValueError:
            return False
    variable = perfil.get("clave_env")
    if variable:
        return bool(os.environ.get(variable, "").strip())
    return gateway.local(urlsplit(perfil["base"]))


def panel(con,u):
    obras = []
    con_ofertas = ofertas_obra.partidas_por_obra(con)
    ensayos = {x[0] for x in con.execute("SELECT obra FROM ensayos_semana")}
    for r in con.execute("SELECT * FROM proyectos WHERE id>0 ORDER BY id DESC"):
        if acceso(u,r["id"]):
            historial = [dict(x) for x in con.execute("""SELECT revision,autor,accion,fecha FROM cambios
                WHERE obra=? ORDER BY id DESC LIMIT 20""",(r["id"],))]
            abiertos = [x[0] for x in con.execute("SELECT partida FROM casos WHERE obra=? AND estado='abierto' ORDER BY id",(r["id"],))]
            promesas, con_promesas = agentes_obra.indice_obra.seguimiento(con,r["id"])
            obras.append(dict(id=r["id"],semanal=r["id"] in ensayos,revision=r["revision"],archivada=bool(r["archivada"]),
                              partidas_con_ofertas=con_ofertas.get(r["id"], []),
                              partidas_con_promesas=con_promesas,
                              sintetico=procedencia_obra.sintetico(con,r["id"]), abiertos=abiertos,cumplidas=sum(x[3] for x in promesas),verificadas=len(promesas),
                              historial=historial,**json.loads(r["contenido"])))
    return dict(yo=publico(u),obras=obras,flash=flash_configurado(),demo=bool(acceso(u,0) and con.execute(
        "SELECT 1 FROM proyectos WHERE id=0").fetchone()),
        usuarios=[publico(a) for a in con.execute("SELECT * FROM cuentas ORDER BY usuario")] if admin(u) else [])


def exigir_admin(sid):
    with closing(conectar()) as con:
        u = actual(con,sid)
        permitir(u, "Inicia sesión.", 401)
        permitir(admin(u))


def operar(metodo,ruta,cuerpo,sid):
    if ruta=="/api/gestion/consistencia" and metodo=="GET":
        exigir_admin(sid)
        import consistencia
        try:
            informes = consistencia.leer()
        except (OSError, sqlite3.Error, ValueError):
            raise Acceso("No se pudieron leer los informes de consistencia.",503) from None
        # El acceso puede haber cambiado mientras se consultaba el archivo privado.
        exigir_admin(sid)
        return informes,None
    if ruta=="/api/gestion/ia" and metodo=="POST":
        exigir_admin(sid)
        permitir(len(cuerpo) <= 16384, "Configuración demasiado grande.", 413)
        return perfil_ia.operar(json.loads(cuerpo)),None
    if ruta=="/api/gestion/investigar" and metodo=="POST":
        return causas_corte.operar(json.loads(cuerpo),sid),None
    if ruta=="/api/gestion/ejecutivo" and metodo=="POST":
        import ejecutivo
        return ejecutivo.operar(json.loads(cuerpo),sid),None
    if ruta=="/api/gestion/agentes" and metodo=="POST":
        solicitud = json.loads(cuerpo)
        try:
            return agentes_obra.operar(solicitud,sid),None
        except PermissionError:
            raise Acceso("La consulta excede el alcance autorizado.") from None
        except ValueError:
            if isinstance(solicitud, dict) and solicitud.get("accion") == "chat":
                raise Acceso("No se completó la consulta. Revisa la pregunta y las fuentes disponibles.", 422) from None
            raise
    cookie = None
    with closing(conectar()) as con, con:
        if metodo=="POST" and ruta not in ("/api/gestion/evolucion","/api/gestion/simular"):
            con.execute("BEGIN IMMEDIATE")
        else:
            con.execute("BEGIN")
        u = actual(con,sid)
        if metodo=="GET" and ruta=="/api/gestion":
            if not u:
                return dict(inicial=not con.execute("SELECT 1 FROM cuentas").fetchone()),None
            return panel(con,u),None
        permitir(metodo=="POST","Ruta desconocida.",404)
        b = json.loads(cuerpo)
        exigir(isinstance(b,dict),"Datos inválidos.")
        if ruta in ("/api/gestion/registro","/api/gestion/entrar"):
            if ruta.endswith("/registro"):
                cuenta(con,b)
            cookie = entrar(con,b,sid)
        elif ruta=="/api/gestion/salir":
            con.execute("DELETE FROM sesiones WHERE id=?",(sid,))
            cookie = ""
        else:
            permitir(u,"Inicia sesión.",401)
            if ruta=="/api/gestion/usuario":
                cuenta(con,b,u)
            elif ruta=="/api/gestion/clave":
                exigir(isinstance(b.get("actual"),str) and len(b["actual"])<=128 and
                       secrets.compare_digest(derivar(b["actual"],u["sal"]),u["clave"]),"Contraseña actual incorrecta.")
                sal,clave = credencial(b.get("clave"))
                con.execute("UPDATE cuentas SET sal=?,clave=?,revision=revision+1 WHERE id=?",(sal,clave,u["id"]))
                con.execute("DELETE FROM sesiones WHERE cuenta=?",(u["id"],))
                cookie = ""
            elif ruta=="/api/gestion/demo":
                permitir(admin(u))
                instalacion.activar()
                if con.execute("INSERT OR IGNORE INTO proyectos VALUES(0,1,0,'{}')").rowcount:
                    procedencia_obra.registrar(con, 0, "demo")
            elif ruta=="/api/gestion/memoria":
                import memoria_cartera
                return memoria_cartera.operar(con,b,sid),None
            elif ruta=="/api/gestion/decision":
                import decisiones
                return decisiones.aprobar(con,b,u),None
            elif ruta=="/api/gestion/simular":
                import intervencion
                return intervencion.simular(con,b,u),None
            elif ruta=="/api/gestion/ofertas":
                return ofertas_obra.operar(con,b,u),None
            elif ruta=="/api/gestion/evolucion":
                return evolucion.consultar(con,b,u),None
            elif ruta=="/api/gestion/semanal":
                import semanal
                return semanal.operar(con,b,u),None
            elif ruta=="/api/gestion/cchc":
                permitir(admin(u))
                import cchc
                base, ficha = cchc.preparar(b)
                if b.get("accion")=="vista":
                    return base,None
                exigir(b.get("accion")=="confirmar","Acción de importación inválida.")
                oid = guardar(con,dict(accion="guardar",obra=ficha),u,origen=base)
                return dict(id=oid, sintetico=procedencia_obra.sintetico(con, oid)),None
            elif ruta=="/api/gestion/obra":
                oid = guardar(con,b,u)
                return dict(id=oid, sintetico=procedencia_obra.sintetico(con, oid)),None
            elif ruta=="/api/gestion/calcular":
                permitir(u["rol"]!="lector")
                return validar(b.get("obra")),None
            else:
                raise Acceso("Ruta desconocida.",404)
    return dict(ok=True),cookie


def autorizar(sid,metodo):
    with closing(conectar()) as con:
        u = actual(con,sid)
        permitir(u,"Inicia sesión.",401)
        permitir(acceso(u,0) and con.execute("SELECT 1 FROM proyectos WHERE id=0").fetchone(),
                 "La demo está pendiente o no está asignada a tu cuenta.")
        permitir(metodo=="GET" or u["rol"]!="lector","Tu perfil solo permite consultar.")
    instalacion.activar()
    return u


def atender(metodo,target,cuerpo=b"",cabecera=""):
    import mimetypes
    ruta = urlsplit(target).path
    sid = sesion(cabecera)
    try:
        permitir(len(cuerpo)<=instalacion.MAX,"Solicitud demasiado grande.",413)
        if metodo=="POST" and ruta=="/api/gestion/chat/eventos":
            import agente_obra_nativo
            flujo = agente_obra_nativo.transmitir(json.loads(cuerpo),sid)
            return 200,"application/x-ndjson; charset=utf-8",flujo,None,None
        if ruta=="/api/gestion" or ruta.startswith("/api/gestion/"):
            datos,token = operar(metodo,ruta,cuerpo,sid)
            cookie = None if token is None else (
                f"{COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={VIGENCIA if token else 0}")
            return (*instalacion.respuesta(datos),cookie)
        if metodo=="GET" and ruta in {"/","/gestion.js","/cchc.js","/semanal.js","/agentes.js","/gestion.css","/style.css","/marca.svg",
                                     "/DMSans.woff","/DMSans-Bold.woff","/DMMono.woff"}:
            p = instalacion.ROOT/"web"/("gestion.html" if ruta=="/" else ruta[1:])
            return 200,mimetypes.guess_type(p.name)[0],p.read_bytes(),None,None
        if metodo=="GET" and ruta in {"/ejecutivo.js", "/tema.js"}:
            return 200,"text/javascript",(instalacion.ROOT/"web"/ruta[1:]).read_bytes(),None,None
        if metodo=="GET" and ruta=="/api/version":
            # La versión es común a la cartera y la demo. Consultarla no activa DEMO-01.
            with closing(conectar()) as con:
                permitir(actual(con,sid), "Inicia sesión.", 401)
            return (*instalacion.respuesta(dict(commit=despliegue.COMMIT)),None)
        u = autorizar(sid,metodo)
        if metodo=="POST" and ruta=="/api/chat/borrar":
            import memoria_chat
            import servicio
            b = json.loads(cuerpo)
            if not isinstance(b,dict):
                raise ValueError("Solicitud inválida.")
            n = memoria_chat.borrar(servicio.DB, usuario=u["id"], obra=0, ensayo=b.get("ensayo"),
                                    version=b.get("version"), hilo=b.get("hilo"))
            return (*instalacion.respuesta(dict(eliminados=n)),None)
        if metodo=="POST" and ruta=="/api/controller":
            solicitud = json.loads(cuerpo)
            if not isinstance(solicitud,dict) or solicitud.get("modo")!="investigar":
                raise ValueError("Usa el chat autenticado con hilo y autorización de envío.")
            import controller
            import servicio
            def comprobar():
                permitir(autorizar(sid,"POST")["id"]==u["id"])
            try:
                informe = controller.investigar(servicio.DB,servicio.panel,solicitud,autorizar=comprobar)
            except controller.Conflicto:
                raise Acceso("El cierre cambió.",409)
            return (*instalacion.respuesta(informe),None)
        if metodo=="POST" and ruta=="/api/chat/eventos":
            b = json.loads(cuerpo)
            if isinstance(b,dict) and b.get("modo") == "chat" and "hilo" in b and b.get("consentimiento") is True:
                import chat_nativo
                import servicio
                def vigente():
                    permitir(autorizar(sid, "POST")["id"] == u["id"])
                eventos = chat_nativo.transmitir(servicio.DB, servicio.panel, b, u["id"], vigente)
                return 200,"application/x-ndjson; charset=utf-8",eventos,None,None
            raise ValueError("Se requiere un hilo y autorización de envío al proveedor.")
        if metodo=="GET" and ruta in ("/demo","/index.html"):
            import gateway
            flash = flash_configurado()
            html = (instalacion.ROOT/"web/index.html").read_text()
            html = html.replace("data-usuario",f'data-flash="{int(flash)}" data-commit="{despliegue.COMMIT}" data-usuario="{u["id"]}" data-rol="{u["rol"]}"')
            return 200,"text/html; charset=utf-8",html.encode(),None,None
        def comprobar_cuenta():
            permitir(autorizar(sid, metodo)["id"] == u["id"])

        return (*instalacion.responder(metodo, target, cuerpo, usuario=u["id"], autorizar=comprobar_cuenta),None)
    except Acceso as e:
        if ruta=="/demo" and metodo=="GET":
            return 200,"text/html",b'<meta http-equiv="refresh" content="0;url=/">',None,None
        return (*instalacion.respuesta(dict(error=str(e)),e.codigo),None)
    except sqlite3.IntegrityError:
        return (*instalacion.respuesta(dict(error="El nombre de usuario ya existe."),409),None)
    except (ValueError,TypeError,RecursionError,OverflowError) as e:
        return (*instalacion.respuesta(dict(error=str(e)[:160]),422),None)
    except Exception as e:
        # La excepción puede incluir texto de actas o del proveedor. Registrar solo
        # las ubicaciones de código, sin la URL, argumentos, líneas fuente ni mensaje.
        traza = " > ".join(
            f"{os.path.basename(marco.f_code.co_filename)}:{linea} {marco.f_code.co_name}"
            for marco, linea in traceback.walk_tb(e.__traceback__)
        )
        logging.getLogger(__name__).error("Error interno de gestión (%s) %s", type(e).__name__, traza)
        aviso = "No se pudo completar la operación. Revisa el resultado antes de volver a intentarlo."
        return (*instalacion.respuesta(dict(error=aviso),500),None)
