"""API de la demo. Control de versión, vista previa sin escritura y registro de ensayos."""
import frente_demo
from pathlib import Path
import os,sqlite3,json,secrets,time,threading,mimetypes
from contextlib import closing
from urllib.parse import parse_qs,urlsplit
from instalacion import raiz
import sugerencias
import archivo as archivo_doc
import controller
import resguardo
import documentos
import semantica
import gateway
import gemelos
import investigacion
import memoria
import promesas
import motor as m
import ingesta as g

ROOT=Path(__file__).resolve().parent
DB=os.environ.get('OBRA_DB',str(ROOT/'ensayos.sqlite3'))
LOCK=threading.RLock()
PREV={}
MAX=6_000_000
CHECKS={'personal':'Dotación y frentes','material':'Reposición de placa','fabrica':'Fabricación y oferta','facultad':'Presupuesto y atribuciones'}
class Falla(Exception):
    def __init__(self,status,texto):
        self.status=status
        super().__init__(texto)
def requiere(cond,texto,codigo=422):
    if not cond:raise Falla(codigo,texto)

def preparar():
    with closing(sqlite3.connect(DB)) as con,con:
        con.execute('CREATE TABLE IF NOT EXISTS eventos(version INTEGER PRIMARY KEY AUTOINCREMENT, fecha TEXT DEFAULT CURRENT_TIMESTAMP, tipo TEXT, estado TEXT, detalle TEXT)')
        con.execute('BEGIN IMMEDIATE')
        con.execute("""CREATE TABLE IF NOT EXISTS recibos_decision(
            id TEXT PRIMARY KEY, solicitud TEXT NOT NULL, version INTEGER NOT NULL)""")
        archivo_doc.preparar(con)
        memoria.preparar(con)
        promesas.preparar(con)
        if not con.execute('SELECT 1 FROM eventos LIMIT 1').fetchone():
            anotar(con,'Cierre original',m.inicial(),{})
def anotar(con,tipo,state,detalle):
    cursor=con.execute('INSERT INTO eventos(tipo,estado,detalle) VALUES(?,?,?)',(tipo,json.dumps(state),json.dumps(detalle)))
    # La referencia de promesa se inserta justo después de este evento.
    compromisos=promesas.listar(con,state["ronda"])
    if "promesa" in detalle:
        p=detalle["promesa"]
        if "aceptacion" in p:
            compromisos=[x for x in compromisos if x["id"]!=p["id"]]
        else:
            compromisos.insert(0,dict(p,resultado=None,version_emision=cursor.lastrowid))
    caso=investigacion.evaluar(state,m.calcular(state),compromisos,cursor.lastrowid)
    detalle=dict(detalle,investigacion=caso)
    con.execute("UPDATE eventos SET detalle=? WHERE version=?",(json.dumps(detalle),cursor.lastrowid))
    memoria.encolar(con,cursor.lastrowid,state,detalle)
    return cursor.lastrowid
def ultimo(con):
    v,s=con.execute('SELECT version,estado FROM eventos ORDER BY version DESC LIMIT 1').fetchone()
    return v,json.loads(s)
def panel(con):
    v,s=ultimo(con)
    hist=[dict(version=a,fecha=b,tipo=c,detalle=json.loads(d)) for a,b,c,d in con.execute('SELECT version,fecha,tipo,detalle FROM eventos ORDER BY version DESC LIMIT 30')]
    calculo=m.calcular(s)
    compromisos=promesas.listar(con,s["ronda"])
    caso=hist[0]["detalle"].get("investigacion") or investigacion.evaluar(s,calculo,compromisos,v)
    return dict(version=v,propuesta_id=propuesta(s,v,calculo),estado=s,calculo=calculo,historial=hist,condiciones=CHECKS,promesas=compromisos,investigacion=caso,
                sugerencias=sugerencias.cierre(calculo,s,caso,compromisos))

def propuesta(s,v,calculo):
    return f"{s['ronda']}-v{v}-{calculo['id']}"


