"""Lectura estructural de GRAIL para el agente, acotada a un cierre autorizado."""
import asyncio
import json
from contextlib import closing
from pathlib import Path
import re
import sqlite3

import indice_grail
import fragmentos_grail


def _resultado(estado, evidencias=None, **datos):
    return dict(estado=estado, evidencias=evidencias or [], **datos)


def _validar(alcance, version, entidad, categoria, limite):
    if any(type(x) is not int or x < 1 for x in (alcance, version, limite)) or limite > 20:
        raise ValueError("Se requiere un cierre válido y un límite de 1 a 20.")
    for dato, maximo in ((entidad, 120), (categoria, 240)):
        if dato is not None and (not isinstance(dato, str) or not dato.strip()
                                 or len(dato) > maximo or not dato.isprintable()):
            raise ValueError("Revisa los filtros de GRAIL.")


def _demo(con, ensayo, version):
    vigente = con.execute("SELECT version,ensayo FROM memoria ORDER BY version DESC LIMIT 1").fetchone()
    if not vigente or tuple(vigente) != (version, ensayo):
        return None
    return con.execute("""SELECT version AS evento,version,proyecto,categoria,observacion,tipo,resumen,fecha, NULL as partida
        FROM memoria JOIN eventos USING(version) WHERE ensayo=? ORDER BY version DESC""",
                       (ensayo,)).fetchall()


def _cartera(con, sid, obra, revision, cortes=None, vigilancia=None, actas_historicas=None):
    import gestion
    if vigilancia is None:
        usuario = gestion.actual(con, sid)
        gestion.permitir(usuario, "Inicia sesión.", 401)
        gestion.permitir(gestion.acceso(usuario, obra))
    else:
        import seguimiento
        cuenta, permiso = vigilancia
        gestion.permitir(permiso and permiso.startswith("grail:") and seguimiento.permiso(con, obra, cuenta) == permiso)
    actual = con.execute("SELECT revision FROM proyectos WHERE id=? AND archivada=0", (obra,)).fetchone()
    if not actual or actual[0] != revision:
        return None
    filas = con.execute("""SELECT id AS evento,revision AS version,proyecto,
        'obra-'||obra||'/evento-'||id AS categoria,observacion,tipo,resumen,fecha,partida
        FROM memoria_obra WHERE obra=? ORDER BY id DESC""", (obra,)).fetchall()
    if cortes is not None:
        filas = [f for f in filas if f["version"] in cortes]
    if actas_historicas is not None:
        # Solo ids seleccionados en el servidor por memoria_temporal. Nunca ampliar el ámbito.
        return [f for f in filas if f["tipo"]=="acta" and f["evento"] in actas_historicas]
    # También se retira el original mientras su rectificación o anulación espera proyección.
    retiradas = {json.loads(f["resumen"]).get("sustituye") for f in filas
                 if f["tipo"] in ("acta","anulacion")}
    return [f for f in filas if f["evento"] not in retiradas]


