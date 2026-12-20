"""Índice experimental de plazo por obra. Solo usa etiquetas verificadas de su propia cartera."""
import json
import evidencia_obra
import procedencia_obra
from math import prod

VERSION = "plazo-bernoulli-1"
MIN_ENTRENO = 30
MIN_PRUEBA = 10


def variables(p,meta,registros):
    # Foto inmutable al emitir. No se usan observaciones posteriores del frente.
    conflicto = any(evidencia_obra.activos(registros))
    return [int(meta<p["fin"]),int(p["holgura"]==0),int(p["avance"]>0),int(conflicto)]


def historial(con,oid,*,hasta_evento=None,antes_de=None):
    muestras, _ = seguimiento(con, oid, hasta_evento=hasta_evento, antes_de=antes_de)
    return muestras


def seguimiento(con,oid,*,hasta_evento=None,antes_de=None):
    """Distingue las muestras verificadas de todas las partidas con promesas."""
    origen = procedencia_obra.sintetico(con, oid)
    filas = con.execute("""SELECT id,partida,tipo,resumen FROM memoria_obra
        WHERE obra=? AND tipo IN ('promesa','resultado') AND (? IS NULL OR id<=?)
        ORDER BY id""",(oid,hasta_evento,hasta_evento))
    promesas = {}
    partidas = set()
    muestras = []
    for evento,codigo,tipo,texto in filas:
        d = json.loads(texto)
        if tipo=="promesa":
            if d.get("sintetico") is origen:
                promesas[evento]=(codigo,d)
                partidas.add(codigo)
        else:
            pid = d["promesa"]
            if pid in promesas and promesas[pid][0]==codigo:
                _,emision = promesas.pop(pid)
                if antes_de and not (emision.get("corte") and d.get("corte")
                                     and emision["corte"] < d["corte"] < antes_de
                                     and emision["corte"] < d["fecha"] <= d["corte"]):
                    continue
                y = int(d["estado"]=="cumplida" and d["fecha"]<=emision["meta"])
                muestras.append((pid,evento,emision.get("variables"),y))
    return muestras, sorted(partidas)


def entrenar(filas):
    # Naive Bayes de Bernoulli con suavizado de Laplace.
    grupos = []
    for clase in (0,1):
        xs = [x for _,_,x,y in filas if y==clase]
        grupos.append(((len(xs)+1)/(len(filas)+2),
                       [(sum(col)+1)/(len(xs)+2) for col in zip(*xs)]))
    return grupos


def predecir(modelo,x):
    pesos = [prior*prod(p if v else 1-p for p,v in zip(ps,x)) for prior,ps in modelo]
    return pesos[1]/sum(pesos)


def evaluar(muestras,x=None):
    n = len(muestras)
    aciertos = sum(r[3] for r in muestras)
    elegibles = sorted(r for r in muestras if r[2] is not None)
    r = dict(verificadas=n,cumplidas=aciertos,historico=round(100*aciertos/n,1) if n else None,
             elegibles=len(elegibles),modelo=VERSION,indice=None)
    if len(elegibles)<MIN_ENTRENO+MIN_PRUEBA:
        return dict(r,aviso="Se necesitan al menos 40 resultados con datos de emisión en esta obra.")
    prueba = elegibles[-max(MIN_PRUEBA,len(elegibles)//4):]
    base = [fila for fila in elegibles if fila[1]<prueba[0][0]]
    r.update(entrenamiento=len(base),prueba=len(prueba))
    if len(base)<MIN_ENTRENO or any(len({f[3] for f in grupo})<2 for grupo in (base,prueba)):
        return dict(r,aviso="Faltan cierres anteriores al período de prueba o variedad de resultados.")
    modelo = entrenar(base)
    media = sum(f[3] for f in base)/len(base)
    error = sum((predecir(modelo,f[2])-f[3])**2 for f in prueba)/len(prueba)
    referencia = sum((media-f[3])**2 for f in prueba)/len(prueba)
    r.update(brier=round(error,5),referencia=round(referencia,5))
    if error>=referencia:
        return dict(r,aviso="El índice no mejora la frecuencia histórica en la prueba temporal.")
    if x is not None:
        r["indice"]=round(100*predecir(entrenar(elegibles),x),1)
    return dict(r,aviso="Índice experimental habilitado para nuevas promesas.")


def estado(con,oid,abierta):
    muestras = historial(con,oid)
    r = evaluar(muestras)
    r["sintetico"] = procedencia_obra.sintetico(con, oid)
    if abierta and abierta["datos"].get("sintetico") is r["sintetico"]:
        original = abierta["datos"].get("pronostico")
        r["emision"] = original or dict(indice=None,aviso="Promesa anterior al índice.")
    return r
