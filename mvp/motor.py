"""DEMO-01 | Cierre, proyección y programación de las 200 partidas.
El corte es una foto rectificable. La red siempre se reconstruye desde los CSV.
"""
import frente_demo
from base import Datos, fecha, DIA, D
from graphlib import TopologicalSorter
from math import ceil


db = Datos()
CUT = db.corte
OBRA = db.obra['obra_id']
META = db.meta
# Los nombres visibles son datos de la obra. La interfaz no los redefine.
NOMBRES = {r['codigo']:dict(tipo=r['tipo'],nombre=r['nombre'],en_frase=r['en_frase']) for r in db.leer('soporte/nombres')}
BASE_COST = db.costos(frente_demo.PARTIDA)[0]
VENTA = sum(int(v['total_contrato_neto_clp']) for v in db.partidas.values())
PRES = int(db.obra['costo_con_gg_clp'])
DIA_COST = sum(int(r['costo_incremental_dia_clp']) for r in db.leer('soporte/tarifas_extension'))
GG = BASE_COST['gg_devengado_clp'] + BASE_COST['gg_pendiente_clp']
base = {}
costos = {r['partida_id']:r for r in db.leer('costos_por_terminar') if r['fecha']==str(CUT)}
prev_date = max(f for f in db.dias if f<str(CUT))
prev_cost = {r['partida_id']: int(r['ac_directo_clp']) for r in db.leer('costos_por_terminar') if r['fecha']==prev_date}
for p,r in sorted(db.partidas.items()):
    cp,pr = costos[p],db.prog[p]
    total = int(r['cantidad'])
    avance = db.validado(p)
    plan = int(db.plan[p, str(CUT)]['cantidad_plan_acumulada'])
    base[p] = dict(id=p,nombre=r['actividad'],zona=r['sector_id'],unidad=r['unidad'],
        total=total,plan=plan,avance=avance,previo=db.validado(p,prev_date),pu=int(r['precio_directo_clp']),
        ac=int(cp['ac_directo_clp']),etc=int(cp['etc_clp']),dias=None,
        inicio=pr['inicio'],fin=pr['fin'],equipo=pr['equipo_id'],evidencia=db.av.get((p,str(CUT)),{}).get('evidencia_id',''),
        cierre=cp['cierre_id'])
assert sum(r['ac']+r['etc'] for r in base.values())+GG == BASE_COST['eac_base_con_gg_clp']
EXTRA={v['aplica_a']:int(v['valor']) for v in db.rc.values() if v['unidad']=='día corrido'}
PRED = {p:[] for p in [*base,*EXTRA]}
SUCC = {p:[] for p in PRED}
for rel in db.leer("soporte/dependencias_cpm"):
    u,v = rel['predecesora_id'],rel['sucesora_id']
    assert rel['relacion']=='fin_inicio' and int(rel['desfase_dias'])==0
    PRED[v].append(u)
    SUCC[u].append(v)
ORDEN = tuple(TopologicalSorter(PRED).static_order())
TERMINADAS = {p:min(fecha(r['fin']), min(fecha(f) for (part,f),a in db.av.items()
              if part==p and f<=str(CUT) and int(a['cantidad_validada_acumulada'])==r['total']))
              for p,r in base.items() if r['total']==r['avance']}
HH = sum(float(r['horas_total']) for r in db.leer('horas_partida')
         if r['estado']=='aprobada' and r['partida_id']==frente_demo.PARTIDA and r['fecha']<=str(CUT))
APU = float(db.jornadas(frente_demo.PARTIDA)) * db.dotacion(frente_demo.PARTIDA)[2]
PLACA = next(r for r in db.leer('inventario') if r['recurso_id']==frente_demo.MATERIAL)
PLACA_CONS = next(r for r in db.leer('conciliaciones') if r['recurso_id']==frente_demo.MATERIAL)
PLACA_APU = next(r for r in db.leer('apu_detalle') if r['recurso_id']==frente_demo.MATERIAL)
# Balance propio del corte de bodega. Corregir avance obliga a conciliar el material.
FALTA = round(float(PLACA_APU['cantidad_teorica'])-float(PLACA_CONS['consumo_confirmado'])-float(PLACA_CONS['saldo_terreno'])-float(PLACA['disponible']),3)

def inicial():
    return dict(cambios={},personas=frente_demo.INICIAL,horas=APU,checks={},decision=None,reloj='inicio',ronda=1)

def red(filas,n,hh):
    """CPM con comienzo mínimo, calendario corrido y vínculos fin-inicio.
    dias es duración restante de una actividad, no el atraso total de la obra.
    """
    ini,fin,dur,tardio,origen={},{},{},{},{}
    for p in ORDEN:
        if p in EXTRA:
            d=EXTRA[p]; minimo=CUT+DIA
        else:
            f=filas[p]
            inicio,termino=fecha(f['inicio']),fecha(f['fin'])
            q=f['total']; saldo=q-f['avance']
            d=(termino-inicio).days+1
            if not saldo:
                minimo=inicio
                d=(TERMINADAS.get(p,CUT)-inicio).days+1
            else:
                minimo=max(CUT+DIA,inicio)
                if f['dias'] is not None:
                    d=f['dias']
                elif p==frente_demo.PARTIDA:
                    d=ceil(saldo*hh/(n*8))
                elif p=='P160':
                    d=ceil(saldo*float(db.jornadas(p))/db.dotacion(p)[1])
                elif f['avance']:
                    d=ceil(saldo*d/q)
        dur[p]=max(1,d)
        first=max(PRED[p],key=fin.get,default=None)
        ini[p]=max(minimo,fin[first]+DIA) if first else minimo
        if first and fin[first]+DIA>=minimo:origen[p]=first
        fin[p]=ini[p]+(dur[p]-1)*DIA
    for p in reversed(ORDEN):
        tardio[p]=min([tardio[b]-DIA for b in SUCC[p]],default=fin['RECEP'])-(dur[p]-1)*DIA
    holg={p:(tardio[p]-ini[p]).days for p in ORDEN}
    cadena=['RECEP']
    while cadena[-1] in origen:cadena.append(origen[cadena[-1]])
    return ini,fin,holg,dur,list(reversed(cadena))

