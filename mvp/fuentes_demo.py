"""Línea base sintética inmutable. Se proyecta separada de los eventos rectificables."""
from contextlib import closing
from functools import lru_cache
from itertools import zip_longest
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
import uuid

import consulta_grail
import indice_grail
import observabilidad
import paginacion_grail as paginas
import instalacion
from verificacion_grail import registrar

FUENTES = {
    "partidas.example.csv": "Partidas y contrato",
    "presupuesto_financiero.example.csv": "Presupuesto aprobado",
    "programa.example.csv": "Programación original",
    "apu_detalle.example.csv": "Recursos y precios unitarios",
    "inventario.example.csv": "Existencias de bodega",
    "soporte/dependencias_cpm.csv": "Dependencias del programa",
}


def preparar(con):
    con.execute("""CREATE TABLE IF NOT EXISTS origen_demo(
        ensayo INTEGER PRIMARY KEY, proyecto TEXT NOT NULL, referencias TEXT NOT NULL)""")


@lru_cache(maxsize=1)
def _tablas():
    tablas = {}
    for nombre in FUENTES:
        fuente = "datos/" + nombre
        raw = (instalacion.raiz()/fuente).read_bytes()
        if hashlib.sha256(raw).hexdigest() != instalacion.ARCHIVOS[fuente]:
            raise ValueError("Cambió una fuente de la demo.")
        texto = raw.decode("utf-8-sig").strip()
        tablas[fuente] = (texto, list(csv.DictReader(io.StringIO(texto))))
    return tablas


def _partidas(fila):
    if "partida_id" in fila:
        return [fila["partida_id"]]
    return [fila["predecesora_id"], fila["sucesora_id"]]


def _grafo(fuente, filas):
    nodos, enlaces = {}, []
    nombre = fuente.split("/")[-1].split(".")[0].upper()
    nodos[nombre] = dict(name=nombre, type="FUENTE", description=fuente)
    for fila in filas:
        p = _partidas(fila)[0]
        for codigo in _partidas(fila):
            nodos[codigo] = dict(name=codigo, type="PARTIDA", description=fila.get("actividad",codigo))
        if "sucesora_id" in fila:
            origen, destino, tipo = p, fila["sucesora_id"], "PRECEDE"
        elif "recurso_id" in fila:
            r = fila["recurso_id"]
            nodos[r] = dict(name=r, type="RECURSO", description=fila.get("nombre",fila["producto_id"]))
            if "bodega_id" in fila:
                b = fila["bodega_id"]
                nodos[b] = dict(name=b, type="BODEGA", description="Bodega "+b)
                enlaces.append(dict(source=p, target=r, relationship_type="TIENE_STOCK", description=fuente))
                origen, destino, tipo = r, b, "ALMACENADO_EN"
            else:
                origen, destino, tipo = p, r, "UTILIZA"
        else:
            origen, destino, tipo = p, nombre, "FIGURA_EN"
        enlaces.append(dict(source=origen, target=destino, relationship_type=tipo, description=fuente))
    return list(nodos.values()), enlaces


def _disponible(raiz, clave):
    if not clave or not re.fullmatch("[a-f0-9]{32}", clave):
        return False
    ruta = raiz/clave
    return ruta.resolve() == ruta and all((ruta/p).is_file() for p in (
        "meta.json", "output/final_docs.parquet", "output/final_text_units.parquet"))


async def proyectar(con, raiz):
    from grail import MemoryProject
    # El paquete se reconstruye desde el repositorio si un respaldo carece del índice.
    for ensayo, in con.execute("SELECT DISTINCT ensayo FROM memoria").fetchall():
        previo = con.execute("SELECT proyecto FROM origen_demo WHERE ensayo=?", (ensayo,)).fetchone()
        if previo and _disponible(raiz, previo[0]):
            continue
        clave = uuid.uuid4().hex
        proyecto = MemoryProject(raiz/clave, embeddings=None, registry_home=raiz)
        refs = {}
        for fuente, (texto, filas) in _tablas().items():
            nodos, enlaces = _grafo(fuente, filas)
            refs[fuente] = await registrar(proyecto, dict(
                title=FUENTES[fuente[6:]], content=texto, source=fuente,
                category=f"ensayo-{ensayo}/base-{len(refs)}", tags=[f"ensayo-{ensayo}"],
                entities=nodos, relationships=enlaces))
        # Publicar el lote completo únicamente tras la lectura de verificación.
        with con:
            con.execute("INSERT OR REPLACE INTO origen_demo VALUES (?,?,?)",
                        (ensayo, clave, json.dumps(refs)))


def _origen(con, ensayo):
    fila = con.execute("""SELECT min(version), origen_demo.proyecto, referencias FROM memoria
        LEFT JOIN origen_demo USING(ensayo) WHERE ensayo=?""",
        (ensayo,)).fetchone()
    return fila[0], fila[1], json.loads(fila[2] or "{}")


def lectura(con, ensayo, version, entidad):
    """Identifica la proyección del explorador, que puede cambiar sin un nuevo cierre."""
    eventos = con.execute("""SELECT version, proyecto, observacion FROM memoria
                             WHERE ensayo=? ORDER BY version""", (ensayo,)).fetchall()
    db = Path(con.execute("PRAGMA database_list").fetchone()[2]).resolve()
    raiz = db.parent / ".grail" / db.name
    proyecto = eventos[0][1] if eventos else None
    disponible = _disponible(raiz, proyecto)
    escribiendo = disponible and (raiz/proyecto/".escribiendo").exists()
    # Sin filtro de partida no se intercalan fuentes originales.
    origen = None
    if entidad:
        _, clave, refs = _origen(con, ensayo)
        origen = (clave, refs, _disponible(raiz, clave))
    datos = (ensayo, version, entidad, eventos, disponible, escribiendo, origen)
    return hashlib.sha256(json.dumps(datos, sort_keys=True).encode()).hexdigest()


