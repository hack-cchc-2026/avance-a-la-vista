"""Cruce de afirmaciones con hojas individuales de las herramientas del turno.

Solo analiza el respaldo de la salida. No clasifica preguntas, selecciona herramientas
ni genera conclusiones. Una referencia identifica una llamada y la ruta su dato.
"""

import json
import re
import unicodedata
from dataclasses import asdict, dataclass, replace

import alcance_obra
import avance_obra
import avance_corte
import parte_personal
import respaldo_contrato
import respaldo_laboratorio
import respaldo_bodega
import estado_pago
import cambios_contrato
import costos_partida
import despachos
import respaldo_pago
import retrabajo
import inventario
import respaldo_inventario


def normalizar(texto):
    return "".join(
        c for c in unicodedata.normalize("NFKD", str(texto).lower()) if not unicodedata.combining(c)
    )


CITAS = re.compile(r"\[E\d+\](?:[ \t,]*\[E\d+\])*")
FECHA = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_REVISION = re.compile(
    r"\brevisi[oó]n(?: (?:consultada|vigente|de la (?:ficha|obra)))?(?:[ \t]*:[ \t]*|[ \t]+)v?([0-9]+)\b"
    r"(?: (?:vigente|consultada))?",
    re.I,
)
# Aquí solo se examina el texto anterior a [En]. El marcador de herramienta
# ya se separó. Un folio de evento puede tener dos o más dígitos sin cero inicial.
_FOLIO_ACTA = re.compile(r"\b(?:[DE][0-9]{2,}|(?<=folio )[a-z]+[0-9]+)\b", re.I)
_NEGRITA = re.compile(r"\*\*([^*\n]+)\*\*")
NUMERO = re.compile(r"(?<!\w)[−-]?\$?\d+(?:[.,]\d+)*(?!\w)")
UNIDAD = re.compile(
    r"\s*(%|(?:clp|personas?|trabajadores?|operarios?|dias?|horas?|hh|m[23]?(?:/(?:jornada|hh))?|kg|ton|un|l|pernos?|puntos?)\b)"
)
PARTIDA = re.compile(r"\bP\d{3}\b", re.IGNORECASE)
ESTADO = re.compile(
    r"\b(aprobada?s?|aprobados?|aprobo|autorizad[ao]s?|autorizo|pendientes?|"
    r"propuest[oa]s?|ejecutad[oa]s?|ejecuto|verificad[oa]s?|verifico|rechazad[oa]s?|rechazo)\b"
)
INDICADOR = re.compile(
    r"\b(utilidad|costo|neto|avance|dotacion|personal|atraso|holgura|ahorro|"
    r"sobrecosto|alza|entrega|objetivo|presupuesto|variacion|refuerzo)\b"
)
REFUERZO_ADICIONAL = re.compile(r"\b(?:refuerzo adicional|adicional (?:del? )?refuerzo)\b")
BASE_REFUERZO = re.compile(
    r"\b(?:frente a|respecto (?:de|a)|contra|base(?: de)?) "
    r"(?:las? )?(?:dotacion (?:base )?de )?(\d+) (?:personas|trabajadores|operarios)\b"
)
OMITIR = {
    "version",
    "revision",
    "ensayo",
    "evento",
    "observacion",
    "id",
    "categoria",
    "ref",
    "unidad",
    "moneda",
    "relaciones",
    "unidad_plazo",
    "partida",
    "partida_id",
    "codigo",
    "filas_csv",
    "origen",
    "procedencia",
    "recurso",
    "examinados",
    "siguiente",
    "truncamiento",
    "sin_hechos",
    "pendientes",
    "ultima_version_verificada",
    "version_consultada",
}


def estado(palabra):
    for raiz, nombre in (
        ("aprob", "aprobada"),
        ("autoriz", "aprobada"),
        ("propuest", "propuesta"),
        ("ejecut", "ejecutada"),
        ("verific", "verificada"),
        ("rechaz", "rechazada"),
    ):
        if palabra.startswith(raiz):
            return nombre
    return "pendiente"


def unidad(u):
    u = normalizar(u).strip()
    # El plan admite lenguaje natural. Comparar la moneda y su denominador.
    if tarifa := re.fullmatch(r"clp(?:\s*/\s*| por (?:cada )?)([a-z]+[23]?)", u):
        return "clp/" + tarifa[1]
    if u.startswith(("persona", "trabajador", "operario")):
        return "personas"
    return {"dia": "dias", "hora": "horas", "perno": "pernos", "puntos": "punto"}.get(u, u)


def medida(campo, explicita):
    if campo == "tarifa_diaria_clp":
        return "clp/dia"
    if campo in ("dotacion", "personal", "personas", "base_personas", "trabajadores", "dotacion_plan"):
        return "personas"
    if campo == "costo_dia_atraso_clp":
        return "clp/dia"
    if campo.endswith("_clp") or campo in (
        "costo",
        "utilidad",
        "ahorro_extension",
        "neto",
        "refuerzo",
        "refuerzo_adicional",
        "sobrecosto",
        "extension",
        "materiales_pendientes",
        "presupuesto",
        "utilidad_base_sin_alza",
        "costo_base_sin_alza",
    ):
        return "clp"
    if campo.endswith("_pct") or campo == "margen":
        return "%"
    if "dias" in campo or campo in ("atraso", "holgura", "duracion"):
        return "dias"
    return unidad(explicita) if explicita else ""


@dataclass(frozen=True)
class Hecho:
    ruta: str
    partida: str
    indicador: str
    valor: str
    unidad: str
    corte: str
    estado: str
    historico: bool
    orden: str = ""
    recurso: str = ""
    material: str = ""
    relacion: str = ""
    folio: str = ""