def recibo(con,b):
    requiere(b.get("rol")=="jefatura","Solo jefatura puede decidir en esta simulación.",403)
    clave = b.get("id_decision")
    requiere(isinstance(clave,str) and 1<=len(clave)<=100 and clave.isprintable() and clave.strip(),
             "Identificador de decisión inválido.")
    solicitud = json.dumps(b,sort_keys=True)
    fila = con.execute("""SELECT r.solicitud,e.estado FROM recibos_decision r
                          JOIN eventos e ON e.version=r.version WHERE r.id=?""",(clave,)).fetchone()
    if fila:
        requiere(fila[0]==solicitud,"El identificador ya se utilizó con otros datos.",409)
        return json.loads(fila[1])["decision"]


def modificar(s,b, *, usuario=None):
    accion=b.get('accion')
    if accion=='reiniciar':
        requiere(b.get('confirmar')=='NUEVO_ENSAYO','Confirma el nuevo ensayo.')
        return 'Nuevo ensayo',dict(m.inicial(),ronda=s['ronda']+1),{}
    if accion=='sin_acta':
        requiere(not s.get('control') and s['decision'] and s['decision']['resultado']=='aprobar' and s['reloj']=='inicio','Se necesita una tarea aprobada y pendiente.',409)
        s['reloj']='sin_acta'
        return 'Alerta · falta acta del 18 abr',s,s['decision']
    requiere(s['decision'] is None,'Decisión cerrada. Inicia otro ensayo.',409)
    if accion=='dotacion':
        personas=b.get('personas')
        requiere(personas in frente_demo.DOTACIONES,'Selecciona una dotación con oferta: '+', '.join(map(str,frente_demo.DOTACIONES))+'.')
        requiere(personas!=s['personas'],'La propuesta ya está activa.')
        antes=m.calcular(s)
        s.update(personas=int(personas),checks={},reportes={},capacidad=None,restriccion=None)
        return f'Dotación de {personas} personas',s,dict(impacto=m.delta(antes,m.calcular(s)))
    if accion=='vencer':
        requiere(s['reloj']=='inicio','La oferta ya venció.',409)
        s.update(reloj='vencida',checks={},reportes={},capacidad=None,restriccion=None)
        return 'Oferta vencida',s,{}
    if accion=='responder_gemelo':
        codigo, respuesta = b.get("gemelo"), b.get("respuesta")
        requiere(isinstance(codigo,str) and codigo in gemelos.ROLES, "Gemelo desconocido.")
        nombre, clave, _ = gemelos.ROLES[codigo]
        requiere(b.get("clave")==clave and b.get("partida")==frente_demo.PARTIDA, "Condición fuera del rol.",403)
        requiere(s["reloj"]=="inicio" and m.calcular(s)["dias"]>0, "Refuerzo inactivo.",409)
        requiere(isinstance(respuesta,str) and respuesta in gemelos.ESTADOS,"Respuesta desconocida.")
        referencia=promesas.texto(b,"referencia")
        if respuesta=="si":
            s["checks"][clave]="Confirmación simulada"
        else:
            s["checks"].pop(clave,None)
        reporte=dict(rol=codigo,clave=clave,respuesta=respuesta,partida=frente_demo.PARTIDA,version=b["version"]+1)
        if codigo=="terreno":
            reporte["declaracion"]=investigacion.declaracion_terreno(referencia,usuario)
        s.setdefault("reportes",{})[codigo]=reporte
        return nombre+" · "+gemelos.ESTADOS[respuesta],s,dict(gemelo=reporte,referencia=referencia)
    if accion=='validar':
        k=b.get('clave')
        requiere(k in list(CHECKS),'Condición desconocida.')
        requiere(s['reloj']=='inicio','Oferta vencida.',409)
        requiere(type(b.get('valor'))==bool,'Indica el estado de la condición.')
        requiere(not any(r["clave"]==k for r in s.get("reportes",{}).values()),
                 "Actualiza esta respuesta en Gemelos.",409)
        si=b['valor']
        if si:s['checks'][k]='Confirmación simulada'
        else:s['checks'].pop(k,None)
        return ('Confirma · ' if si else 'Retira · ')+CHECKS[k],s,{}
    if accion in ['aprobar','rechazar']:
        requiere(b.get('rol')=='jefatura','Solo jefatura puede decidir en esta simulación.',403)
        motivo=b.get('motivo')
        requiere(isinstance(motivo,str) and 5<=len(motivo.strip())<=300,'Escribe un motivo de 5 a 300 caracteres.')
        c=m.calcular(s)
        decision=dict(resultado=accion,motivo=motivo.strip(),escenario=c['id'],rol='Jefatura')
        if "id_decision" in b or "propuesta_id" in b:
            requiere(b.get("propuesta_id")==propuesta(s,b["version"],c),"La propuesta cambió.",409)
            decision["propuesta_id"] = b["propuesta_id"]
        if "id_decision" in b:
            decision["id_decision"] = b["id_decision"]
            if accion=="aprobar":
                decision["tarea_id"] = "ADM-01-"+decision["propuesta_id"]
        if accion=='aprobar':
            requiere(s['reloj']=='inicio' and len(s['checks'])==4,'Comprueba los cuatro respaldos y la vigencia.',409)
            requiere(c['optima']==c['id'] and c['dias']>0,f'Selecciona la alternativa de menor costo disponible con {frente_demo.PARTIDA} abierta.',409)
            decision.update(responsable='ADM-01',meta=c['meta'],revision=f'{frente_demo.CONTROL}T15:00')
        s['decision']=decision
        return ('Aprobación' if accion=='aprobar' else 'Rechazo')+' · '+c['id'],s,decision
    raise Falla(422,'Acción desconocida.')

