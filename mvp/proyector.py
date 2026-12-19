"""Escritor local de memoria. Ejecutar aparte del servidor HTTP."""
import argparse
import asyncio
import json
import logging
from contextlib import closing
from pathlib import Path
import sqlite3
import uuid

import servicio
from verificacion_grail import registrar


def observacion(version, ensayo, fecha, tipo, resumen):
    r = json.loads(resumen)
    categoria = f"{r['obra']}/ensayo-{ensayo}/{r['corte']}/v{version}"
    evento = f"EVENTO_V{version}"
    entidades = [dict(name=evento, type="EVENTO", description=tipo)]
    enlaces = []
    partidas = set(r["criticas"] + r["partidas"])
    if "documento" in r:
        doc = r["documento"]
        nombre = f"DOCUMENTO_V{version}"
        entidades.append(dict(name=nombre, type="DOCUMENTO", description=doc["tipo"]+" "+doc["corte"]))
        enlaces.append(dict(source=nombre, target=evento, relationship_type="ARCHIVADO_EN",
                            description=doc["corte"]))
        for partida in sorted({h["partida"] for h in doc["hechos"]}):
            partidas.add(partida)
            enlaces.append(dict(source=nombre, target=partida, relationship_type="DOCUMENTA",
                                description=doc["corte"]))
        for rol in sorted({e["rol"] for i in doc.get("investigaciones",[]) for e in i["evidencias"]}):
            agente = "ROL_" + rol.upper()
            entidades.append(dict(name=agente, type="ROL", description="Gemelo de "+rol))
            enlaces.append(dict(source=agente, target=nombre, relationship_type="CONTRASTA",
                                description="Contraste documental de solo lectura"))
        for previo in sorted({x["anterior"] for x in doc["contrastes"]}):
            otro = f"DOCUMENTO_V{previo}"
            entidades.append(dict(name=otro, type="DOCUMENTO", description="Antecedente "+doc["corte"]))
            enlaces.append(dict(source=nombre, target=otro, relationship_type="DISCREPA_CON",
                                description="Valores distintos al mismo corte. Requiere revisión."))
    if "decision" in r.get("conocimiento", {}):
        decision = f"DECISION_V{version}"
        entidades.append(dict(name=decision, type="DECISION", description="Decisión del cierre"))
        enlaces.append(dict(source=decision, target=evento, relationship_type="RESUELVE", description=tipo))
    if "investigacion" in r:
        ciclo = f"INVESTIGACION_H05_{ensayo}"
        entidades.append(dict(name=ciclo, type="INVESTIGACION", description="Seguimiento del hito H05"))
        enlaces.append(dict(source=ciclo, target=evento, relationship_type="EVALUADA_EN",
                            description=r["investigacion"]["fase"]))
    if "gemelo" in r:
        reporte = r["gemelo"]
        partidas.add(reporte["partida"])
        nombre = "ROL_" + reporte["rol"].upper()
        entidades.append(dict(name=nombre, type="ROL", description="Gemelo de " + reporte["rol"]))
        enlaces.extend([dict(source=nombre, target=evento, relationship_type="RESPONDE_EN",
                             description=tipo),
                        dict(source=evento, target=reporte["partida"], relationship_type="VERIFICA",
                             description=reporte["clave"])])
    if "promesa" in r:
        p = r["promesa"]
        partidas.add(p["partida"])
        nombre = "PROMESA_" + p["id"].upper()
        entidades.append(dict(name=nombre, type="PROMESA",
                              description=f"Compromiso de {p['partida']} al {p['meta']}"))
        enlaces.extend([
            dict(source=nombre, target=p["partida"], relationship_type="SOBRE",
                 description="Alcance comprometido de la partida"),
            dict(source=nombre, target=evento,
                 relationship_type="VERIFICADA_EN" if "plazo" in p else "EMITIDA_EN",
                 description=tipo)])
    for partida in sorted(partidas):
        entidades.append(dict(name=partida, type="PARTIDA",
                              description=servicio.m.base[partida]["nombre"]))
        for campo, relacion in [("criticas", "CRITICA_EN"), ("partidas", "RECTIFICADA_EN")]:
            if partida in r[campo]:
                enlaces.append(dict(source=partida, target=evento, relationship_type=relacion,
                                    description=f"{partida} {relacion} {evento}"))
    return dict(title=f"v{version} · {tipo}", slug=f"evento-{version}", category=categoria,
                source=f"eventos:{version}", observed_at=fecha.replace(" ", "T") + "Z",
                tags=[f"v{version}", f"ensayo-{ensayo}"], entities=entidades,
                relationships=enlaces, content=f"DEMO-01 · Simulación. {tipo}. {resumen}")


async def procesar(con, raiz):
    from grail import MemoryProject

    # Una marca sin retirar señala una escritura interrumpida en Markdown/Parquet.
    # Reconstruir ese ensayo en un proyecto nuevo evita duplicados y datos parciales.
    for (clave,) in con.execute("SELECT DISTINCT proyecto FROM memoria").fetchall():
        ruta = raiz / clave
        if (ruta / ".escribiendo").exists() or not (ruta / "output/final_docs.parquet").exists():
            confirmado = con.execute(
                "SELECT 1 FROM memoria WHERE proyecto=? AND observacion IS NOT NULL", (clave,)).fetchone()
            if confirmado or ruta.exists():
                with con:
                    con.execute("""UPDATE memoria SET proyecto=?,observacion=NULL,categoria=NULL
                                   WHERE proyecto=?""", (uuid.uuid4().hex, clave))

    filas = con.execute("""SELECT version,ensayo,fecha,tipo,resumen,proyecto
        FROM memoria JOIN eventos USING(version)
        WHERE observacion IS NULL ORDER BY version""").fetchall()
    anterior = None
    for v, ensayo, fecha, tipo, resumen, clave in filas:
        ruta = raiz / clave
        if anterior != clave:
            proyecto = MemoryProject(ruta, embeddings=None, registry_home=raiz)
            anterior = clave
        marca = ruta / ".escribiendo"
        marca.touch()
        datos = observacion(v, ensayo, fecha, tipo, resumen)
        identidad = await registrar(proyecto, datos)
        with con:
            con.execute("UPDATE memoria SET observacion=?,categoria=? WHERE version=? AND proyecto=?",
                        (identidad, datos["category"], v, clave))
        marca.unlink()
    import fuentes_demo
    await fuentes_demo.proyectar(con, raiz)
    return len(filas)


async def ejecutar(db, una_vez):
    raiz = Path(db).resolve().parent / ".grail" / Path(db).resolve().name
    raiz.mkdir(parents=True, exist_ok=True)
    # El bloqueo de escritor usa otro archivo, sin retener la transacción web.
    with closing(sqlite3.connect(raiz / "escritor.sqlite3", timeout=0)) as bloqueo:
        bloqueo.execute("BEGIN IMMEDIATE")
        with closing(sqlite3.connect(db)) as con:
            while True:
                try:
                    cantidad = await procesar(con, raiz)
                    if cantidad or una_vez:
                        print(f"GRAIL · Eventos verificados {cantidad}", flush=True)
                    if una_vez:
                        return
                except Exception:
                    if una_vez:
                        raise
                    logging.exception("Proyección pendiente. Reintento en 15 segundos")
                    await asyncio.sleep(15)
                await asyncio.sleep(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--una-vez", action="store_true")
    args = parser.parse_args()
    servicio.preparar()
    asyncio.run(ejecutar(servicio.DB, args.una_vez))