def extraer(dato, ruta="", partida="", corte="", u="", historico=False, campo="", situacion=""):
    if isinstance(dato, list):
        for i, fila in enumerate(dato):
            yield from extraer(fila, f"{ruta}/{i}", partida, corte, u, historico, campo, situacion)
        return
    if isinstance(dato, dict):
        if dato.get("tipo") == "parte_personal":
            yield Hecho(f"{ruta}/horas_turno", dato["partida"], "horas_turno", str(dato["horas_turno"]),
                        "horas", dato["corte"], "constatado", dato["vigencia"] == "historica",
                        orden=dato["equipo"], folio=dato["fuentes"]["parte"]["folio"])
            return
        if dato.get("tipo") == "avance_corte":
            historico = dato["vigencia"] == "historica"
            folio = dato["fuentes"]["control"]["folio"]
            for clave, indicador, u in (("corte", "corte", ""), ("valor", "validado", unidad(dato["unidad"]))):
                yield Hecho(f"{ruta}/{clave}", dato["partida"], indicador, str(dato[clave]), u,
                            dato["corte"], "validado", historico, folio=folio)
            return
        if dato.get("tipo") == "cambios_contrato":
            if dato.get("estado") == "conciliado":
                for indicador in cambios_contrato.INDICADORES:
                    yield Hecho(f"{ruta}/{indicador}", dato["partida"], indicador, str(dato[indicador]),
                                "clp", cambios_contrato.corte(dato, indicador), "conciliado", False)
                for cambio, importe in dato["regularizar_clp"].items():
                    yield Hecho(f"{ruta}/regularizar_clp/{cambio}", dato["partida"], "descubierto_clp",
                                str(importe), "clp", dato["corte"], "conciliado", False, orden=cambio.upper())
                for cambio, importe in dato.get(cambios_contrato.EJECUTADO, {}).items():
                    origen = dato["fuentes"]["ejecucion:" + cambio]
                    yield Hecho(f"{ruta}/{cambios_contrato.EJECUTADO}/{cambio}", dato["partida"],
                                cambios_contrato.EJECUTADO, str(importe), "clp", dato["corte"],
                                "ejecutada", False, orden=cambio.upper(), folio=origen["folio"])
                for cambio, folio in dato.get("sin_orden_firmada", {}).items():
                    yield Hecho(f"{ruta}/sin_orden_firmada/{cambio}", dato["partida"], "sin_orden_firmada",
                                folio, "", dato["corte"], "sin_firma", False, orden=cambio.upper(),
                                relacion="sin_orden_firmada", folio=folio)
                for codigo, orden in dato.get("ordenes", {}).items():
                    origen = dato["fuentes"]["orden:" + codigo]
                    yield Hecho(f"{ruta}/ordenes/{codigo}/ingreso_clp", dato["partida"], "ingreso_orden_clp",
                                str(orden["ingreso_clp"]), "clp", dato["corte"], "conciliado", False,
                                orden=codigo.upper(), folio=origen["folio"])
                for campo in ("adicional_a", "sustituye"):
                    for codigo, valor in dato.get(campo, {}).items():
                        origen = dato["fuentes"][campo + ":" + codigo]
                        vinculo = valor if isinstance(valor, str) else " ".join(valor)
                        yield Hecho(f"{ruta}/{campo}/{codigo}", dato["partida"], campo, vinculo, "",
                                    dato["corte"], "vigente", False, orden=codigo.upper(),
                                    relacion=campo, folio=origen["folio"])
                if dato.get("requisito_ingreso"):
                    yield Hecho(ruta + "/requisito_ingreso", dato["partida"], "requisito_ingreso",
                                dato["requisito_ingreso"], "", dato["corte"], "vigente", False,
                                relacion="requisito_ingreso", folio=dato["fuentes"]["requisito_ingreso"]["folio"])
            return
        if dato.get("tipo") == "conciliacion_inventario":
            if dato.get("estado") == "conciliado":
                if dato.get("control_baja"):
                    fuente = dato["fuentes"]["criterio"]
                    yield Hecho(ruta + "/control_baja", dato["partida"], "control_baja", dato["control_baja"],
                                "", fuente["corte"], "vigente", False, relacion="control_baja", folio=fuente["folio"])
                for indicador in inventario.INDICADORES:
                    if indicador not in dato:
                        continue
                    origenes = inventario.origenes(dato, indicador)
                    fuente = max(origenes, key=lambda f: (f["corte"], f["evento"]))
                    yield Hecho(f"{ruta}/{indicador}", dato["partida"], indicador, str(dato[indicador]),
                                medida(indicador, dato["unidad"]), fuente["corte"], "conciliado", False,
                                folio=fuente["folio"])
            return
        if dato.get("tipo") == "despachos":
            if dato.get("estado") == "conciliado":
                for indicador, rol in despachos.INDICADORES.items():
                    if indicador in dato:
                        fuente = dato["fuentes"].get(rol, {})
                        u = "entregas" if indicador.startswith("entregas_") else medida(indicador, "")
                        yield Hecho(f"{ruta}/{indicador}", dato["partida"], indicador, str(dato[indicador]),
                                    u, dato["corte"], "conciliado", False,
                                    orden=dato["orden"], folio=fuente.get("folio", ""))
                for indicador, origenes in despachos.CONDICIONES.items():
                    if indicador in dato:
                        yield Hecho(f"{ruta}/{indicador}", dato["partida"], indicador, str(dato[indicador]),
                                    "", dato["corte"], "condicional", False, relacion=indicador,
                                    orden=dato["orden"], folio=dato["fuentes"][origenes[0]]["folio"])
            return
        if dato.get("tipo") == "retrabajo":
            for indicador, rol in retrabajo.INDICADORES.items():
                if not retrabajo.acreditado(dato, indicador):
                    continue
                fuente = dato["fuentes"][rol]
                if indicador == "costo_por_conciliar":
                    yield Hecho(f"{ruta}/{indicador}", dato["partida"], indicador, dato[indicador],
                                "", fuente["corte"], "vigente", False, relacion=indicador, folio=fuente["folio"])
                    continue
                u = "clp/" + unidad(dato["unidad"]) if indicador == "tarifa_clp" else medida(indicador, dato["unidad"])
                yield Hecho(f"{ruta}/{indicador}", dato["partida"], indicador, str(dato[indicador]),
                            u, dato["corte"], "conciliado", False,
                            folio=fuente["folio"])
            return
        if dato.get("tipo") == "conciliacion_pago":
            if dato.get("estado") == "conciliado":
                if 0 < dato["pagado_clp"] < dato["aceptado_clp"]:
                    yield Hecho(ruta + "/pagado_clp", dato["partida"], "pago_parcial", "parcial",
                                "", dato["corte"], "conciliado", False, orden=dato["solicitud"],
                                relacion="pago_parcial", folio=dato["fuentes"]["abono"]["folio"])
                if dato.get("sin_transferencia"):
                    origen = dato["fuentes"]["sin_transferencia"]
                    yield Hecho(ruta + "/sin_transferencia", dato["partida"], "sin_transferencia",
                                "sin_transferencia", "", origen["corte"], "vigente", False,
                                orden=dato["solicitud"], relacion="sin_transferencia", folio=origen["folio"])
                for indicador, rol in estado_pago.INDICADORES.items():
                    fuente = dato["fuentes"][rol]
                    u = "clp/" + unidad(dato["unidad"]) if indicador == "precio_unitario_clp" else medida(indicador, dato["unidad"])
                    yield Hecho(f"{ruta}/{indicador}", dato["partida"], indicador, str(dato[indicador]),
                                u, dato["corte"], "conciliado", False,
                                orden=dato["solicitud"], folio=fuente["folio"])
            return
        ubicacion = dato.get("ubicacion") or dato.get("contexto")
        if isinstance(ubicacion, dict):
            corte = ubicacion.get("corte") or corte
            partida = ubicacion.get("partida") or partida
            u = ubicacion.get("unidad") or u
        fuente = dato.get("fuente")
        if isinstance(fuente, dict):
            corte = fuente.get("corte") or corte
            partida = fuente.get("partida") or partida
        partida = str(dato.get("partida") or dato.get("partida_id") or dato.get("codigo") or partida)
        corte = str(dato.get("corte") or dato.get("fecha") or corte)
        if "observacion" not in dato:
            u = dato.get("unidad", u)
        historico = historico or dato.get("vigencia") == "historica" or dato.get("tipo") == "Línea base"
        if "estado" in dato and "evidencias" not in dato and isinstance(dato["estado"], str):
            situacion = dato["estado"]
        acta = dato.get("tipo") == "acta" and str(fuente).startswith("memoria_obra:")
        if acta:
            if cantidad := avance_obra.en_taller(dato):
                yield Hecho(ruta + "/contenido", partida, "en_taller", str(cantidad), "punto",
                            dato["fecha_hecho"], "vigente", False, relacion="en_taller", folio=dato["folio"])
            if cambio := cambios_contrato.bitacora_sin_orden(dato):
                yield Hecho(ruta + "/contenido", partida, "sin_orden_firmada", dato["folio"], "",
                            dato["fecha_hecho"], "sin_firma", False, orden=cambio,
                            relacion="sin_orden_firmada", folio=dato["folio"])
            if muestras := respaldo_laboratorio.extraer(dato):
                cantidad, lote = muestras
                yield Hecho(ruta + "/contenido", partida, "muestras_ensayadas", cantidad, "muestras",
                            dato["fecha_hecho"], "vigente", False, orden=lote, folio=dato["folio"])
            if lote := respaldo_laboratorio.sin_muestras(dato):
                yield Hecho(ruta + "/contenido", partida, "lote_sin_muestras", lote, "",
                            dato["fecha_hecho"], "vigente", False, orden=lote, folio=dato["folio"],
                            relacion="lote_sin_muestras")
            if (dato.get("estado") == "vigente" and not dato.get("truncado") and dato.get("fragmento")
                    and isinstance(ubicacion, dict) and ubicacion.get("ref") == dato["fragmento"]
                    and dato.get("folio") and ubicacion.get("folio") == dato["folio"]):
                for codigo in dict.fromkeys(alcance_obra.NC.findall(dato.get("contenido") or "")):
                    yield Hecho(ruta + "/contenido", partida, "registro_documental", codigo.upper(), "",
                                corte, situacion, historico, orden=codigo.upper(), folio=dato["folio"])
            if importe := respaldo_contrato.extraer(dato):
                codigo, valor = importe
                yield Hecho(ruta + "/contenido", partida, "subcontrato_clp", valor, "clp",
                            dato["fecha_hecho"], "vigente", False, orden=codigo, folio=dato["folio"])
            if orden := cambios_contrato.orden_documental(dato):
                codigo, valor = orden
                yield Hecho(ruta + "/contenido", partida, "reconocido_clp", str(valor), "clp",
                            dato["fecha_hecho"], "vigente", False, orden=codigo, folio=dato["folio"])
                yield Hecho(ruta + "/fecha_hecho", partida, "corte", dato["fecha_hecho"], "",
                            dato["fecha_hecho"], "vigente", False, orden=codigo, folio=dato["folio"])
            for indicador, valor, medida_acta in avance_obra.desde_grail(dato):
                yield Hecho(ruta + "/contenido", partida, indicador, str(valor), unidad(medida_acta),
                            dato["fecha_hecho"], situacion, historico, folio=dato.get("folio", ""))
        for k, v in dato.items():
            if k in OMITIR or (k == "estado" and "evidencias" in dato) or (acta and k in ("ubicacion", "vecinos")):
                continue
            clave = k.replace("~", "~0").replace("/", "~1")
            entidad = (
                k if re.fullmatch(r"[A-Z][A-Z0-9_-]{1,19}", k) and not re.fullmatch(r"F\d+", k) else partida
            )
            nombre = str(dato.get("campo") or dato.get("indicador") or campo) if k == "valor" else k
            if acta and k == "contenido" and dato.get("fragmento"):
                # Una cita literal puede contener JSON. No tomarlo por un resumen del servidor.
                nombre = "texto_acta"
            for hoja in extraer(v, ruta + "/" + clave, entidad, corte, u, historico, nombre, situacion):
                if (
                    re.fullmatch(r"/recursos/\d+", ruta)
                    and dato.get("conciliado") is True
                    and dato.get("recurso")
                    and dato.get("nombre")
                    and k in respaldo_bodega.MEDIDAS
                ):
                    hoja = replace(
                        hoja, recurso=str(dato["recurso"]), material=normalizar(dato["nombre"]), estado=""
                    )
                if acta and dato.get("folio"):
                    hoja = replace(hoja, folio=dato["folio"])
                elif k == "valor" and isinstance(fuente, dict) and fuente.get("folio"):
                    hoja = replace(hoja, folio=fuente["folio"])
                orden = dato.get("orden") or dato.get("oc")
                yield (
                    replace(hoja, orden=orden.upper()) if isinstance(orden, str) and not hoja.orden else hoja
                )
        return
    if dato is None or isinstance(dato, bool):
        return
    campo = normalizar(campo).replace(" ", "_")
    texto = str(dato)
    if campo == "contenido" and "{" in texto:
        # El formato de GRAIL incluye un prefijo de procedencia y uno o varios registros.
        resto = texto[texto.index("{") :]
        while resto:
            try:
                objeto, fin = json.JSONDecoder().raw_decode(resto)
            except (ValueError, RecursionError):
                break
            if isinstance(objeto, dict):
                yield from extraer(
                    objeto, ruta + "/@" + str(len(texto) - len(resto)), partida, corte, u, historico
                )
            resto = resto[fin:].lstrip()
        return
    if type(dato) in (float, int) or NUMERO.fullmatch(texto):
        yield Hecho(ruta, partida, campo, texto, medida(campo, u), corte, situacion, historico)
        return
    if FECHA.fullmatch(texto):
        yield Hecho(ruta, partida, campo, texto, "", corte, situacion, historico)
        return
    if campo in (
        "fuente",
        "tipo",
        "nombre",
        "modelo",
        "vigencia",
        "clave",
        "etiqueta",
        "orden",
        "oc",
        "indicador",
    ):
        return
    for linea in re.split(r"[;\n]|(?<=\.)\s+", texto):
        ids = PARTIDA.findall(linea)
        p = ids[0].upper() if len(set(ids)) == 1 else partida
        linea = normalizar(linea)
        fechas = FECHA.findall(linea)
        fecha = fechas[0] if len(fechas) == 1 else corte
        for f in fechas:
            indicador = "entrega" if re.search(r"\b(entrega|recepcion)\b", linea) else campo
            yield Hecho(ruta, p, indicador, f, "", fecha, situacion, historico)
        limpia = FECHA.sub(" ", linea)
        if campo == "texto_acta":
            for patron in (alcance_obra.NC, alcance_obra.PARTIDA_W, alcance_obra.SC):
                limpia = patron.sub(" ", limpia)
        for m in NUMERO.finditer(limpia):
            if limpia[: m.start()].endswith("#"):
                continue
            sufijo = UNIDAD.match(limpia, m.end())
            etiqueta = list(INDICADOR.finditer(limpia[: m.start()]))
            indicador = etiqueta[-1][1] if etiqueta else campo
            yield Hecho(
                ruta,
                p,
                indicador,
                m[0],
                unidad(sufijo[1]) if sufijo else medida(indicador, u),
                fecha,
                situacion,
                historico,
            )
        for m in ESTADO.finditer(linea):
            if not negado(linea[: m.start()]):
                yield Hecho(ruta, p, campo, m[0], "", fecha, estado(m[0]), historico)