def _consultar(db, registros, etiqueta, entidad, categoria, limite, obra=None, observacion=None, consulta=None, modo="cascade", *, version_consultada):
    indice_grail.validar(consulta, modo)
    db = Path(db).resolve()
    try:
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro", uri=True)) as con:
            con.row_factory = sqlite3.Row
            filas = registros(con)
            if filas is None:
                return _resultado("desactualizada")
            if not filas:
                return _resultado("sin_resultados")
            clave = filas[0]["proyecto"]
            if (not re.fullmatch("[a-f0-9]{32}", clave)
                    or any(f["proyecto"] != clave for f in filas)):
                return _resultado("inconsistente")
            # Solo es seguro recuperar el prefijo ya confirmado. Un salto en la
            # cola podría omitir una corrección de los antecedentes posteriores.
            confirmadas = [f for f in filas if f["observacion"]]
            pendientes = len(filas) - len(confirmadas)
            if confirmadas != filas[pendientes:]:
                return _resultado("inconsistente")
            vigencia = dict(pendientes=pendientes, parcial=True, vigencia="historica",
                            version_consultada=version_consultada,
                            ultima_version_verificada=confirmadas[0]["version"] if confirmadas else None,
                            advertencia="Solo antecedentes históricos. No permiten confirmar el cierre vigente.")
            if not confirmadas:
                return _resultado("pendiente", **vigencia)
            bloque = None
            if observacion is not None:
                if not isinstance(observacion, str) or not observacion or len(observacion) > 120:
                    raise ValueError("Identificador de GRAIL inválido.")
                solicitud = re.fullmatch(r"([^#]+)#b(\d{1,8})", observacion)
                if solicitud:
                    observacion, bloque = solicitud[1], int(solicitud[2])
                    if consulta:
                        raise ValueError("Para abrir un bloque indica solo su referencia y el alcance.")
                coincide = next((f for f in confirmadas if f["observacion"] == observacion), None)
                if not coincide or (categoria and categoria != coincide["categoria"]):
                    return _resultado("pendiente", **vigencia) if pendientes else _resultado("sin_resultados")
                if any(r["tipo"]=="acta" and json.loads(r["resumen"]).get("sustituye")==coincide["evento"]
                       for r in confirmadas):
                    return _resultado("sin_resultados")
                categoria = coincide["categoria"]
            raiz = db.parent / ".grail" / db.name
            ruta = raiz / clave
            if (ruta.resolve() != ruta or not (ruta/"meta.json").is_file()
                    or not (ruta/"output/final_docs.parquet").is_file()):
                return _resultado("no_disponible")
            if (ruta/".escribiendo").exists():
                return _resultado("pendiente", escribiendo=True, **vigencia)
            try:
                resultado = _recuperar(ruta, confirmadas, etiqueta, entidad, categoria, limite, obra,
                                       consulta, modo, bloque, version_consultada, pendientes)
            except Exception:
                # El SDK es opcional. No exponer errores de archivos ni usar SQLite como sustituto.
                return _resultado("no_disponible")
            if (ruta/".escribiendo").exists() or registros(con) != filas:
                return _resultado("desactualizada")
            if pendientes and resultado["estado"] in ("verificada", "sin_resultados"):
                resultado.update(vigencia, estado="parcial" if resultado["evidencias"] else "pendiente")
            return resultado
    except sqlite3.Error:
        return _resultado("no_disponible")


