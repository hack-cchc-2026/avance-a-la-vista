"""Lectura local de afirmaciones expresas. Nunca completa un saldo ni aprueba una propuesta."""
from datetime import date
import re

import actas_grail
import archivo
import resguardo

INDICADORES = ("declarado", "instalado", "validado", "aceptado", "facturado", "pagado")
ETIQUETAS = {k: "Avance " + k for k in INDICADORES}
ETIQUETAS["avance"] = "Avance registrado"

# Las cantidades de programa y los importes CLP son enteros en el contrato de la obra.
ENTERO = r"(?:[0-9]{1,3}(?:\.[0-9]{3}){1,4}|[0-9]{1,15})"
_CABECERA = re.compile(r"(?:folio\s*[:#]?\s*)?([a-z0-9][a-z0-9._/-]{0,31})\s*\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*(.*)")
_VINCULO = re.compile(r"partida(?: vinculada)?\s*:\s*([a-z0-9_-]{1,20})")
_PRIVADO = re.compile(
    r"\b(?:privad[ao]s?|reservad[oa]s?|confidencial(?:es)?|notas? internas?|uso interno)\b"
)
_DESCARTAR = re.compile(
    r"\b(?:borrador|preliminar|propuesta|estimad[oa]s?|proyectad[oa]s?|anulad[oa]|"
    r"sin confirmar|sustituid[ao]|pendientes?|por confirmar|por validar)\b"
)
_SIN_FIRMA = re.compile(
    r"\b(?:sin firma|no(?: \w+){0,4} (?:firmad[ao]s?|firmo)|faltan?(?: \w+){0,4} firma\w*|"
    r"firma\s*[:#]?\s*(?:pendiente|ausente)|pendiente de firma|no (?:hay|consta) firma|"
    r"esperan? firma|a la espera de firma|"
    r"sin (?:orden|acta|medicion|protocolo) firmad[ao]|sin firmar)\b"
)
_PROPUESTA = re.compile(r"\b(?:propuest[ao]s?|se propone\w*|proponemos|borrador|tentativ[oa]|oferta)\b")
_HISTORICA = re.compile(r"\b(?:historic[oa]s?|retirad[oa]s?|obsolet[ao]s?)\b")
_SUSTITUIDA = re.compile(r"\b(?:sustituid[ao]s?|reemplazad[ao]s?|sin vigencia)\b")
_FIRMA = re.compile(r"\b(?:acta|orden|medicion|guia|recepcion|certificado|protocolo)\b[^.;]{0,48}\bfirmad[oa]\b")
ADJETIVO = "|".join(k[:-1] + "[ao]s?" for k in INDICADORES)
_MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
_FECHA = re.compile(r"(?:fecha de )?entrega (?:comprometida|pactada|contractual)(?: el|:)? (\d\d?) de ([a-z]+) de (\d{4})")
_SECTOR = re.compile(r"^sector\s*[:#]\s*(.{1,80})$", re.I)
_LOCAL = re.compile(r" (?:en|del) (?:el )?sector ([\w -]{1,64})$")
_DUDOSA = re.compile(
    r"\b(?:probable|estimad[ao]|podria|se estima|se preve|se proyecta|en revision|sin confirmar|"
    r"por confirmar|por validar|pendiente de (?:confirmacion|aprobacion|validacion|validar))\b"
)
_RESUMEN = ("campo", "valor", "ref", "unidad", "partida", "folio", "corte", "estado", "firma", "vigencia")
_CONTROL = {
    "costo_registrado_clp": "Costo directo registrado",
    "saldo_previsto_clp": "Saldo previsto",
    "avance_control": "Avance de control",
    "personal_turno": "Personas en el turno",
    "horas_turno": "Horas del turno",
    "entrega_comprometida": "Entrega comprometida",
    "contrato_clp": "Valor contratado",
    "cantidad_contratada": "Cantidad contratada",
    "mayor_precio_clp": "Mayor precio reconocido",
    "observado": "Observación de calidad",
    "disponible": "Disponible en inventario",
    "incorporado": "Cantidad incorporada",
    "merma_admisible": "Merma admisible",
}


def concepto(palabra):
    return next(k for k in INDICADORES if palabra.startswith(k[:-3]))