def negado(antes):
    return bool(re.search(r"\b(?:no|sin|no esta|no fue|no se|no se ha|aun no|por)\s*$", antes))


def indicador_compatible(nombre, campo):
    if not nombre:
        return True
    if nombre in ("personal", "dotacion"):
        return medida(campo, "") == "personas"
    if nombre == "subcontrato_clp" or nombre in costos_partida.ALIAS.values():
        return campo == nombre
    if nombre in ("refuerzo", "refuerzo_adicional", "utilidad", "neto"):
        return campo in (nombre, nombre + "_clp")
    if nombre == "extension":
        return campo in ("extension", "extension_clp", "costo_extension")
    if nombre == "costo":
        return campo.startswith(("costo", "ac_clp", "etc_clp"))
    return nombre in campo.split("_")


def comprobar_multas(frase):
    """La tarifa del cierre no permite afirmar penalizaciones contractuales."""
    sin_exclusiones = re.sub(
        r"\b(?:sin(?: incluir| considerar| contar)?|no (?:incluyen?|contemplan?|consideran?|es una)|"
        r"excluyen?) (?:las )?multas?\b", "", frase)
    if re.search(r"\bmultas?\b", sin_exclusiones):
        raise ValueError("La tarifa de extensión no acredita multas. Indica que las excluye.")


