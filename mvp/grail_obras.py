"""Proyector de la cartera. Cada obra tiene un MemoryProject independiente."""
import asyncio
from contextlib import closing
import json
import logging
from pathlib import Path
import sqlite3
import uuid

import actas_grail
import gestion
from verificacion_grail import registrar


def observacion(r):
    oid,evento = r["obra"],r["id"]
    obra = f"OBRA_{oid}"
    nombre = f"EVENTO_{oid}_{evento}"
    entidades = [dict(name=obra,type="OBRA",description=obra),
                 dict(name=nombre,type="EVENTO",description=r["tipo"])]
    enlaces = [dict(source=nombre,target=obra,relationship_type="PERTENECE_A",description=r["tipo"])]
    if r["partida"]:
        codigo = obra+"_"+r["partida"]
        entidades.append(dict(name=codigo,type="PARTIDA",description=r["partida"]))
        enlaces.append(dict(source=nombre,target=codigo,relationship_type="DOCUMENTA",description=r["tipo"]))
    datos = json.loads(r["resumen"])
    previos = {d["anterior"] for d in datos.get("diferencias",[])}
    if "promesa" in datos:
        previos.add(datos["promesa"])
    relaciones = {id_:"DISCREPA_CON" for id_ in previos}
    if r["tipo"]=="suministro":
        relaciones[datos["promesa"]] = "VERIFICA" if datos["hito"]=="disponible" else "DOCUMENTA"
    if "sustituye" in datos:
        relaciones[datos["sustituye"]] = "ANULA" if r["tipo"]=="anulacion" else "SUSTITUYE"
    if r["tipo"] in ("solicitud","resolucion"):
        relaciones.update({id_:"CITA" for id_ in datos["fuentes"]})
        if "solicitud" in datos:
            relaciones[datos["solicitud"]] = "RESUELVE"
    if r["tipo"]=="decision":
        relaciones[datos["fuente"]] = "APRUEBA_INTERVENCION"
    if r["tipo"]=="control":
        relaciones[datos["decision"]] = "VERIFICA"
        relaciones[datos["acta"]] = "CITA"
    for previo in sorted(relaciones):
        destino = f"EVENTO_{oid}_{previo}"
        entidades.append(dict(name=destino,type="EVENTO",description="Antecedente"))
        enlaces.append(dict(source=nombre,target=destino,relationship_type=(
            "VERIFICA" if r["tipo"] in ("resultado","costo_final","productividad") else relaciones[previo]),description="Misma partida"))
    contenido = nombre+" · "+r["resumen"]
    if r["tipo"] == "acta":
        # Vincular la observación al original sin copiar el documento al grafo.
        contenido += actas_grail.sello(json.loads(r["contenido"]).get("huella"))
    return dict(title=f"{obra} · v{r['revision']} · {r['tipo']}",slug=f"obra-{oid}-evento-{evento}",
                category=f"obra-{oid}/evento-{evento}",source=f"memoria_obra:{evento}",
                observed_at=r["fecha"].replace(" ","T")+"Z",tags=[f"obra-{oid}",r["tipo"]],
                entities=entidades,relationships=enlaces,content=contenido)


async def proyectar(con,raiz,oid):
    from grail import MemoryProject
    clave = con.execute("SELECT proyecto FROM memoria_obra WHERE obra=? LIMIT 1",(oid,)).fetchone()[0]
    ruta = raiz/clave
    # Si el proceso se interrumpió después de escribir, reconstruir solo la obra afectada.
    if (ruta/".escribiendo").exists() or (not (ruta/"output/final_docs.parquet").exists() and
        con.execute("SELECT 1 FROM memoria_obra WHERE obra=? AND observacion IS NOT NULL",(oid,)).fetchone()):
        clave = uuid.uuid4().hex
        ruta = raiz/clave
        with con:
            con.execute("UPDATE memoria_obra SET proyecto=?,observacion=NULL WHERE obra=?",(clave,oid))
    filas = con.execute("SELECT * FROM memoria_obra WHERE obra=? AND observacion IS NULL ORDER BY id LIMIT 50",
                        (oid,)).fetchall()
    if not filas:
        return 0
    proyecto = MemoryProject(ruta,embeddings=None,registry_home=raiz)
    marca = ruta/".escribiendo"
    for r in filas:
        marca.touch()
        valor = await registrar(proyecto,observacion(r))
        with con:
            con.execute("UPDATE memoria_obra SET observacion=? WHERE obra=? AND proyecto=? AND id=?",
                        (valor,oid,clave,r["id"]))
        marca.unlink()
    return len(filas)


async def ejecutar():
    db = Path(gestion.ruta_gestion()).resolve()
    raiz = db.parent/".grail"/db.name
    raiz.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(raiz/"escritor.sqlite3",timeout=0)) as bloqueo,closing(gestion.conectar()) as con:
        bloqueo.execute("BEGIN IMMEDIATE")
        while True:
            for (oid,) in con.execute("SELECT DISTINCT obra FROM memoria_obra").fetchall():
                try:
                    await proyectar(con,raiz,oid)
                except Exception:
                    logging.exception("Proyección pendiente en obra %d",oid)
            await asyncio.sleep(3)


if __name__=="__main__":
    asyncio.run(ejecutar())
