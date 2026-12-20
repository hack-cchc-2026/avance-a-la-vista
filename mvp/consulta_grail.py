"""Lectura estructural de GRAIL para el agente, acotada a un cierre autorizado."""
import asyncio
import json
from contextlib import closing
from pathlib import Path
import re
import sqlite3

import actas_grail
import indice_grail
import fragmentos_grail
import paginacion_grail as paginas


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


def _cartera(con, sid, obra, revision, cortes=None, vigilancia=None, actas_historicas=None, texto_partida=None):
    import gestion
    if vigilancia is None:
        usuario = gestion.actual(con, sid)
        gestion.permitir(usuario, "Inicia sesión.", 401)
        gestion.permitir(gestion.acceso(usuario, obra))
        if texto_partida is not None:
            gestion.permitir(usuario["rol"] in ("administrador", "editor"))
    else:
        gestion.permitir(texto_partida is None)
        import seguimiento
        cuenta, permiso = vigilancia
        gestion.permitir(permiso and permiso.startswith("grail:") and seguimiento.permiso(con, obra, cuenta) == permiso)
    actual = con.execute("SELECT revision,contenido FROM proyectos WHERE id=? AND archivada=0", (obra,)).fetchone()
    if not actual or actual[0] != revision:
        return None
    filas = con.execute("""SELECT id AS evento,revision AS version,proyecto,
        'obra-'||obra||'/evento-'||id AS categoria,observacion,tipo,resumen,fecha,partida,
        CASE WHEN tipo='acta' THEN json_extract(contenido, '$.huella') END AS huella,
        CASE WHEN tipo='acta' AND partida=? THEN contenido END AS acta
        FROM memoria_obra WHERE obra=? AND revision<=? ORDER BY id DESC""", (texto_partida,obra,revision)).fetchall()
    if texto_partida is not None:
        por_codigo = {p["codigo"]:p for p in json.loads(actual["contenido"])["partidas"]}
        gestion.permitir(texto_partida in por_codigo)
        p = por_codigo[texto_partida]
        otros = por_codigo.keys() - {texto_partida}
        medida = dict(unidad=p["unidad"], cantidad=p["cantidad"])
        filas = [dict(f, otros=otros, medida=medida) for f in filas]
    if cortes is not None:
        filas = [f for f in filas if f["version"] in cortes]
    if actas_historicas is not None:
        # Solo ids seleccionados en el servidor por memoria_temporal. Nunca ampliar el ámbito.
        return [f for f in filas if f["tipo"]=="acta" and f["evento"] in actas_historicas]
    # También se retira el original mientras su rectificación o anulación espera proyección.
    retiradas = {json.loads(f["resumen"]).get("sustituye") for f in filas
                 if f["tipo"] in ("acta","anulacion")}
    return [f for f in filas if f["evento"] not in retiradas]


def actas_calculo(sid, obra, revision, partida, *, corte=None):
    """Entrada interna del conciliador. No exponer los fragmentos al modelo."""
    import gestion
    _validar(obra, revision, partida, None, 1)

    def registros(con):
        filas = _cartera(con, sid, obra, revision, texto_partida=partida)
        if filas is None:
            return None
        # Retirar originales antes de filtrar la partida, incluso si cambia en la corrección.
        # Una medición puede registrarse después de su fecha de corte.
        return [f for f in filas if f["partida"] == partida and f["tipo"] in ("acta", "anulacion")
                and (f["version"] == revision if corte is None
                     else json.loads(f["resumen"]).get("corte") == corte)]

    return _consultar(gestion.ruta_gestion(), registros, f"obra-{obra}", f"OBRA_{obra}_{partida.upper()}",
                      None, None, obra, version_consultada=revision, para_calculo=True)