def _medida(frase, p, firmada):
    """Solo enunciados afirmativos con unidad y magnitud identificables."""
    codigo = re.escape(p["codigo"].lower())
    unidad = re.escape(archivo.normalizar(p["unidad"])) + "s?"
    dato = rf"(?P<n>{ENTERO})\s*(?P<u>{unidad}|clp)"
    # Una secuencia solo representa el acumulado si empieza en uno y el acta lo acredita.
    if firmada and (tramo := re.fullmatch(
        rf"(?:se reciben conformes|quedan aceptad[oa]s) (?:los|las) {unidad} 1 al ({ENTERO})(?: acumulad[oa]s)?",
        frase,
    )):
        cantidad = int(tramo[1].replace(".", ""))
        if 0 < cantidad <= p["cantidad"]:
            return "aceptado", cantidad, p["unidad"]
        return None
    if _DESCARTAR.search(frase) or re.search(r"\b(?:si|no|durante|adicional\w*|diari[oa]s?)\b|[?%]", frase):
        return None
    for patron in (
        rf"(?:avance |superficie |cantidad |acumulado (?:efectivamente )?)?(?P<tipo>{ADJETIVO})"
        rf"(?: de {codigo}| a [\w-]+ hasta el estado anterior| sigue siendo)?\s*[:,=]?\s*{dato}",
        rf"se (?P<tipo>(?:declar|instal|valid|acept|factur|pag)(?:o|aron)) {dato}(?: de [a-z ]+)?",
        rf"(?:(?:se (?:contabilizan|registran|verifican|midieron|contabilizaron|registraron)|"
        rf"constan|hay|se han contabilizado|se han registrado) )?{dato} (?P<tipo>{ADJETIVO})",
        rf"(?P<solicitud>solicito valorizar) {dato} acumulad[oa]s",
    ):
        if m := re.fullmatch(patron, frase):
            indicador = concepto(m["tipo"]) if "tipo" in m.groupdict() else "declarado"
            valor = int(m["n"].replace(".", ""))
            if m["u"] == "clp":
                if indicador in ("declarado", "facturado", "pagado"):
                    return indicador, valor, "CLP"
            elif valor <= p["cantidad"]:
                return indicador, valor, p["unidad"]
    return None


def situacion(asunto, texto):
    """Separar evidencia, firma indicada y vigencia. Una firma mencionada no equivale a validarla."""
    # La expresión "en reemplazo del borrador" se refiere al documento previo.
    materia = re.sub(r"\ben reemplazo del borrador [\w-]+, ", "", asunto + ". " + texto)
    firma = ("sin_firma" if _SIN_FIRMA.search(materia)
             else "firmada" if _FIRMA.search(materia) else "no_indicada")
    vigencia = ("sustituida" if _SUSTITUIDA.search(materia)
                else "anulada" if re.search(r"\banulad[ao]\b", materia)
                else "historica" if _HISTORICA.search(materia) else "vigente")
    if vigencia != "vigente":
        estado = "historico"
    elif _PROPUESTA.search(materia):
        estado = "propuesta"
    elif (firma == "sin_firma" or _DESCARTAR.search(asunto) or _DUDOSA.search(texto)
          or re.search(r"\b(?:estimacion|proyeccion|por verificar|sin verificar|condicional)\b", materia)):
        estado = "incierto"
    else:
        estado = "constatado"
    return dict(firma=firma, vigencia=vigencia, estado=estado)


def mediciones(texto, p, asunto="", *, contexto=None):
    """Proyección común a la ficha de Terreno y al fragmento autorizado de GRAIL."""
    if _PRIVADO.search(texto):
        return
    if contexto is None:
        contexto = situacion(asunto, texto)
    if contexto["estado"] in ("propuesta", "historico"):
        return
    firmada = contexto["firma"] == "firmada"
    for frase in re.split(r"\.\s+|;", texto.rstrip(".")):
        frase = frase.strip()
        if firmada:
            frase = re.sub(r"^en reemplazo del borrador [0-9]+, ", "", frase)
        dato = _medida(frase, p, firmada)
        if dato and (dato[0] == "declarado" or contexto["estado"] == "constatado"):
            yield dato


