"""Lotes completos. La previsualización opera sobre una copia del último cierre."""
import frente_demo
from copy import deepcopy
from base64 import b64decode
import re,unicodedata
import motor as m
from formatos import csv_leer,excel_leer,escribir,exigir

MAP={'avance':'avance','ac_clp':'ac','etc_clp':'etc','dias_restantes':'dias'}
CAB=['partida_id','corte','unidad',*MAP,'respaldo']
def norm(s):
    s=unicodedata.normalize('NFKD',s.strip().lower())
    return re.sub(r'\s+','_', ''.join(c for c in s if not unicodedata.combining(c)))

def plantilla(state,p,ext):
    filas=[CAB]
    for k,r in m.items(state).items():
        if p in (k,'todas'):
            filas.append([k,str(m.CUT),r['unidad'],r['avance'],r['ac'],r['etc'],r['dias'],''])
    exigir(len(filas)>1,'Partida desconocida.')
    return escribir(filas,ext)

def leer(nombre,contenido):
    exigir(len(contenido)<=2_800_000,'Máximo 2 MB por archivo.')
    ext=nombre.rsplit('.',1)[-1].lower()
    exigir(ext in ('csv','xlsx'),'Se admite CSV o XLSX.')
    try:
        b=b64decode(contenido,validate=True)
        exigir(len(b)<=2_000_000,'Máximo 2 MB por archivo.')
        rows=csv_leer(b) if ext=='csv' else excel_leer(b)
    except ValueError as ex:
        raise ValueError('Revisa el archivo. '+str(ex)[:160])
    except Exception:
        raise ValueError('No se pudo leer. Exporta una hoja plana desde la plantilla.')
    rows=[(i,row) for i,row in rows if any(v.strip() for v in row)]
    exigir(2<=len(rows)<=201,'Se requieren encabezados y entre 1 y 200 filas con datos.')
    campos=[norm(v) for v in rows[0][1]]
    exigir(len(set(campos))==len(campos),'Hay columnas repetidas.')
    exigir('partida_id' in campos and set(MAP).intersection(campos),'Incluye partida_id y al menos una medida.')
    exigir(not set(campos)-set(CAB),'Columna sin reconocer. '+', '.join(sorted(set(campos)-set(CAB)))[:120])
    return campos,rows[1:]

def revisar(r,actual):
    p=actual['id']
    if r.get('corte'):exigir(r['corte']==str(m.CUT),'corte debe ser '+str(m.CUT)+'.')
    if r.get('unidad'):exigir(r['unidad'].lower()==actual['unidad'].lower(),'unidad esperada '+actual['unidad']+'.')
    exigir(len(r.get('respaldo',''))<=160,'respaldo admite hasta 160 caracteres.')
    exigir(any(r.get(k) for k in MAP),'Completa al menos una medida.')
    cambios={};desc=[]
    for k,f in MAP.items():
        val=r.get(k)
        if not val:continue
        exigir(re.fullmatch(r'[0-9]{1,12}',val),k+' requiere un entero sin separadores de miles ni símbolos.')
        n=int(val)
        if f=='dias':
            exigir(n<=730,'dias_restantes debe estar entre 0 y 730.')
            if n:exigir(p!=frente_demo.PARTIDA,f'{frente_demo.PARTIDA} se programa por dotación. Deja dias_restantes vacío.')
            n=n or None
        if n!=actual[f]:
            cambios[f]=n
            desc.append({'campo':k,'antes':actual[f],'despues':n})
    nuevo={**actual,**cambios}
    q=nuevo['avance']
    exigir(actual['previo']<=q<=actual['total'],f"avance entre {actual['previo']} y {actual['total']} {actual['unidad']} según cierre anterior y contrato.")
    exigir(not q or actual['inicio']<=str(m.CUT),'avance en una partida futura. Revisa el inicio.')
    exigir(nuevo['ac']>=m.prev_cost[p],f"ac_clp inferior al acumulado anterior de {m.prev_cost[p]}.")
    exigir(actual['avance']!=actual['total'] or q==actual['total'],'Partida terminada. No se permite reabrirla.')
    if q==actual['total']:
        exigir(nuevo['etc']==0,'Para cerrar completa etc_clp con 0.')
        exigir(not nuevo['dias'],'Para cerrar establece dias_restantes en 0.')
    exigir(q==actual['total'] or nuevo['etc']>0,'Falta trabajo por ejecutar. Revisa etc_clp.')
    return cambios,desc