def importe_diario(prefijo, resto):
    return (re.search(r"\b(?:diari[oa]s?|(?:por (?:cada )?|cada )dia)\b", prefijo)
            or re.match(r"[ *]*(?:clp[ *]*)?(?:diari[oa]s?|(?:/|por (?:cada )?|al ) *dia)\b", resto))


def separar(bloque, codigos):
    """Una atribución ambigua requiere reformulación, no una elección por proximidad."""
    for linea in re.split(r"[;\n]|(?<=\.)\s+", bloque):
        if not linea.strip():
            continue

        def entidades(s):
            return {
                m[0].upper()
                for m in re.finditer(r"\b[A-Za-z][A-Za-z0-9_-]*\b", s)
                if m[0].upper() in codigos or PARTIDA.fullmatch(m[0])
            }

        multiples = len(entidades(linea)) > 1 or len(FECHA.findall(linea)) > 1
        partes = re.split(r"\s+(?:y|e|pero|mientras que|frente a)\s+|,\s+", linea) if multiples else [linea]
        for parte in partes:
            ids = entidades(parte)
            if len(ids) > 1 and (NUMERO.search(parte) or ESTADO.search(normalizar(parte))):
                raise ValueError("Separa cada partida y sus valores con su propia referencia.")
            yield parte, next(iter(ids), "")


def referencias_documentales(normal, entidad, disponibles, vincular):
    # Una fecha puede figurar en varias actas. Si se indica el folio, incluso
    # la fecha y las unidades tienen que proceder de ese mismo documento.
    folios = {h.folio.upper() for _, h in disponibles if h.folio and h.ruta.startswith("/evidencias/")}
    citados = {f for f in folios if re.search(r"(?<![\w-])" + re.escape(f) + r"(?![\w-])", normal, re.I)}
    if citados:
        disponibles = [(k, h) for k, h in disponibles if h.folio.upper() in citados]
    # Los sufijos de códigos no son cantidades. Acreditar el vínculo
    # con la fila documental antes de comprobar cualquier medición.
    registros = {c.upper() for c in alcance_obra.NC.findall(normal)}
    partidas = {c.upper() for c in alcance_obra.PARTIDA_W.findall(normal)}
    if partidas:
        if len(partidas) != 1 or not any(h.partida.upper() in partidas for _, h in disponibles):
            raise ValueError("Comprueba la partida y su fuente antes de citarla.")
        normal = alcance_obra.PARTIDA_W.sub(" ", normal)
    if registros:
        folios = {c.upper() for c in re.findall(r"\bd\d+\b", normal)}
        opciones = [(k, h) for k, h in disponibles if h.indicador == "registro_documental"
                    and registros == {h.orden} and (not entidad or entidad == h.partida.upper())
                    and (not folios or folios == {h.folio.upper()})]
        vincular(opciones, "registro de no conformidad, partida y folio")
        filas = {(k, h.ruta.rsplit("/", 1)[0]) for k, h in opciones}
        disponibles = [(k, h) for k, h in disponibles if (k, h.ruta.rsplit("/", 1)[0]) in filas]
        normal = alcance_obra.NC.sub(" ", normal)
    return normal, disponibles


def _texto_con_revision(texto, revision):
    """Contrastar la revisión con esta fuente, sin convertirla en cantidad ni importe."""

    def comprobar(m):
        if type(revision) is not int or m[1] != str(revision):
            raise ValueError("La revisión debe coincidir con la de la fuente citada.")
        if not re.match(r"[ \t]*(?:$|\n|[.:;,](?!\d)|[)·]|al (?=\d{4}-\d{2}-\d{2}\b)|"
                        r"(?:de la (?:obra|partida)|del (?:acta|corte))\b)",
                        texto[m.end():], re.I):
            raise ValueError("Separa la revisión de la cifra y de su unidad.")
        return "revision"

    return _REVISION.sub(comprobar, texto)


def _actas_del_bloque(bloque, datos, disponibles):
    """Una página puede mezclar folios y versiones. Restringir antes de cotejar las cifras."""
    filas = datos.get("evidencias", [])
    if not any(f.get("fragmento") and f.get("tipo") == "acta" for f in filas):
        return bloque, disponibles
    folios = {s.upper() for s in _FOLIO_ACTA.findall(bloque)}
    if not folios and not _REVISION.search(bloque):
        return bloque, disponibles
    if datos.get("filtrado") or datos.get("estado") not in ("verificada", "parcial"):
        raise ValueError("Revisa la disponibilidad del acta antes de citarla.")
    candidatas = {}
    for i, f in enumerate(filas):
        u = f.get("ubicacion") or {}
        if (f.get("tipo") != "acta" or not f.get("fragmento") or f.get("truncado")
                or not str(f.get("fuente", "")).startswith("memoria_obra:") or not f.get("contenido")
                or not f.get("folio") or (folios and f["folio"].upper() not in folios)
                or f.get("estado") != "vigente" or f.get("vigencia") == "historica"
                or u.get("restringida") or u.get("ref") != f["fragmento"] or u.get("folio") != f["folio"]
                or not f.get("fecha_hecho") or u.get("corte") != f["fecha_hecho"]):
            continue
        candidatas[str(i)] = f
    if not candidatas or folios - {f["folio"].upper() for f in candidatas.values()}:
        raise ValueError("Cita el folio del fragmento vigente y autorizado de esta búsqueda.")
    if _REVISION.search(bloque):
        versiones = {f.get("version") for f in candidatas.values()}
        if len(versiones) != 1:
            raise ValueError("Separa las revisiones y precisa el folio del acta.")
        bloque = _texto_con_revision(bloque, versiones.pop())
    disponibles = [(k, h) for k, h in disponibles
                   if (m := re.match(r"^/evidencias/(\d+)/", h.ruta)) and m[1] in candidatas]
    return bloque, disponibles