def reservar(v, candidata, detalle, *, usuario=None):
    with LOCK:
        ahora = time.monotonic()
        for clave in list(PREV):
            if ahora - PREV[clave][0] >= 900:
                del PREV[clave]
        if len(PREV) >= 12:
            PREV.pop(next(iter(PREV)))
        token = secrets.token_urlsafe(20)
        PREV[token] = (ahora, v, candidata, detalle, (DB, usuario))
        return token


def _previa(token, usuario):
    """El token localiza la vista. La cuenta autenticada y la base fijan su alcance."""
    x = PREV.get(token)
    return x[:4] if x and x[4] == (DB, usuario) else None


def extraer_hechos(b, usuario, autorizar):
    version, token = b.get("version"), b.get("token")
    requiere(b.get("compartir_texto") is True, "Confirma el envío del texto al servicio externo.")
    requiere(type(version) is int and isinstance(token,str), "Se requieren versión y token.")

    def comprobar(con):
        x = _previa(token, usuario)
        requiere(x and x[2] is None and x[1]==version and time.monotonic()-x[0]<900
                 and ultimo(con)[0]==version, "La vista previa cambió o venció. Vuelve a adjuntar.",409)
        return x[3]

    with LOCK, closing(sqlite3.connect(DB)) as con:
        temporal = comprobar(con)
    autorizar()
    # Las llamadas externas ocurren sin bloqueos ni transacciones de SQLite.
    try:
        candidatos, descartados, registro = semantica.extraer(temporal)
    except gateway.NoDisponible:
        raise Falla(503,"El servicio externo no está disponible. Puedes usar la extracción local.") from None
    autorizar()
    doc = archivo_doc.documento(temporal,temporal["corte"])
    doc["hechos"].extend(candidatos)
    with LOCK, closing(sqlite3.connect(DB)) as con:
        con.execute("BEGIN")
        comprobar(con)
        semantica.completar(con,doc,panel)
    autorizar()
    prioridad = semantica.priorizar(doc,registro)
    autorizar()
    if prioridad:
        for i in doc["investigaciones"]:
            i["prioritario"] = [i["partida"],i["campo"]]==prioridad
        doc["investigaciones"].sort(key=lambda i:not i["prioritario"])
    with LOCK, closing(sqlite3.connect(DB)) as con:
        comprobar(con)
        nuevo = reservar(version,None,dict(temporal,candidatos=candidatos,prioridad=prioridad),usuario=usuario)
    return dict(version=version, token=nuevo, propuesta=doc, descartados=descartados, llamadas=registro)