def _recuperar(ruta, filas, etiqueta, entidad, categoria, limite, obra, consulta, modo, bloque, version, pendientes):
    from grail import MemoryProject
    from pyarrow.parquet import ParquetFile

    proyecto = MemoryProject(ruta, embeddings=None, registry_home=ruta.parent)
    # En 0.1.7 category también filtra comunidades de entidades. Combinar los
    # filtros mediante la pertenencia real de cada unidad al documento.
    # Un informe histórico filtra revisiones antes de construir evidencias.
    # El SDK aplica el límite al proyecto completo, incluidas revisiones posteriores.
    docs = ParquetFile(ruta/"output/final_docs.parquet")
    respuesta = asyncio.run(proyecto.recall(tag=etiqueta, entity=entidad,
                                             category=None if entidad or consulta else categoria,
                                             limit=docs.metadata.num_rows+1))
    if not respuesta.ok:
        return _resultado("no_disponible")
    observaciones = respuesta.data["observations"]
    if entidad and not any(e["name"].upper() == entidad for e in respuesta.data["entities"]):
        return _resultado("sin_resultados")
    por_categoria = {o["category"]: o["id"] for o in observaciones}
    if len(por_categoria) != len(observaciones):
        return _resultado("inconsistente")

    # recall entrega los identificadores, pero su lista de documentos no
    # se restringe por entity y no incluye los fragmentos. Cruzar ambos índices.
    unidades = ParquetFile(ruta/"output/final_text_units.parquet").read(
        columns=["id","document_id","entity_ids","relationship_ids"]).to_pylist()
    vinculadas = {}
    for u in unidades:
        if consulta or not entidad or entidad in u["entity_ids"]:
            vinculadas.setdefault(u["document_id"], []).append(u)
    documentos = docs.read(
        columns=["id","category","source","raw_content"]).to_pylist()
    por_id = {d["id"]:d for d in documentos}
    if len(por_id) != len(documentos):
        return _resultado("inconsistente")

    evidencias = []
    documentos_indice = []
    ids_visibles = {f["evento"] for f in filas}
    presupuesto = 22000
    for f in filas:
        cat, oid, evento = f["categoria"], f["observacion"], f["evento"]
        if not consulta and categoria and cat != categoria:
            continue
        d = por_id.get(oid)
        if not d or por_categoria.get(cat) != oid or d["category"] != cat:
            return _resultado("inconsistente")
        if oid not in vinculadas:
            if entidad:
                continue
            return _resultado("inconsistente")
        if obra is None:
            fuente = f"eventos:{evento}"
            esperado = f"DEMO-01 · Simulación. {f['tipo']}. {f['resumen']}"
        else:
            fuente = f"memoria_obra:{evento}"
            esperado = f"EVENTO_{obra}_{evento} · {f['resumen']}"
        if d["source"] != fuente or d["raw_content"].rstrip("\n") != esperado:
            return _resultado("inconsistente")
        texto = d["raw_content"].rstrip("\n")
        resumen = json.loads(f["resumen"])
        if obra is not None and f["tipo"] == "acta" and resumen.get("diferencias"):
            # Una diferencia histórica puede citar un valor retirado de otra acta.
            activas = [x for x in resumen["diferencias"] if x["anterior"] in ids_visibles]
            if len(activas) != len(resumen["diferencias"]):
                resumen["diferencias"] = activas
                texto = f"EVENTO_{obra}_{evento} · " + json.dumps(resumen)
        unidad = vinculadas[oid][0]
        relaciones = [r for r in unidad["relationship_ids"] if not entidad or entidad in r.split("|")[:2]]
        evidencia = dict(id=cat, categoria=cat, observacion=oid, version=f["version"],
                         fuente=fuente, tipo=f["tipo"], contenido=texto[:2000],
                         truncado=len(texto)>2000, unidad=unidad["id"], relaciones=relaciones[:12])
        if obra is not None and f["tipo"] == "acta":
            evidencia.update(fecha_hecho=resumen.get("corte"), conocido_en=f["fecha"].replace(" ","T")+"Z")
        if consulta or bloque is not None:
            evidencia.update(obra=obra if obra is not None else "DEMO-01",
                             partida=f["partida"] or None, fecha_registro=f["fecha"],
                             vigencia="historica" if pendientes or f["version"] != version else "revision_actual")
        if bloque is not None:
            # La referencia es un localizador. El acceso se comprueba al
            # seleccionar los registros y de nuevo al terminar la lectura.
            evidencia["contenido"] = texto
            unidades = list(fragmentos_grail.dividir(evidencia, resumen))
            if bloque >= len(unidades):
                return _resultado("sin_resultados")
            return _resultado("verificada", [fragmentos_grail.presentar(evidencia, unidades, bloque, ampliar=True)])
        if consulta:
            entidades = {ent for u in vinculadas[oid] for ent in u["entity_ids"]
                         if not ent.startswith("EVENTO_") and ent != f"OBRA_{obra}"}
            evidencia["contenido"] = texto
            elegible = (not categoria or cat == categoria) and (
                not entidad or any(entidad in u["entity_ids"] for u in vinculadas[oid]))
            if entidad and obra is None and re.fullmatch(r"P\d+", entidad):
                evidencia["_partida"] = entidad
            evidencia["_elegible"] = elegible
            documentos_indice.append((evidencia, resumen, entidades, evento))
            continue
        presupuesto -= len(json.dumps(evidencia, ensure_ascii=False))
        if len(evidencias) == limite or presupuesto < 0:
            return _resultado("verificada", evidencias, parcial=True)
        evidencias.append(evidencia)
    if consulta:
        return indice_grail.recuperar(str(ruta), documentos_indice, consulta, modo, limite)
    return _resultado("verificada" if evidencias else "sin_resultados", evidencias)


def buscar(db, *, ensayo, version, entidad=None, categoria=None, limite=8, observacion=None, consulta=None, modo="cascade"):
    """DEMO-01. El servidor proporciona la ruta, el ensayo y la versión del turno."""
    _validar(ensayo, version, entidad, categoria, limite)
    return _consultar(db, lambda con: _demo(con, ensayo, version), f"ensayo-{ensayo}",
                      entidad.strip().upper() if entidad else None, categoria, limite, observacion=observacion, consulta=consulta, modo=modo, version_consultada=version)


def buscar_obra(*, sid, obra, revision, cortes=None, vigilancia=None, actas_historicas=None, entidad=None, categoria=None, limite=8, observacion=None, consulta=None, modo="cascade"):
    """La sesión es interna. Acepta el código de partida o el nombre de entidad completo."""
    import gestion
    _validar(obra, revision, entidad, categoria, limite)
    if entidad:
        entidad = entidad.strip().upper()
        if not entidad.startswith(("OBRA_", "EVENTO_")):
            entidad = f"OBRA_{obra}_{entidad}"
    return _consultar(gestion.ruta_gestion(), lambda con: _cartera(con, sid, obra, revision, cortes, vigilancia, actas_historicas),
                      f"obra-{obra}", entidad, categoria, limite, obra, observacion, consulta, modo, version_consultada=revision)