def previsualizar(state,archivos):
    exigir(isinstance(archivos,list) and 1<=len(archivos)<=5,'Selecciona entre 1 y 5 archivos.')
    post=deepcopy(state);actual=m.items(state)
    vistos=set();errores=[];filas=[];avisos=[];peso=0
    res=dict(filas=filas,errores=errores,avisos=avisos,impacto=None,leidas=0)
    for file in archivos:
        exigir(isinstance(file,dict) and isinstance(file.get('base64'),str) and isinstance(file.get('nombre'),str),'Se requiere nombre y base64.')
        contenido=file['base64']
        peso+=len(contenido)*3//4-(len(contenido)-len(contenido.rstrip('=')))
        exigir(peso<=4_000_000,'Máximo 4 MB de archivos por lote.')
        name=file['nombre'][:150]
        try:campos,rows=leer(name,file['base64'])
        except ValueError as ex:
            errores.append(dict(archivo=name,fila=0,detalle=str(ex)));continue
        for num,row in rows:
            res['leidas']+=1
            try:
                exigir(len(row)<=len(campos) or not any(row[len(campos):]),'Celdas fuera del encabezado.')
                r={k:v.strip() for k,v in zip(campos,row)}
                p=r.get('partida_id','').upper()
                exigir(p in actual,'partida_id desconocido. Usa un código del catálogo.')
                exigir(p not in vistos,p+' repetida en el lote. Consolida sus valores en una fila.')
                vistos.add(p)
                cambios,desc=revisar(r,actual[p])
                if not cambios:continue
                fuente=r.get('respaldo','') or 'Pendiente de documentar'
                c=post['cambios'].setdefault(p,{})
                c.update(cambios)
                for k in cambios:
                    c.setdefault('fuentes',{})[k]=dict(archivo=name,fila=num,respaldo=fuente)
                filas.append(dict(archivo=name,fila=num,id=p,cambios=desc,respaldo=fuente))
                if 'avance' in cambios and 'etc' not in cambios:
                    avisos.append(p+' conserva el costo pendiente. Confirma su estimación.')
                if p==frente_demo.PARTIDA and 'avance' in cambios:
                    avisos.append(f'{frente_demo.PARTIDA} requiere conciliar el material y las horas con la nueva medición.')
                if not r.get('respaldo'):avisos.append(p+' sin referencia documental.')
            except ValueError as ex:errores.append(dict(archivo=name,fila=num,detalle=str(ex)))
    if res['leidas']>200:errores.append(dict(archivo='Lote',fila=0,detalle='Máximo 200 filas por lote.'))
    if errores:return res,None
    if not filas:
        avisos.append('Los datos coinciden con el cierre vigente. No hay cambios para aplicar.')
        return res,None
    post.update(checks={},reportes={},capacidad=None,restriccion=None)
    nuevo=m.calcular(post)
    for r in nuevo['partidas']:
        if r['avance'] and any(u['id'] in r['predecesoras'] and u['proyectado']>=str(m.CUT) and u['duracion']>0 for u in nuevo['partidas']):
            errores.append(dict(archivo='Red',fila=0,detalle=r['id']+' tiene una predecesora pendiente. Revisa el avance.'))
    if errores:return res,None
    res['impacto']=m.delta(m.calcular(state),nuevo)
    return res,post