def comprobar_disponibilidad(bloque, fuentes):
    """Una oferta o una simulación no confirma la dotación en terreno."""
    if not any(f.get("codigo") == "S05" or "tiene_cotizacion" in f["datos"]
               or "disponibilidad_respaldada" in f["datos"]
               or f.get("codigo") == "C01" and "condiciones_pendientes" in f["datos"]
               for f in fuentes):
        return
    limpio = normalizar(_NEGRITA.sub(r"\1", bloque))
    for frase in re.split(r"[.;\n]|\b(?:pero|aunque|sin embargo)\b", limpio):
        afirmacion = re.search(
            r"\b(?:disponibilidad (?:real|confirmada|acreditada)|"
            r"(?:personas|cuadrilla|personal|trabajadores|dotacion|frentes)(?: de \d+(?: personas)?)? "
            r"(?:(?:estan?|quedan?|ya estan?) )?(?:disponibles?|confirmad[oa]s?)|"
            r"(?:disponemos de|hay disponibilidad|(?:se )?(?:confirma|acredita|registra) la disponibilidad)|"
            r"(?:confirma|confirmo|hay disponibles?) (?:las? )?\d+ (?:personas|trabajadores))\b", frase)
        if not afirmacion:
            continue
        if re.search(r"\b(?:no|sin|falta|pendiente|por confirmar)\b", frase[:afirmacion.start()].split(",")[-1]):
            continue
        if re.match(r"\s*:?\s*(?:no (?:esta |se |hay )?|pendiente\b|por confirmar\b|sin verificar\b)", frase[afirmacion.end():]):
            continue
        personas = {int(n) for n in re.findall(r"\b(\d+) (?:personas|trabajadores)\b", frase)}
        personas.update(map(int, re.findall(r"\b(?:cuadrilla|dotacion) de (\d+)\b", frase)))
        if not any(f.get("codigo") == "R04" and f["datos"].get("disponibilidad_respaldada") is True
                   and (not personas or personas == {f["datos"]["personas"]}) for f in fuentes):
            raise ValueError("La cotización no acredita disponibilidad. Cita la confirmación de Terreno o indica que falta.")