def items(state):
    return {k:{**v,**state['cambios'].get(k,{})} for k,v in base.items()}

def escenario(opt,filas,hh,eac):
    pares=int(opt['pares_adicionales'])
    n=int(opt['personas_base'])+2*pares
    i,f,h,d,path=red(filas,n,hh)
    plazo=f['RECEP']; atraso=max(0,(plazo-META).days)
    dur=d[frente_demo.PARTIDA] if filas[frente_demo.PARTIDA]['avance']<filas[frente_demo.PARTIDA]['total'] else 0
    refuerzo=(int(opt['movilizacion_clp'])+pares*int(opt['prima_par_dia_clp'])*dur) if dur else 0
    extra=refuerzo+DIA_COST*atraso
    costo=eac+extra
    meta=min(filas[frente_demo.PARTIDA]['total'],filas[frente_demo.PARTIDA]['avance']+3*n)
    previsto=min(filas[frente_demo.PARTIDA]['total'],round(filas[frente_demo.PARTIDA]['avance']+3*n*8/hh,2))
    a=dict(id=opt['accion_id'],personas=n,dias=dur,fin=str(f[frente_demo.PARTIDA]),entrega=str(plazo),
        atraso=atraso,refuerzo=refuerzo,extension=DIA_COST*atraso,extra=extra,costo=costo,
        utilidad=VENTA-costo,margen=round(100*(VENTA-costo)/VENTA,4),
        conservada=round(100*(VENTA-costo)/(VENTA-PRES),3),meta=meta,previsto=previsto,
        ruta=[dict(id=p,desde=str(i[p]),hasta=str(f[p]),dias=d[p])for p in path])
    return a,(i,f,h,d)

def calcular(state):
    filas=items(state)
    ac=sum(r['ac'] for r in filas.values())
    etc=sum(r['etc'] for r in filas.values())
    pv=sum(r['pu']*r['plan'] for r in filas.values())
    ev=sum(r['pu']*r['avance'] for r in filas.values())
    eac=ac+etc+GG
    escenarios=[]; selected=None;actual=None
    for opt in db.ofertas:
        a,info=escenario(opt,filas,state['horas'],eac)
        a['disponible']=a['personas']<=state['personas']
        escenarios.append(a)
        if a['personas']==state['personas']: selected=a;actual=info
    best=min((s for s in escenarios if s['disponible']),key=lambda row:(row['extra'],row['atraso'],row['personas']))
    ini,fin,holg,dur=actual
    for p,r in filas.items():
        r.update(ev=r['avance']*r['pu'],pv=r['plan']*r['pu'],cv=r['avance']*r['pu']-r['ac'],
                 sv=(r['avance']-r['plan'])*r['pu'],pres=r['total']*r['pu'],eac=r['etc']+r['ac'],
                 proyectado=str(fin[p]),desde=str(ini[p]),holgura=holg[p],duracion=dur[p] if r['total']>r['avance'] else 0,
                 critica=holg[p]==0 and r['total']>r['avance'],predecesoras=PRED[p],sucesoras=SUCC[p],
                 modificado=p in state['cambios'])
        r['desvio']=r['eac']-r['pres']
    curva=[{**r} for r in BASE_COST['curva_s']]
    next(r for r in curva if r['fecha']==str(CUT)).update(ev_clp=ev,ac_clp=ac)
    med=filas[frente_demo.PARTIDA]['avance']
    obs=round(HH/med,5) if med else None
    revision=min(filas[frente_demo.PARTIDA]['total'],round(med+24*state['personas']/obs,2)) if obs else None
    promesa='Contradicha' if selected['atraso'] else ('Respaldada' if len(state['checks'])==4 and state['reloj']!='vencida' else 'Condicionada')
    return dict(**selected,pv=pv,ev=ev,ac=ac,etc=etc,gg=GG,cv=ev-ac,sv=ev-pv,
        spi=round(ev/pv,4) if pv else None,cpi=round(ev/ac,4) if ac else None,
        venta=VENTA,presupuesto=PRES,base=eac,utilidad_inicial=VENTA-PRES,
        nombres=NOMBRES,frente=frente_demo.PARTIDA,dotaciones=list(frente_demo.DOTACIONES),control=str(frente_demo.CONTROL),obra=OBRA,corte=str(CUT),objetivo=str(META),partidas=list(filas.values()),escenarios=escenarios,
        curva=curva,criticas=[p for p,r in filas.items() if r['critica']],optima=best['id'],
        hh=HH,obs=obs,revision=revision,placa=FALTA,promesa=promesa)

def resumen(v):
    return {k:v[k] for k in ['utilidad','costo','margen','entrega','atraso','ev','ac','etc','cv','sv','criticas','id','meta','optima','refuerzo','extension']}

def delta(antes,despues):
    return dict(antes=resumen(antes),despues=resumen(despues),
        directo=despues['base']-antes['base'],
        refuerzo=despues['refuerzo']-antes['refuerzo'],
        extension=despues['extension']-antes['extension'],
        utilidad=despues['utilidad']-antes['utilidad'],
        dias=(fecha(despues['entrega'])-fecha(antes['entrega'])).days)