def adjunto_chat(b, usuario):
    adjunto = None
    if "documento" in b:
        with LOCK:
            x = _previa(str(b["documento"]), usuario)
            if not x or x[1] != b.get("version") or time.monotonic()-x[0] >= 900:
                raise controller.Conflicto
            if x[2] is None and b.get("compartir_texto") is not True:
                raise ValueError("Confirma el envío del texto extraído al servicio externo.")
            adjunto = x[2:]
            if x[2] is None:
                adjunto = (None, {k:x[3][k] for k in ("tipo","fragmentos","corte")})
    return adjunto


def guardar(url,b, *, usuario=None):
    with LOCK,closing(sqlite3.connect(DB)) as con,con:
        con.execute('BEGIN IMMEDIATE')
        v,s=ultimo(con)
        identificada = (url=="/api/accion" and b.get("accion") in ("aprobar","rechazar")
                        and "id_decision" in b)
        if identificada:
            anterior = recibo(con,b)
            if anterior:
                return dict(panel(con),recibo=anterior,repetida=True)
        requiere(type(b.get('version')) is int and b.get('version')==v,'La versión cambió. Recarga y comprueba el cierre.',409)
        if url in ['/api/previsualizar','/api/aplicar']:
            requiere(s['decision'] is None,'Decisión cerrada. Inicia otro ensayo.',409)
        if url=='/api/previsualizar':
            res,candidata=g.previsualizar(s,b.get('archivos'))
            # Las columnas de respaldo y los nombres también pasan al archivo local.
            resguardo.exigir_publico((res["filas"], res["errores"]))
            if candidata:
                res["token"] = reservar(v, candidata, dict(res), usuario=usuario)
            return {**res,'version':v}
        if url=='/api/aplicar':
            x=_previa(str(b.get('token')), usuario)
            requiere(x and time.monotonic()-x[0]<900 and x[1]==v,'Previsualización vencida. Vuelve a validar.',409)
            requiere(x[2] is not None,'Las actas son solo de lectura.')
            _,_,s,det=x
            doc, fragmentos = archivo_doc.planilla(det["filas"])
            semantica.completar(con,doc,panel)
            nueva = anotar(con,'Importación · '+str(len(det['filas']))+' partidas',s,dict(det,documento=doc))
            archivo_doc.guardar(con,nueva,s["ronda"],doc["corte"],fragmentos)
        elif url=='/api/accion' and b.get("accion")=="archivar":
            x=_previa(str(b.get("token")), usuario)
            requiere(x and x[2] is None and time.monotonic()-x[0]<900 and x[1]==v,
                     "Acta vencida o inválida. Vuelve a adjuntar.",409)
            fragmentos = x[3]["fragmentos"]
            resguardo.exigir_publico((fragmentos, x[3]["nombre_local"]))
            requiere(b.get("corte")==x[3]["corte"], "Revisa la vista previa para esta fecha.")
            doc = archivo_doc.documento(x[3], b.get("corte"))
            huella = archivo_doc.huella(doc["corte"],fragmentos)
            requiere(not con.execute("SELECT 1 FROM archivo WHERE ensayo=? AND huella=?",
                                     (s["ronda"],huella)).fetchone(), "El acta ya está archivada.")
            candidatos = x[3].get("candidatos",[])
            indices = b.get("seleccion",[])
            requiere(isinstance(indices,list) and all(type(i) is int and 0<=i<len(candidatos) for i in indices)
                     and len(indices)==len(set(indices)), "Selección semántica inválida.")
            doc["hechos"].extend(candidatos[i] for i in indices)
            semantica.completar(con,doc,panel,x[3].get("prioridad"))
            nueva = anotar(con,"Acta archivada",s,dict(documento=doc))
            archivo_doc.guardar(con,nueva,s["ronda"],doc["corte"],fragmentos,x[3]["nombre_local"])
        elif url=='/api/accion' and b.get('accion')=='investigar':
            nombre,s,det=investigacion.responder(s,b,panel(con)['investigacion'],usuario=usuario)
            anotar(con,nombre,s,det)
        elif url=='/api/accion' and b.get('accion') in ('prometer','verificar_promesa'):
            promesas.guardar(con,s,b,anotar)
        elif url=='/api/accion':
            nombre,s,det=modificar(s,b,usuario=usuario)
            nueva = anotar(con,nombre,s,det)
            if identificada:
                con.execute("INSERT INTO recibos_decision VALUES(?,?,?)",
                            (b["id_decision"],json.dumps(b,sort_keys=True),nueva))
        else:raise Falla(404,'Ruta desconocida.')
        PREV.clear()
        if identificada:
            return dict(panel(con),recibo=s["decision"],repetida=False)
        return panel(con)