def asociar(texto, evidencias, cifras):
    """Devuelve por cita las rutas de hechos que sustentan el texto precedente."""
    hechos = {k: list(extraer(v["datos"], partida=v.get("partida", ""))) for k, v in evidencias.items()}
    # En una página de GRAIL, dos eventos del mismo día pueden representar
    # cierres distintos. Las actas y la línea base tienen sus propias reglas.
    eventos = {(k, str(i)): fila["fuente"] for k, v in evidencias.items() if v.get("codigo") == "GRAIL"
               for i, fila in enumerate(v["datos"].get("evidencias", []))
               if str(fila.get("fuente", "")).startswith("eventos:")}
    pagos = {k for k, v in evidencias.items() if v.get("codigo") == "EP"}
    inventarios = {k for k, v in evidencias.items() if v.get("codigo") == "INV"}
    if pagos or inventarios:
        limpio = normalizar(_NEGRITA.sub(r"\1", texto))
    if inventarios:
        respaldo_inventario.verificar_decision(limpio)
    if pagos:
        respaldo_pago.verificar_decision(limpio)
    vinculados = {}
    obra_propia = any(
        "mediciones" in v["datos"]
        or (isinstance(v["datos"].get("fuente"), dict) and "obra" in v["datos"]["fuente"])
        or any(isinstance(f, dict) and str(f.get("fuente", "")).startswith("memoria_obra:")
               for f in v["datos"].get("evidencias", []))
        or v.get("codigo") == "MEM"
        for v in evidencias.values()
    )
    codigos = {h.partida.upper() for lista in hechos.values() for h in lista if h.partida}
    anterior = 0
    bodega = {
        k
        for k, v in evidencias.items()
        if v.get("codigo") == "B03" or ("codigo" not in v and v["datos"].get("rol") == "Bodega")
    }
    recursos = {
        normalizar(f["nombre"])
        for k in bodega
        for f in evidencias[k]["datos"].get("recursos", [])
        if f.get("nombre")
    }
    for numero, grupo in enumerate(CITAS.finditer(texto), 1):
        bloque = texto[anterior : grupo.start()]
        anterior = grupo.end()
        refs = re.findall(r"\[E(\d+)\]", grupo[0])
        comprobar_disponibilidad(bloque, [evidencias[k] for k in refs])
        disponibles = [(k, h) for k in dict.fromkeys(refs) for h in hechos[k]]
        if len(refs) == 1:
            evidencia = evidencias[refs[0]]
            codigo, datos = evidencia.get("codigo"), evidencia["datos"]
            if codigo == "RANK" and re.search(r"\bcorte\s*[:#]?\s*\d", FECHA.sub(" ", bloque), re.I):
                raise ValueError("Cita el corte del ranking con su fecha ISO o su revisión, sin usar el total de partidas.")
            if codigo in ("EP", "INV", "CC", "DS", "RT", "R04", "GRAIL", "RANK"):
                bloque = _NEGRITA.sub(r"\1", bloque)
                if codigo == "GRAIL":
                    bloque, disponibles = _actas_del_bloque(bloque, datos, disponibles)
                else:
                    fuente = datos.get("fuente")
                    revision = fuente.get("revision") if isinstance(fuente, dict) else None
                    bloque = _texto_con_revision(bloque, revision)

        def vincular(opciones, detalle, cita=grupo[0], segmento=numero):
            if not opciones:
                raise ValueError(
                    "Sin respaldo individual para "
                    + detalle[:70]
                    + " en "
                    + cita.strip()[:80]
                    + ". Revisa partida, indicador, unidad, corte y estado. "
                    "Omite la afirmación de esa cita si no puedes verificarla. Conserva los datos "
                    "de otras simulaciones con sus propias referencias."
                )
            k, h = opciones[0]
            registro = {a: b for a, b in asdict(h).items() if b}
            registro["segmento"] = segmento
            fila = vinculados.setdefault(k, [])
            if registro not in fila:
                fila.append(registro)

        if len(refs) == 1 and evidencias[refs[0]].get("codigo") in ("CC", "EP", "RT", "DS"):
            partida = evidencias[refs[0]]["datos"].get("partida", "").upper()
            if set(re.findall(r"(?i:partida)\s+([A-Z][A-Z0-9-]+)\b", bloque)) - {partida}:
                raise ValueError("La partida indicada no corresponde a la conciliación.")
        if len(refs) == 1 and evidencias[refs[0]].get("codigo") == "GRAIL":
            # Antes de buscar cantidades, resolver el identificador en el
            # encabezado y el alcance de la misma bitácora de Terreno.
            cambio = cambios_contrato.limite_pago(normalizar(bloque), NUMERO, FECHA)
            if cambio:
                folios = {s.upper() for s in _FOLIO_ACTA.findall(bloque)}
                partidas = set(re.findall(r"(?i:partida)\s+([A-Z][A-Z0-9-]+)\b", bloque))
                compatibles = [(k, h) for k, h in disponibles if h.indicador == "sin_orden_firmada"
                               and h.orden == cambio.upper() and folios == {h.folio.upper()}
                               and not partidas - {h.partida.upper()} and not set(FECHA.findall(bloque)) - {h.corte}]
                if datos.get("filtrado") or datos.get("estado") != "verificada" or len(compatibles) != 1:
                    raise ValueError("Cita la bitácora vigente por cambio y folio, con su propia referencia.")
                vincular(compatibles, "orden de cambio")
                continue
        if any(evidencias[k].get("codigo") == "CC" for k in refs):
            if len(refs) != 1:
                raise ValueError("Cita la conciliación contractual por separado.")
            datos = evidencias[refs[0]]["datos"]
            ruta = cambios_contrato.ruta_citada(normalizar(bloque), datos, NUMERO, FECHA)
            folios = {s.upper() for s in _FOLIO_ACTA.findall(bloque)}
            if ruta:
                opciones = [(k, h) for k, h in disponibles if h.ruta == ruta]
                if folios:
                    origenes = cambios_contrato.fuentes_citadas(datos, [asdict(h) for _, h in opciones])
                    if folios - {f["folio"].upper() for f in origenes}:
                        raise ValueError("El folio no respalda ese concepto del cambio.")
                vincular(opciones, ruta)
            elif folios:
                raise ValueError("Enlaza el folio con el hecho contractual que respalda.")
            continue
        if any(evidencias[k].get("codigo") == "DS" for k in refs):
            if len(refs) != 1:
                raise ValueError("Cita cada comparación de despachos por separado.")
            datos = evidencias[refs[0]]["datos"]
            campos = list(despachos.validar(bloque, datos))
            folios = {s.upper() for s in _FOLIO_ACTA.findall(bloque)}
            if folios:
                origenes = despachos.fuentes_citadas(datos, [{"indicador": c} for c in campos])
                if folios - {f["folio"].upper() for f in origenes}:
                    raise ValueError("El folio citado no corresponde a la condición o alternativa de despacho.")
            for campo in campos:
                vincular([(k, h) for k, h in disponibles if h.indicador == campo], campo)
            continue
        if (pagos | inventarios).intersection(refs):
            if len(refs) != 1:
                raise ValueError("Cita la conciliación por separado.")
            datos = evidencias[refs[0]]["datos"]
            respaldo = respaldo_inventario if refs[0] in inventarios else respaldo_pago
            for campo in respaldo.indicadores(normalizar(bloque), datos, NUMERO, FECHA):
                vincular([(k, h) for k, h in disponibles if h.indicador == campo], campo)
            continue
        if any(evidencias[k].get("codigo") == "RT" for k in refs):
            if len(refs) != 1:
                raise ValueError("Cita la conciliación de retrabajo por separado.")
            datos = evidencias[refs[0]]["datos"]
            for campo in retrabajo.indicadores(normalizar(bloque), datos, NUMERO, FECHA):
                vincular([(k, h) for k, h in disponibles if h.indicador == campo], campo)
            continue
        if any(evidencias[k].get("codigo") == "PP" for k in refs):
            if len(refs) != 1:
                raise ValueError("Cita cada parte semanal por separado.")
            parte_personal.verificar(_NEGRITA.sub(r"\1", bloque), evidencias[refs[0]]["datos"])
            vincular(disponibles, "equipo y horas del parte")
            continue
        if len(refs) == 1 and evidencias[refs[0]].get("codigo") == "AC":
            # El sufijo numérico del folio verificado no es una segunda medición.
            for folio in {h.folio for _, h in disponibles if re.fullmatch(r"[A-Z]+-\d+", h.folio, re.I)}:
                bloque = re.sub(r"(?<![\w-])" + re.escape(folio) + r"(?![\w-])", " ", bloque, flags=re.I)
        costos = {k for k in refs if evidencias[k].get("codigo") == "RANK"
                  or (evidencias[k].get("codigo") == "T06" and "ac_clp" in evidencias[k]["datos"])}
        cita_bodega = bool(bodega.intersection(refs))
        frases = (
            (parte, entidad)
            for frase, entidad in separar(bloque, codigos)
            for parte in respaldo_bodega.separar(normalizar(frase), recursos)
        )
        for normal, entidad in frases:
            subcontrato = respaldo_contrato.menciona(normal)
            original = normal
            normal = alcance_obra.SC.sub(" ", normal)
            fuentes = disponibles
            if obra_propia:
                normal, fuentes = referencias_documentales(normal, entidad, disponibles, vincular)
            ordenes_acta = []
            if titular := re.search(r"\bOC-\d+\b", normal.upper()):
                ordenes_acta = [(k, h) for k, h in fuentes if h.indicador == "reconocido_clp"
                                and h.orden == titular[0] and re.fullmatch(r"/evidencias/\d+/contenido", h.ruta)]
                if len(ordenes_acta) == 1:
                    k, h = ordenes_acta[0]
                    fila = evidencias[k]["datos"]["evidencias"][int(h.ruta.split("/")[2])]
                    normal = cambios_contrato.separar_codigos(normal, fila, h.orden)
            ordenes = set(re.findall(r"\bOC-\d+\b", normal.upper()))
            if len(ordenes) > 1:
                raise ValueError("Cita cada orden en una frase distinta con su propio folio. "
                                 "Para una relación entre órdenes describe el alcance de cada una por separado.")
            if ordenes and not any(h.orden in ordenes for _, h in fuentes):
                raise ValueError("La orden no está respaldada por la cita.")
            normal = re.sub(r"\boc-\d+\b", " ", normal)
            vigencia = re.search(r"\b(hoy|vigente|actualmente|actual)\b", normal)
            anterior_explicito = bool(re.search(
                r"\b(?:cierre|revision|version) (?:anterior|previo|previa|original|inicial|historico|historica)\b"
                r"|\b(?:anteriormente|antecedente historico)\b", normal))
            contexto = [
                (k, h)
                for k, h in fuentes
                if (not entidad or h.partida.upper() == entidad)
                and (not ordenes or h.orden in ordenes)
                and not (h.historico and vigencia)
                and not (eventos and h.ruta.startswith("/evidencias/")
                         and (k, h.ruta.split("/", 3)[2]) in eventos and h.historico != anterior_explicito)
                and not h.ruta.startswith("/original/")
            ]
            cortes = set()
            for f in FECHA.finditer(normal):
                clase = re.search(
                    r"\b(entrega|objetivo|corte)(?: proyectada| prevista)?(?: es)?\s*(?:el|al|del|para)?\s*[:·]?\s*$", normal[: f.start()]
                )
                vincular(
                    [
                        (k, h)
                        for k, h in contexto
                        if h.valor == f[0] and (not clase or indicador_compatible(clase[1], h.indicador)
                            or (clase[1] == "corte" and h.indicador == "fecha_hecho" and h.corte == f[0]
                                and h.folio and h.ruta.startswith("/evidencias/")))
                    ],
                    f[0],
                )
                if any(h.corte == f[0] for _, h in contexto):
                    cortes.add(f[0])
            normal = FECHA.sub(" ", normal)
            if len(cortes) > 1 and NUMERO.search(normal):
                raise ValueError("Separa las cifras por fecha de corte.")
            if cortes:
                contexto = [(k, h) for k, h in contexto if h.corte in cortes]
            if obra_propia and any(evidencias[k].get("codigo") == "GRAIL" for k in refs):
                autorizadas = [(k, h) for k, h in contexto if evidencias[k].get("codigo") == "GRAIL"
                               and not evidencias[k]["datos"].get("filtrado")
                               and evidencias[k]["datos"].get("estado") == "verificada"]
                normal = respaldo_laboratorio.comprobar(normal, autorizadas, vincular)
                # El modelo puede escribir «Folio …» como segunda oración del mismo bloque citado.
                folios = {s.upper() for s in _FOLIO_ACTA.findall(bloque)}
                normal = avance_obra.comprobar_taller(normal, autorizadas, folios, vincular)
            if ordenes and len(ordenes_acta) == 1 and not NUMERO.search(normal):
                k, h = ordenes_acta[0]
                vincular([(k, replace(h, indicador="localizador_acta", valor=h.orden, unidad=""))],
                         "orden del acta")
            # Identificar un contrato no equivale a citar su monto. Conservar
            # el enlace al único encabezado que relaciona el código y el folio.
            codigos_sc = {c.upper() for c in alcance_obra.SC.findall(original)}
            if codigos_sc and not NUMERO.search(normal):
                identificaciones = [
                    (k, replace(h, indicador="referencia_documental", valor=h.orden, unidad=""))
                    for k, h in contexto if h.indicador == "subcontrato_clp" and {h.orden} == codigos_sc
                    and re.search(r"(?<![\w-])" + re.escape(h.folio) + r"(?![\w-])", original, re.I)
                ]
                if identificaciones or any(h.indicador == "subcontrato_clp" for _, h in contexto):
                    vincular(identificaciones, "código y folio del contrato")
            if cita_bodega or any(respaldo_bodega.mencion(normal, n) for n in recursos):
                incompleto = any(
                    not f.get("conciliado")
                    for k in bodega.intersection(refs)
                    for f in evidencias[k]["datos"].get("recursos", [])
                    if (not entidad or f.get("partida") == entidad)
                    and (not cortes or f.get("corte") in cortes)
                )
                contexto = respaldo_bodega.comprobar(normal, recursos, contexto, vincular, bodega, incompleto)
            # Una diferencia necesita la dotación base del mismo escenario.
            # Separarla antes de identificar la cuadrilla que se está comparando.
            if REFUERZO_ADICIONAL.search(normal) and any(evidencias[k].get("codigo") == "S05" for k in refs):
                base = BASE_REFUERZO.search(normal)
                if not base:
                    raise ValueError("Indica frente a cuántas personas se calcula el refuerzo adicional.")
                contexto = [(k, h) for k, h in contexto if evidencias[k].get("codigo") != "S05"
                            or evidencias[k]["datos"].get("base_personas") == int(base[1])]
                vincular([(k, h) for k, h in contexto if h.indicador == "base_personas"], "dotación base")
                normal = normal[:base.start()] + " " + normal[base.end():]
            # En una comparación, el monto debe pertenecer al escenario mencionado.
            equipos = re.findall(r"(?<![\w.,])(\d+)\s+(?:personas?|trabajadores?|operarios?)\b", normal)
            if len(equipos) == 1 and not re.search(r"\d+\s+a\s+\d+|\d+\s+y\s+\d+", normal):
                contexto = [
                    (k, h)
                    for k, h in contexto
                    if evidencias[k].get("codigo") != "S05"
                    or evidencias[k]["datos"].get("personas") == int(equipos[0])
                ]
            con_tarifa = any(h.indicador == "costo_dia_atraso_clp" for _, h in contexto)
            if con_tarifa:
                comprobar_multas(normal)
            sin_cantidad = avance_obra.afirmadas(normal) if obra_propia else set()
            ultimo = 0
            for m in NUMERO.finditer(normal):
                prefijo = normal[ultimo : m.start()]
                ultimo = m.end()
                sufijo = UNIDAD.match(normal, m.end())
                u = (
                    unidad(sufijo[1])
                    if sufijo
                    else "clp"
                    if "$" in m[0] or re.search(r"clp\s*$", prefijo)
                    else ""
                )
                etiquetas = list(INDICADOR.finditer(prefijo))
                campo = etiquetas[-1][1] if etiquetas else ""
                if not campo and u == "clp":
                    # «Refuerzo total: 6 personas CLP 0» intercala una cantidad.
                    titulo = re.search(
                        r"\brefuerzo(?: total| adicional)?\s*:?\s*\d+ personas\s*(?:clp)?\s*$",
                        normal[:m.start()],
                    )
                    if titulo:
                        campo = "refuerzo_adicional" if REFUERZO_ADICIONAL.search(titulo[0]) else "refuerzo"
                if campo == "refuerzo" and REFUERZO_ADICIONAL.search(prefijo):
                    campo = "refuerzo_adicional"
                if campo == "costo" and "extension" in prefijo:
                    campo = "extension"
                if campo == "utilidad" and re.search(
                    r"superior|diferencia|adicional|aumenta|mejora", prefijo
                ):
                    campo = "neto"
                if campo == "entrega" and u:
                    campo = ""
                if u == "personas" and campo not in ("personal", "dotacion"):
                    campo = ""
                if u == "dias" and campo not in ("atraso", "holgura"):
                    campo = ""
                if u == "%" and campo not in ("alza", "avance"):
                    campo = ""
                valores = set(cifras(m[0]))
                candidatos = (
                    respaldo_bodega.magnitud(normal, m.start(), sufijo.end() if sufijo else m.end(), contexto)
                    if cita_bodega
                    else contexto
                )
                if costos and u in ("", "clp"):
                    indicador_costo = costos_partida.concepto(prefijo)
                    if indicador_costo:
                        campo = indicador_costo
                        candidatos = [(k, h) for k, h in candidatos if k in costos and h.indicador == campo]
                concepto = avance_obra.magnitud(normal, m.start(), m.end()) if obra_propia else ""
                if subcontrato and not concepto and (u in ("", "clp") or campo == "presupuesto"):
                    campo = "subcontrato_clp"
                    candidatos = respaldo_contrato.comprobar(original, contexto, m[0], u)
                elif concepto:
                    campo = concepto
                    candidatos = avance_obra.contrastar(normal, campo, candidatos)
                elif obra_propia and (not campo or campo == "avance") and any(
                    h.indicador in avance_obra.INDICADORES and (not u or h.unidad == u)
                    and valores.intersection(cifras(h.valor)) for _, h in contexto
                ):
                    raise ValueError("Indica el concepto de cada medición y cita su fuente.")
                if con_tarifa and u in ("", "clp"):
                    if importe_diario(prefijo, normal[m.end():]):
                        candidatos = [(k, h) for k, h in candidatos if h.indicador == "costo_dia_atraso_clp"]
                        u = "clp/dia"
                        if campo == "extension":
                            campo = "costo"
                    else:
                        candidatos = [(k, h) for k, h in candidatos if h.indicador != "costo_dia_atraso_clp"]
                opciones = [
                    (k, h)
                    for k, h in candidatos
                    if (evidencias[k].get("codigo") != "AC"
                        or (concepto == "validado" and h.corte in cortes
                            and avance_corte.unidad_citada(normal[m.end():], h.unidad)))
                    and not FECHA.fullmatch(h.valor)
                    and h.indicador not in ("registro_documental", "muestras_ensayadas", "lote_sin_muestras",
                                            "sin_orden_firmada", "en_taller")
                    and (h.indicador != "subcontrato_clp" or campo == h.indicador)
                    and (
                        respaldo_bodega.cantidad_exacta(m[0], h.valor)
                        if h.recurso
                        else avance_obra.cantidad_exacta(m[0], h.valor)
                        if concepto
                        else valores.intersection(cifras(h.valor))
                    )
                    and (not u or h.unidad == u)
                    and indicador_compatible(campo, h.indicador)
                ]
                if obra_propia and u == "clp" and alcance_obra.SUPUESTO.search(normal):
                    opciones = [(k, h) for k, h in opciones
                                if isinstance(evidencias[k]["datos"].get("simulacion"), dict)]
                if u == "personas" and "base" not in prefijo:
                    opciones = [(k, h) for k, h in opciones if h.indicador != "base_personas"]
                vincular(opciones, m[0] + " " + u)
                sin_cantidad.discard(concepto)
            if sin_cantidad:
                raise ValueError("Para afirmar instalación o pago, cita la cantidad y su concepto en la misma frase.")
            for m in ESTADO.finditer(normal):
                negativa = negado(normal[: m.start()])
                objetivo = estado(m[0])
                # Una propuesta como sustantivo y los datos por verificar no son decisiones.
                if objetivo == "propuesta" and re.search(r"\b(?:la|una|mi|su)\s+$", normal[: m.start()]):
                    continue
                if objetivo == "pendiente" and re.search(
                    r"\b(?:materiales|costos?|partidas|datos)\s+$", normal[: m.start()]
                ):
                    continue
                if (
                    objetivo == "pendiente"
                    and not re.search(r"\b(compra|orden|pedido|pago|decision|promesa)\b", normal)
                    and (re.match(r"\s+(?:de|por)\b", normal[m.end() :])
                         or (costos and re.match(r"\s*:?\s*(?:clp\s*|\$)\d", normal[m.end():])))
                ):
                    continue
                sujetos = re.findall(r"\b(compra|pago|pedido|orden|decision|intervencion|promesa)\b", normal)
                candidatos = [(k, h) for k, h in contexto if ESTADO.fullmatch(normalizar(h.valor))]
                if sujetos:
                    candidatos = [
                        (k, h)
                        for k, h in candidatos
                        if any(x in normalizar(h.ruta) or x in h.indicador for x in sujetos)
                        or h.ruta == "/estado"
                    ]
                if len({h.estado for _, h in candidatos}) > 1:
                    raise ValueError(
                        f"Hay varios estados en {grupo[0].strip()[:80]} para «{m[0]}». "
                        "Consulta una fuente más específica u omite ese estado y explicita "
                        "que falta verificarlo. Conserva los resultados numéricos respaldados."
                    )
                validos = (
                    {"pendiente", "propuesta", "rechazada"}
                    if negativa and objetivo == "aprobada"
                    else {objetivo}
                )
                if negativa and objetivo != "aprobada":
                    raise ValueError("Indica el estado registrado en lugar de inferirlo por negación.")
                vincular([(k, h) for k, h in candidatos if h.estado in validos], m[0])
        partidas_ranking = {h["partida"] for k in refs if evidencias[k].get("codigo") == "RANK"
                            for h in vinculados.get(k, []) if h["segmento"] == numero and h.get("partida")}
        if len(partidas_ranking) > 1:
            raise ValueError("Cita cada partida del ranking por separado, inmediatamente después de su valor.")
        # Un folio cualitativo puede localizar el párrafo, pero no confirmar
        # una medida ni convertir una interpretación del modelo en un hecho.
        if len(refs) == 1 and evidencias[refs[0]].get("codigo") == "GRAIL" and not any(
                h["segmento"] == numero for h in vinculados.get(refs[0], [])):
            citados = {s.upper() for s in _FOLIO_ACTA.findall(bloque)}
            ubicaciones = [(k, h) for k, h in disponibles if h.indicador == "fecha_hecho"
                           and h.folio.upper() in citados and re.fullmatch(r"/evidencias/\d+/fecha_hecho", h.ruta)]
            if len(ubicaciones) == 1:
                k, h = ubicaciones[0]
                vincular([(k, replace(h, indicador="localizador_acta", valor=h.folio, unidad=""))], "folio")
        if eventos:
            cierres = {eventos[(k, m[1])] for k in refs for h in vinculados.get(k, [])
                       if h["segmento"] == numero and (m := re.match(r"/evidencias/(\d+)/", h["ruta"]))
                       and (k, m[1]) in eventos}
            if len(cierres) > 1:
                raise ValueError("Separa los cierres y cita cada uno en una frase distinta.")
    for ref in inventarios.intersection(vinculados):
        respaldo_inventario.verificar_saldo(evidencias[ref]["datos"], vinculados[ref])
    resto = texto[anterior:]
    final = normalizar(resto)
    if (
        NUMERO.search(resto)
        or ESTADO.search(final)
        or (obra_propia and avance_obra.afirmadas(final))
        or (any(respaldo_bodega.mencion(final, n) for n in recursos) and respaldo_bodega.conclusion(final))
    ):
        raise ValueError("Coloca la referencia después de cada afirmación crítica.")
    return vinculados