def _consultar(db, registros, etiqueta, entidad, categoria, limite, obra=None, observacion=None, consulta=None, modo="cascade", *, version_consultada, para_calculo=False):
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
            # Una cita debe identificar un único evento antes de filtrar o paginar.
            if len({f["observacion"] for f in confirmadas}) != len(confirmadas):
                return _resultado("inconsistente")
            if confirmadas != filas[pendientes:]:
                return _resultado("inconsistente")
            vigencia = dict(pendientes=pendientes, parcial=True, vigencia="historica",
                            version_consultada=version_consultada,
                            ultima_version_verificada=confirmadas[0]["version"] if confirmadas else None,
                            advertencia="Solo antecedentes históricos. No permiten confirmar el cierre vigente.")
            if not confirmadas or (para_calculo and pendientes):
                return _resultado("pendiente", **vigencia)
            bloque = None
            if observacion is not None:
                if not isinstance(observacion, str) or not observacion or len(observacion) > 120:
                    raise ValueError("Identificador de GRAIL inválido.")
                solicitud = re.fullmatch(r"([^#]+)#(b\d{1,8}|F[1-9]\d{0,2})", observacion)
                if solicitud:
                    observacion, bloque = solicitud[1], solicitud[2]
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
                                       consulta, modo, bloque, version_consultada, pendientes, para_calculo)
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


def _recuperar(ruta, filas, etiqueta, entidad, categoria, limite, obra, consulta, modo, bloque, version, pendientes, para_calculo=False):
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
    sin_hechos = False
    for f in filas:
        cat, oid, evento = f["categoria"], f["observacion"], f["evento"]
        if not consulta and categoria and cat != categoria:
            continue
        d = por_id.get(oid)
        if not d or por_categoria.get(cat) != oid or d["category"] != cat:
            return _resultado("inconsistente")
        if oid not in vinculadas:
            if entidad and not para_calculo:
                continue
            return _resultado("inconsistente")
        if obra is None:
            fuente = f"eventos:{evento}"
            esperado = f"DEMO-01 · Simulación. {f['tipo']}. {f['resumen']}"
        else:
            fuente = f"memoria_obra:{evento}"
            esperado = f"EVENTO_{obra}_{evento} · {f['resumen']}"
        # Las proyecciones anteriores conservan el resumen exacto y la huella local.
        sello = actas_grail.sello(f["huella"]) if obra is not None else ""
        if d["source"] != fuente or d["raw_content"].rstrip("\n") not in (esperado, esperado + sello):
            return _resultado("inconsistente")
        texto = esperado
        resumen = json.loads(f["resumen"])
        if para_calculo:
            # Una búsqueda top-k podría omitir un abono o una rectificación. Recorrer
            # todas las actas de la partida con huella cotejada contra el grafo.
            if f["tipo"] == "acta":
                local = json.loads(f["acta"])
                if (not sello or d["raw_content"].rstrip("\n") != esperado + sello
                        or actas_grail.huella(local["fragmentos"]) != f["huella"]):
                    return _resultado("inconsistente")
                for x in actas_grail.fragmentos(local, f["partida"], f["otros"], resumen["corte"]):
                    evidencias.append(dict(x, evento=evento, corte=resumen["corte"]))
            continue
        if obra is not None and f["tipo"] == "acta" and resumen.get("diferencias"):
            # Una diferencia histórica puede citar un valor retirado de otra acta.
            activas = [x for x in resumen["diferencias"] if x["anterior"] in ids_visibles]
            if len(activas) != len(resumen["diferencias"]):
                resumen["diferencias"] = activas
                texto = f"EVENTO_{obra}_{evento} · " + json.dumps(resumen)
        extractos = []
        if obra is not None and f["tipo"] == "acta":
            if f["acta"]:
                extractos = actas_grail.fragmentos(json.loads(f["acta"]), f["partida"], f["otros"], resumen["corte"])
                if f["version"] == version:
                    for x in extractos:
                        x.update(f["medida"])
            # El registro puede ser una medición tipada individual (indicador y
            # valor) o una colección de hechos. La fecha por sí sola no acredita nada.
            medicion = resumen.get("indicador") and resumen.get("valor") not in (None, "")
            if not resumen.get("hechos") and not medicion and not extractos:
                if (not categoria or cat == categoria) and (
                        not entidad or any(entidad in u["entity_ids"] for u in vinculadas[oid])):
                    sin_hechos = True
                continue
            if extractos:
                resumen["_extractos"] = extractos
        unidad = vinculadas[oid][0]
        relaciones = [r for r in unidad["relationship_ids"] if not entidad or entidad in r.split("|")[:2]]
        evidencia = dict(id=cat, categoria=cat, observacion=oid, version=f["version"],
                         fuente=fuente, tipo=f["tipo"], contenido=texto[:2000],
                         truncado=len(texto)>2000, unidad=unidad["id"], relaciones=relaciones[:12])
        if obra is not None and f["tipo"] == "acta":
            evidencia.update(evento=evento, fecha_hecho=resumen.get("corte"), conocido_en=f["fecha"].replace(" ","T")+"Z")
        # En la demo una búsqueda estructural también puede devolver varios
        # cierres de la misma fecha. La versión decide la vigencia de cada fila.
        if obra is None:
            evidencia["vigencia"] = "historica" if pendientes or f["version"] != version else "revision_actual"
        if consulta or bloque is not None or extractos:
            evidencia.update(obra=obra if obra is not None else "DEMO-01",
                             partida=f["partida"] or None, fecha_registro=f["fecha"],
                             vigencia="historica" if pendientes or f["version"] != version else "revision_actual")
        if bloque is not None or (extractos and not consulta and not resumen.get("hechos")):
            # La referencia es un localizador. El acceso se comprueba al
            # seleccionar los registros y de nuevo al terminar la lectura.
            evidencia["contenido"] = texto
            unidades = list(fragmentos_grail.dividir(evidencia, resumen))
            if bloque is not None:
                for i, unidad in enumerate(unidades):
                    if fragmentos_grail.localizador(unidad, i) == bloque:
                        return _resultado("verificada", [fragmentos_grail.presentar(evidencia, unidades, i, ampliar=True)])
                return _resultado("sin_resultados")
            evidencia = fragmentos_grail.presentar(evidencia, unidades, 0)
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
        evidencias.append(evidencia)
        if len(evidencias) >= limite:
            break
    if consulta:
        datos = indice_grail.recuperar(str(ruta), documentos_indice, consulta, modo, limite, preseleccion=True)
    else:
        datos = _resultado("verificada" if evidencias else "sin_resultados", evidencias)
    if sin_hechos and (not consulta or not documentos_indice):
        datos["sin_hechos"] = True
    return datos