def responder(method,target,body=b'', *, usuario=None, autorizar=lambda: None):
    def jsonresp(obj,status=200):
        return status,'application/json; charset=utf-8',json.dumps(obj,ensure_ascii=False).encode(),None
    def archivo(data,name,descarga=True):
        return 200,mimetypes.guess_type(name)[0] or 'application/octet-stream',data,name if descarga else None
    try:
        url=urlsplit(target);path=url.path
        if method=='POST':
            requiere(len(body)<=MAX,'Lote demasiado grande. Usa hasta 4 MB en total.',413)
            b=json.loads(body)
            requiere(isinstance(b,dict),'Se espera un objeto JSON.')
            if path=='/api/chat/extraer':
                return jsonresp(extraer_hechos(b, usuario, autorizar))
            if path=='/api/chat/documentos':
                doc = documentos.extraer(b.get("archivo"))
                autorizar()
                with LOCK, closing(sqlite3.connect(DB)) as con:
                    v, estado = ultimo(con)
                    requiere(type(b.get("version")) is int and b["version"]==v, "El cierre cambió.",409)
                    propuesta = archivo_doc.documento(doc,b.get("corte",str(m.CUT)))
                    semantica.completar(con,propuesta,panel)
                    temporal = dict(doc, nombre_local=b["archivo"]["nombre"][:150], corte=propuesta["corte"])
                    return jsonresp(dict(**doc, version=v, propuesta=propuesta, token=reservar(v,None,temporal, usuario=usuario)))
            if path=='/api/controller':
                try:
                    return jsonresp(controller.investigar(DB, panel, b))
                except controller.Conflicto:
                    raise Falla(409,'El cierre cambió. Repite la consulta con la versión vigente.')
            return jsonresp(guardar(path,b,usuario=usuario))
        if path=='/api/archivo/grail':
            import fuentes_demo
            parametros = parse_qs(url.query, keep_blank_values=True)
            requiere(set(parametros) <= {"version","ensayo","entidad","desde","limite","lectura"} and
                     all(len(valores)==1 for valores in parametros.values()), "Filtro inválido.")
            desde, limite = parametros.get("desde",["0"])[0], parametros.get("limite",["8"])[0]
            requiere(desde.isascii() and desde.isdigit() and len(desde) <= 9 and limite in tuple("12345678"),
                     "Página de GRAIL inválida.")
            anterior = parametros.get("lectura",[None])[0]
            requiere(anterior is None or (len(anterior)==64 and all(c in "0123456789abcdef" for c in anterior)),
                     "Referencia de lectura inválida.")
            entidad = parametros.get("entidad",[None])[0]
            requiere(entidad is None or entidad in m.base, "Partida inválida.")
            with closing(sqlite3.connect(DB)) as con:
                con.execute("BEGIN")
                v,s = ultimo(con)
                requiere(parametros.get("version")==[str(v)] and parametros.get("ensayo")==[str(s["ronda"])],
                         "El cierre cambió. Actualiza el archivo.",409)
                requiere(int(desde)==0 or anterior is not None,
                         "Vuelve a consultar las evidencias desde la primera página.",409)
                lectura = fuentes_demo.lectura(con, s["ronda"], v, entidad)
            reiniciada = anterior is not None and anterior != lectura
            resultado = fuentes_demo.consultar(DB, ensayo=s["ronda"], version=v, entidad=entidad,
                                                limite=int(limite), desde=0 if reiniciada else int(desde), explorar=True)
            with closing(sqlite3.connect(DB)) as con:
                con.execute("BEGIN")
                requiere(ultimo(con)[0]==v, "El cierre cambió. Actualiza el archivo.",409)
                requiere(fuentes_demo.lectura(con, s["ronda"], v, entidad)==lectura,
                         "Las evidencias cambiaron durante la búsqueda. Vuelve a consultar.",409)
            # Un fallo transitorio de lectura puede omitir originales sin alterar el índice.
            if resultado.get("linea_base") == "no_disponible":
                requiere(anterior is None, "No se pudo verificar la línea base. Vuelve a consultar.",409)
                resultado.pop("siguiente", None)
            return jsonresp(dict(version=v, ensayo=s["ronda"], lectura=lectura,
                                 reiniciada=reiniciada, resultado=resultado))
        if path=='/api/archivo':
            import fuentes_demo
            with closing(sqlite3.connect(DB)) as con:
                con.execute("BEGIN")
                v,s=ultimo(con)
                total, verificadas = con.execute("SELECT count(*),count(observacion) FROM memoria WHERE ensayo=?",
                                                (s["ronda"],)).fetchone()
                return jsonresp(dict(version=v,ensayo=s["ronda"],campos=archivo_doc.CAMPOS,
                                     grail=dict(eventos=total, pendientes=total-verificadas,
                                                fuentes=fuentes_demo.listar(con,s["ronda"])),
                                     documentos=archivo_doc.listar(con,s["ronda"],originales=True)))
        if path=='/api/gemelos':
            params=parse_qs(url.query,keep_blank_values=True)
            with closing(sqlite3.connect(DB)) as con:
                con.execute("BEGIN")
                return jsonresp(gemelos.proyectar(panel(con), memoria.consultar(con),
                    params.get("partida",[frente_demo.PARTIDA])[0],params.get("rol",[None])[0]))
        if path=='/api/proveedores':
            return jsonresp(dict(proveedores=gateway.opciones()))
        if path=='/api/promesas/ejemplos':
            with closing(sqlite3.connect(DB)) as con:
                con.execute('BEGIN')
                v,s=ultimo(con)
                return jsonresp(dict(version=v,**promesas.ejemplos(con,s['ronda'])))
        if path=='/api/memoria':
            with closing(sqlite3.connect(DB)) as con:
                con.execute('BEGIN')
                return jsonresp(memoria.consultar(con))
        if path=='/api/estado':
            with closing(sqlite3.connect(DB)) as con:
                con.execute('BEGIN')
                return jsonresp(panel(con))
        if path=='/api/plantilla':
            params=parse_qs(url.query)
            p=params.get('partida',['todas'])[0];ext=params.get('formato',['xlsx'])[0]
            requiere(ext in ['csv','xlsx'] and (p in m.base or p=='todas'),'Partida o formato desconocido.')
            with closing(sqlite3.connect(DB)) as con:v,s=ultimo(con)
            return archivo(g.plantilla(s,p,ext),f'Cierre_{p}_v{v}.{ext}')
        if path=='/api/tension':
            with closing(sqlite3.connect(DB)) as con:v,s=ultimo(con)
            s.update(horas=8.5,checks={})
            return jsonresp(dict(version=v,horas=8.5,escenarios=m.calcular(s)['escenarios']))
        if path=='/':path='/index.html'
        for folder,prefix in [('web','/'),('ejemplos','/ejemplos/')]:
            if path.startswith(prefix):
                name=path[len(prefix):]
                carpeta=(ROOT if folder=="web" else raiz())/folder
                if name and name in os.listdir(carpeta) and (carpeta/name).is_file():
                    return archivo((carpeta/name).read_bytes(),name,folder=='ejemplos')
        raise Falla(404,'No existe esta ruta.')
    except (Falla,ValueError,TypeError) as ex:return jsonresp({'error':str(ex)[:300]},getattr(ex,'status',422))