def alcance(fragmentos, partida, corte, otras=(), *, incluir_dudosas=False):
    """Mismo ámbito para el formato explícito y la lectura de actas ya archivadas."""
    lineas, folio, asunto, vinculada = {}, None, "", False
    for ref, f in fragmentos.items():
        t = archivo.normalizar(f["texto"]).strip()
        if _PRIVADO.search(t):
            break
        if re.match(r"partida(?: vinculada)?\s*:", t):
            if not (m := _VINCULO.fullmatch(t)) or m[1].upper() != partida:
                return {}, None, "", False
            vinculada = True
        elif cabecera := _CABECERA.fullmatch(t):
            if folio or cabecera[2] != corte:
                return {}, None, "", False
            if not incluir_dudosas and situacion(cabecera[3], "")["estado"] != "constatado":
                return {}, None, "", False
            if actas_grail.menciona_otra(f["texto"].split("|", 2)[-1], otras):
                return {}, None, "", False
            folio, asunto = cabecera[1].upper(), cabecera[3]
            lineas.clear()
            vinculada = False
        else:
            lineas[ref] = t
    avisos = [t for t in lineas.values() if actas_grail.aviso(t)]
    if not incluir_dudosas and (avisos or any(_SECTOR.fullmatch(t) for t in lineas.values())):
        return {}, None, "", False
    return lineas, folio, ". ".join([asunto, *avisos]), vinculada


def _entero(t):
    return int(t.replace(".", ""))


def _cifras(t, p):
    """Cifras con magnitudes y calificadores explícitos. No se suman ni interpretan como pago."""
    unidad = re.escape(archivo.normalizar(p["unidad"])) + "s?"
    codigo = re.escape(archivo.normalizar(p["codigo"]))
    if m := re.fullmatch(rf"se contrataron ({ENTERO}) {unidad}(?: de [a-z ]+)? por ({ENTERO}) clp(?: netos)?", t):
        yield "cantidad_contratada", _entero(m[1]), p["unidad"]
        yield "contrato_clp", _entero(m[2]), "CLP"
    elif m := re.fullmatch(rf"contrato original de {ENTERO} [a-z ]+ por ({ENTERO}) clp", t):
        yield "contrato_clp", _entero(m[1]), "CLP"
    elif m := re.fullmatch(rf"se reconoce formalmente (?:un )?mayor precio de ({ENTERO}) clp", t):
        yield "mayor_precio_clp", _entero(m[1]), "CLP"
    elif m := re.fullmatch(rf"costo directo registrado (?:de )?({ENTERO}) clp y saldo previsto (?:de )?({ENTERO}) clp", t):
        yield "costo_registrado_clp", _entero(m[1]), "CLP"
        yield "saldo_previsto_clp", _entero(m[2]), "CLP"
    elif m := re.fullmatch(rf"para {codigo} se reconocen ({ENTERO}) {unidad} acumulad[oa]s?", t):
        if _entero(m[1]) <= p["cantidad"]:
            yield "avance_control", _entero(m[1]), p["unidad"]
    elif m := re.fullmatch(rf"[\w-]+ registra ({ENTERO}) personas? con ({ENTERO}) horas? totales(?: en la semana)?", t):
        yield "personal_turno", _entero(m[1]), "personas"
        yield "horas_turno", _entero(m[2]), "h"
    elif m := re.fullmatch(rf"(?:conteo|inventario) [\w -]+, ({ENTERO}) {unidad} disponibles?", t):
        yield "disponible", _entero(m[1]), p["unidad"]
    elif m := re.fullmatch(rf"[\w -]+ justifican ({ENTERO}) {unidad} incorporad[oa]s? y ({ENTERO}) {unidad} de merma admisible", t):
        yield "incorporado", _entero(m[1]), p["unidad"]
        yield "merma_admisible", _entero(m[2]), p["unidad"]
    elif m := _FECHA.fullmatch(t):
        try:
            fecha = date(int(m[3]), _MESES.index(m[2])+1, int(m[1]))
        except ValueError:
            return
        yield "entrega_comprometida", fecha.isoformat(), "fecha"


