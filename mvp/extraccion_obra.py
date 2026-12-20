"""Revisión de propuestas semánticas antes de incorporarlas al acta."""
import hashlib
import json
import re
import secrets
import time

import gateway
import lectura_acta
import semantica
from obras import exigir


def preparar(con):
    con.execute("""CREATE TABLE IF NOT EXISTS propuestas_acta(
        token TEXT PRIMARY KEY,cuenta INTEGER,vence INTEGER,contexto TEXT,datos TEXT)""")


def vinculo(b,u,fragmentos):
    alcance = [b["id"],b["revision"],b["cursor"],b["partida"],b["corte"],
               b["archivo"]["nombre"],u["id"],u["revision"],fragmentos]
    return hashlib.sha256(json.dumps(alcance,sort_keys=True).encode()).hexdigest()


def proponer(doc,o,p,corte,locales):
    codigo = p["codigo"]
    otros = {f["codigo"] for f in o["partidas"] if f["codigo"]!=codigo}
    seleccion = {}
    # La autorización no permite que una propuesta, otra partida o una nota privada
    # se eludan enviando solo una línea y omitiendo el encabezado.
    lineas, _, asunto, _ = lectura_acta.alcance(doc["fragmentos"], codigo, corte, otros)
    for ref, texto in lineas.items():
        if lectura_acta.situacion(asunto, texto)["estado"] != "constatado":
            continue
        f = doc["fragmentos"][ref]
        t = f["texto"]
        if not semantica.presente(codigo,t):
            continue
        if any(semantica.presente(k,t) for k in otros):
            continue
        if set(re.findall(r"(?<![\w-])P\d{3}(?![\w-])",t.upper()))-{codigo}:
            continue
        seleccion[ref] = f
    exigir(seleccion,"No hay fragmentos inequívocos con el código de esta partida.")
    try:
        return semantica.extraer(dict(fragmentos=seleccion,corte=corte),
            dict(id=codigo,unidad=p["unidad"],total=p["cantidad"],cartera=True),locales)
    except gateway.NoDisponible:
        raise ValueError("El servicio externo no está disponible. Puedes archivar con la lectura local.") from None


def reservar(con,b,u,doc,resultado):
    candidatos,descartados,llamadas = resultado
    token = secrets.token_urlsafe(32)
    ahora = int(time.time())
    contexto = vinculo(b,u,doc["fragmentos"])
    con.execute("DELETE FROM propuestas_acta WHERE vence<=? OR contexto=?",(ahora,contexto))
    con.execute("INSERT INTO propuestas_acta VALUES(?,?,?,?,?)",
        (token,u["id"],ahora+900,contexto,json.dumps([candidatos,llamadas])))
    return dict(token=token,descartados=descartados,llamadas=llamadas,
                propuestas=[dict(h,cita=doc["fragmentos"][h["ref"]]) for h in candidatos])


def aceptar(con,b,u,fragmentos):
    token = b.get("token")
    indices = b.get("seleccion",[])
    if token is None:
        exigir(indices==[],"Repite la extracción para aceptar propuestas.")
        return [],[]
    exigir(isinstance(token,str),"Token de extracción inválido.")
    fila = con.execute("""SELECT datos FROM propuestas_acta
        WHERE token=? AND cuenta=? AND vence>? AND contexto=?""",
        (token,u["id"],int(time.time()),vinculo(b,u,fragmentos))).fetchone()
    exigir(fila,"La propuesta cambió o venció. Repite la extracción.")
    candidatos,llamadas = json.loads(fila[0])
    exigir(isinstance(indices,list) and all(type(i) is int and 0<=i<len(candidatos) for i in indices)
           and len(indices)==len(set(indices)),"Selecciona propuestas válidas.")
    con.execute("DELETE FROM propuestas_acta WHERE token=?",(token,))
    return [candidatos[i] for i in indices], llamadas