def candidatos_demo(db, *, ensayo, version, entidad=None, categoria=None, limite=8, observacion=None,
                    consulta=None, modo="cascade", desde=0):
    """Solo uso interno. La demo puede intercalar originales antes de recortar la página."""
    _validar(ensayo, version, entidad, categoria, limite)
    paginas.validar(desde)
    return _consultar(db, lambda con: _demo(con, ensayo, version), f"ensayo-{ensayo}",
                      entidad.strip().upper() if entidad else None, categoria, desde + limite + 1,
                      observacion=observacion, consulta=consulta, modo=modo, version_consultada=version)


def buscar(db, *, limite=8, desde=0, **filtros):
    """DEMO-01. El servidor proporciona la ruta, el ensayo y la versión del turno."""
    datos = candidatos_demo(db, limite=limite, desde=desde, **filtros)
    return paginas.pagina(datos, limite, desde)


def buscar_obra(*, sid, obra, revision, cortes=None, vigilancia=None, actas_historicas=None, texto_partida=None, entidad=None, categoria=None, limite=8, observacion=None, consulta=None, modo="cascade", desde=0):
    """La sesión es interna. Acepta el código de partida o el nombre de entidad completo."""
    import gestion
    _validar(obra, revision, entidad, categoria, limite)
    paginas.validar(desde)
    if entidad:
        entidad = entidad.strip().upper()
        if not entidad.startswith(("OBRA_", "EVENTO_")):
            entidad = f"OBRA_{obra}_{entidad}"
    datos = _consultar(gestion.ruta_gestion(), lambda con: _cartera(con, sid, obra, revision, cortes, vigilancia, actas_historicas, texto_partida),
                       f"obra-{obra}", entidad, categoria, desde + limite + 1, obra, observacion, consulta, modo, version_consultada=revision)
    return paginas.pagina(datos, limite, desde)