def listar(con, ensayo):
    version, clave, refs = _origen(con, ensayo)
    if version is None:
        return []
    db = Path(con.execute("PRAGMA database_list").fetchone()[2]).resolve()
    if not _disponible(db.parent/".grail"/db.name, clave):
        refs = {}
    return [dict(nombre=FUENTES[f[6:]], fuente=f, tipo="Línea base", version=version,
                 registros=len(filas), verificado=f in refs, observacion=refs.get(f),
                 entidades=sorted({p for fila in filas for p in _partidas(fila) if p.startswith("P")}))
            for f, (_, filas) in _tablas().items()]


def _recuperar(ruta, refs, version, entidad, consulta, limite, explorar):
    from pyarrow.parquet import ParquetFile

    docs = ParquetFile(ruta/"output/final_docs.parquet").read(
        columns=["source", "id", "raw_content"]).to_pylist()
    unidades = ParquetFile(ruta/"output/final_text_units.parquet").read(
        columns=["document_id", "id", "relationship_ids"]).to_pylist()
    por_id = {u["document_id"]:u for u in unidades}
    if len(docs) != len(FUENTES):
        raise ValueError("Índice incompleto.")
    candidatos = []
    conceptos = indice_grail.conceptos(consulta or "")
    cumple = indice_grail.filtro_codigos(consulta or "")
    codigos = {k.upper() for k in conceptos if indice_grail.CODIGO.fullmatch(k)}
    for doc in docs:
        fuente = doc["source"]
        original, filas = _tablas()[fuente]
        if doc["id"] != refs[fuente] or doc["raw_content"].strip() != original:
            raise ValueError("La observación no corresponde a la fuente.")
        unidad = por_id[doc["id"]]
        nombre = FUENTES[fuente[6:]]
        grupos = {}
        for n, fila in enumerate(filas, 2):
            claves = set(_partidas(fila))
            claves.update(fila[k] for k in ("recurso_id","producto_id","bodega_id") if k in fila)
            if (entidad and entidad not in claves) or (codigos and not cumple(indice_grail.conceptos(" ".join(claves)))):
                continue
            # Una fuente por partida: agrupar sus recursos sin mezclar filas de otras partidas.
            codigo = entidad or next(iter(sorted(claves & codigos)), _partidas(fila)[0])
            grupos.setdefault(codigo, []).append((n, fila))
        for codigo, seleccion in grupos.items():
            texto = " ".join(json.dumps(f, ensure_ascii=False) for _, f in seleccion)
            peso = len(conceptos.keys() & indice_grail.conceptos(nombre+" "+texto).keys())
            if consulta and not peso and not codigos:
                continue
            relaciones = [r for r in unidad["relationship_ids"] if codigo in r.split("|")[:2]]
            candidatos.append((peso,dict(
                id=f"{fuente}#{codigo}", categoria=nombre, tipo="Línea base", fuente=fuente,
                observacion=doc["id"], version=version, unidad=unidad["id"], entidades=[codigo],
                relaciones=relaciones[:12], filas=[n for n,_ in seleccion[:6]],
                contenido=[f for _,f in seleccion[:6]] if explorar else nombre+" · Original de la demo. "+ " ".join(
                    json.dumps(f, ensure_ascii=False) for _,f in seleccion[:6]),
                truncado=len(seleccion)>6)))
    candidatos.sort(key=lambda x: -x[0])
    observabilidad.linea_base(candidatos)
    return [x[1] for x in candidatos[:limite]]


def consultar(db, *, ensayo, version, explorar=False, limite=8, desde=0, **filtros):
    """Cruzar antecedentes y originales verificados. Los originales no sustituyen rectificaciones."""
    resultado = consulta_grail.candidatos_demo(db, ensayo=ensayo, version=version, limite=limite, desde=desde, **filtros)
    entidad = (filtros.get("entidad") or "").strip().upper()
    consulta = filtros.get("consulta")
    if (not (entidad or consulta) or filtros.get("observacion") or filtros.get("categoria")
            or resultado["estado"] not in ("verificada", "sin_resultados", "parcial", "pendiente")):
        return paginas.pagina(resultado, limite, desde)
    db = Path(db).resolve()
    try:
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro", uri=True)) as con:
            base, clave, refs = _origen(con, ensayo)
            if not clave:
                resultado["linea_base"] = "pendiente"
                return paginas.pagina(resultado, limite, desde)
            ruta = db.parent/".grail"/db.name/clave
            if not _disponible(ruta.parent, clave):
                raise ValueError("Proyecto inválido.")
            originales = _recuperar(ruta, refs, base, entidad, consulta, desde + limite + 1, explorar)
            if con.execute("SELECT version,ensayo FROM memoria ORDER BY version DESC LIMIT 1").fetchone() != (version, ensayo):
                return dict(estado="desactualizada", evidencias=[])
    except Exception:
        resultado["linea_base"] = "no_disponible"
        return paginas.pagina(resultado, limite, desde)
    if originales:
        # Un orden estable aunque se cambie el límite entre dos páginas.
        pares = zip_longest(resultado["evidencias"], originales)
        resultado["evidencias"] = [fila for par in pares for fila in par if fila is not None]
        resultado["estado"] = "parcial" if resultado.get("pendientes") or resultado.get("escribiendo") else "verificada"
    return paginas.pagina(resultado, limite, desde)