def _sectores(t, p):
    """Una lista de observaciones de calidad describe áreas, no una aceptación acumulada."""
    unidad = re.escape(archivo.normalizar(p["unidad"])) + "s?"
    if not t.startswith("se observan "):
        return
    filas = []
    for parte in re.split(r", | y (?=\d)", t.removeprefix("se observan ")):
        m = re.fullmatch(rf"({ENTERO}) {unidad} en (?:el sector )?([\w -]{{1,64}})", parte)
        if not m or _entero(m[1]) > p["cantidad"]:
            return
        filas.append((_entero(m[1]), m[2]))
    yield from filas


def leer(fragmentos, p, corte, otras=()):
    """El vínculo proviene del documento o del código de la frase, nunca del título del archivo."""
    codigo = p["codigo"]
    lineas, folio, asunto, vinculada = alcance(
        fragmentos, codigo, corte, otras, incluir_dudosas=True)
    if not lineas or resguardo.reservado(fragmentos):
        return []
    prefijo = re.compile(rf"(?:{re.escape(corte)} )?{re.escape(codigo.lower())}(?:[.:·|,]\s*|\s+)")
    registros = []
    sector = None
    # El sector rige desde su rótulo y hasta el próximo sector.
    for ref, t in lineas.items():
        original = fragmentos[ref]["texto"]
        if m := _SECTOR.fullmatch(original):
            sector = m[1]
            continue
        if actas_grail.aviso(t):
            continue
        inicio = prefijo.match(t)
        if not inicio and not vinculada:
            continue
        if actas_grail.menciona_otra(original, otras, vinculada):
            continue
        if inicio:
            t = t[inicio.end():].strip()
        if set(re.findall(r"\b\d{4}-\d\d-\d\d\b", t)) - {corte}:
            continue
        origen = dict(ref=ref, folio=folio, corte=corte, partida=codigo,
                      **situacion(asunto, t))
        if origen["estado"] in ("historico", "propuesta", "incierto"):
            if not actas_grail.rotulo(original):
                registros.append(dict(origen, sector=sector))
            # Una solicitud de cobro puede estar pendiente de firma. Solo acredita lo declarado.
            if origen["estado"] != "incierto":
                continue
        for frase in re.split(r"\.\s+|;", t.rstrip(".")):
            frase = frase.strip()
            lugar = sector
            if m := _LOCAL.search(frase):
                frase, lugar = frase[:m.start()], m[1]
            for campo, valor, unidad in mediciones(frase, p, contexto=origen):
                estado = "declarado" if campo == "declarado" else origen["estado"]
                registros.append(dict(origen, sector=lugar, campo=campo, valor=valor,
                                      unidad=unidad, estado=estado,
                                      explicito=bool(inicio and frase.startswith("avance "))))
            if origen["estado"] != "constatado" or "?" in frase or re.search(r"\b(?:si|no|sin|nunca)\b", frase):
                continue
            for campo, valor, unidad in _cifras(frase, p):
                registros.append(dict(origen, sector=lugar, campo=campo, valor=valor, unidad=unidad))
            for valor, zona in _sectores(frase, p):
                registros.append(dict(origen, sector=zona, campo="observado", valor=valor, unidad=p["unidad"]))
    for r in registros:
        if "campo" in r:
            r["concepto"] = _CONTROL.get(r["campo"], ETIQUETAS.get(r["campo"]))
    return registros


def hechos(lectura):
    """Solo hechos tipados de alcance completo. Las zonas y el texto permanecen en la ficha local."""
    for r in lectura:
        if r.get("campo") and not r.get("sector") and r["estado"] in ("constatado", "declarado"):
            if r.get("explicito"):
                yield {k: r[k] for k in ("campo", "valor", "ref", "unidad")}
            else:
                yield dict({k: r[k] for k in _RESUMEN}, metodo="documental")


def para_vista(registro, p, otras, reemplazo, revision):
    """Permite leer actas previas sin actualizar el resumen ya sellado ni el documento."""
    fragmentos = registro.get("fragmentos")
    if not fragmentos or registro.get("huella") != actas_grail.huella(fragmentos):
        return []
    lectura = leer(fragmentos, p, registro["datos"]["corte"], otras)
    for fila in lectura:
        if reemplazo:
            fila.update(vigencia="anulada" if reemplazo == "anulacion" else "sustituida", estado="historico")
        elif registro["revision"] != revision and fila["vigencia"] == "vigente":
            fila.update(vigencia="historica", estado="historico")
    return lectura
