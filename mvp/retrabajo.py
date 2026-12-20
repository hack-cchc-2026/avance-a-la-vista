"""Conciliación local de un registro de calidad por superficie, sin atribuir causas."""
import re
from collections import defaultdict

from archivo import normalizar
import lectura_acta

N = lectura_acta.ENTERO
PRECIO = re.compile(rf"(?:reparacion|retrabajo)(?: integral)? a ({N}) clp por m2(?: observado)?(?:, .+)?")
RECEPCION = re.compile(rf"(?:se aceptaron|aceptados) ({N}) m2 corregidos de ([\w -]{{1,64}}), adicionales al acta anterior")
LOTE = re.compile(r"([\w ,\-]{1,120}) recibi(?:o|eron) (?:el )?lote ([a-z0-9-]{1,20})")
DECLARACION = re.compile(rf"se informa correccion de ({N}) m2 de ([\w -]{{1,64}})")
INDICADORES = {
    "instalado": "instalado", "aceptado": "aceptado", "observado": "observado",
    "tarifa_clp": "tarifa", "retrabajo_pendiente": "observado",
    "costo_retrabajo_clp": "tarifa", "costo_observado_clp": "tarifa",
    "observado_lote": "observado", "observado_lote_pct": "observado", "aceptado_pct": "aceptado",
    "correccion_declarada": "declaracion", "recibido_adicional": "reinspeccion",
    "costo_por_conciliar": "reinspeccion",
}
DESCRIPCION = (
    "Concilia en GRAIL las superficies instaladas, aceptadas y observadas, los lotes por sector "
    "y el retrabajo abierto de la partida. Solo resta correcciones recibidas por inspección. "
    "Pasa lote para obtener su superficie observada y su % sobre el total original. "
    "Separa corrección declarada de recepción adicional. Cita los operandos por separado. "
    "Costo previsto pendiente, nunca incurrido ni pagado. No acredita causas. "
    "Cita una cantidad por frase con concepto y unidad (m² o CLP). Indicadores: " + ", ".join(INDICADORES)
)


def _leer(fila, partida):
    asunto = normalizar(fila["asunto"] or "")
    texto = normalizar(fila["texto"]).strip()
    if (not fila["folio"] or fila["restringida"] or fila.get("truncado")
            or fila.get("vigencia") in ("historica", "sustituida", "anulada")
            or lectura_acta.situacion(asunto, texto)["estado"] != "constatado"):
        return
    rol = re.split(r"\s*[·:]\s*", asunto)[0]
    if rol in ("terreno", "inspeccion", "ito"):
        for campo, valor, unidad in lectura_acta.mediciones(texto, partida, asunto):
            if campo == ("instalado" if rol == "terreno" else "aceptado") and unidad == partida["unidad"]:
                yield campo, valor
    for frase in re.split(r"\.\s+|;\s*", texto.rstrip(".")):
        if rol == "calidad" and "sin superposicion" in texto:
            sectores = list(lectura_acta._sectores(frase, partida))
            if sectores:
                yield "observado", tuple(sorted(sectores))
        if rol == "costos" and (m := PRECIO.fullmatch(frase)):
            yield "tarifa", int(m[1].replace(".", ""))
        if rol in ("inspeccion", "ito") and "reinspeccion" in asunto and (m := RECEPCION.fullmatch(frase)):
            yield "adicional", (int(m[1].replace(".", "")), m[2])
            if re.search(r"(?:^|[.;] )falta (?:liquidar|conciliar) el costo (?:ya )?incurrido(?=[.;]|$)", texto):
                yield "costo_por_conciliar", True
        if rol == "instalador" and (m := DECLARACION.fullmatch(frase)):
            yield "declaracion", (int(m[1].replace(".", "")), m[2])
        if rol == "bodega" and (m := LOTE.fullmatch(frase)):
            for sector in re.split(r", | y ", m[1]):
                yield "lote", (sector, m[2].upper())


def _fuente(f):
    return {k: f[k] for k in ("evento", "folio", "ref", "corte")}


def _porcentaje(parte, total):
    # Redondear una sola vez al centésimo de punto porcentual.
    return round(100 * parte / total, 2)


def conciliar(partida, grail, lote=None):
    salida = dict(tipo="retrabajo", partida=partida["codigo"], unidad="m²", estado=grail["estado"])
    if grail["estado"] not in ("verificada", "sin_resultados"):
        return salida
    if normalizar(partida["unidad"]) != "m2":
        return dict(salida, estado="incompleto", faltantes=["unidad_m2"])
    datos = defaultdict(list)
    for f in grail["evidencias"]:
        for campo, valor in _leer(f, partida):
            datos[campo].append((valor, _fuente(f)))

    # La tarifa y las mediciones son independientes. Solo el costo exige ambas.
    def vigente(campo):
        corte = max(f["corte"] for _, f in datos[campo])
        actuales = [(v, f) for v, f in datos[campo] if f["corte"] == corte]
        if len({v for v, _ in actuales}) == 1:
            return actuales[0]

    if datos["tarifa"] and (tarifa := vigente("tarifa")) and tarifa[0]:
        salida.update(tarifa_clp=tarifa[0], fuentes={"tarifa": tarifa[1]}, corte=tarifa[1]["corte"])

    def conflicto(motivo):
        return dict(salida, estado="contradiccion", conflictos=[motivo])

    base, fuentes = {}, dict(salida.get("fuentes", {}))
    mediciones = ("instalado", "aceptado", "observado")
    faltantes = [k for k in (*mediciones, "tarifa") if not datos[k]]
    if any(k in faltantes for k in mediciones):
        return dict(salida, estado="incompleto", faltantes=faltantes)
    for campo in mediciones:
        if not (actual := vigente(campo)):
            return conflicto(campo)
        base[campo], fuentes[campo] = actual
    sectores = {s: dict(observado=n, pendiente=n) for n, s in base["observado"]}
    observado = sum(d["observado"] for d in sectores.values())
    if (len(sectores) != len(base["observado"])
            or base["instalado"] - base["aceptado"] != observado):
        return conflicto("mediciones_y_sectores")
    for (sector, asignado), f in datos["lote"]:
        if sector in sectores:
            if sectores[sector].setdefault("lote", asignado) != asignado:
                return conflicto("lote")
            fuentes["lote_" + f["folio"]] = f

    # No se descuentan correos del instalador. Un acta incremental debe ser posterior
    # a la base y no puede solaparse con un acumulado nuevo o un segundo ejemplar.
    recibidas = {}
    corte_base = max(fuentes[k]["corte"] for k in ("instalado", "aceptado", "observado"))
    for (n, sector), f in datos["adicional"]:
        identidad = f["folio"].upper()
        if identidad in recibidas:
            if recibidas[identidad] != (n, sector, f["corte"]):
                return conflicto("folio_reinspeccion")
            continue
        if f["corte"] <= corte_base or sector not in sectores or not 0 < n <= sectores[sector]["pendiente"]:
            return conflicto("reinspeccion")
        recibidas[identidad] = (n, sector, f["corte"])
        fuentes["reinspeccion" if len(recibidas) == 1 else "recepcion_" + identidad] = f
        sectores[sector]["pendiente"] -= n

    # El saldo físico y la liquidación económica son hechos distintos. Exigir
    # la salvedad en la misma acta, sin extrapolar entre varias recepciones.
    if len(recibidas) == 1 and any(f == fuentes["reinspeccion"] for _, f in datos["costo_por_conciliar"]):
        salida["costo_por_conciliar"] = "pendiente de liquidación"

    saldo = sum(d["pendiente"] for d in sectores.values())
    if datos["declaracion"] and (declaracion := vigente("declaracion")):
        (cantidad, sector), origen = declaracion
        if sector in sectores and 0 < cantidad <= sectores[sector]["observado"]:
            salida["correccion_declarada"] = cantidad
            fuentes["declaracion"] = origen

    # El registro de observaciones conserva su denominador original tras la reinspección.
    aceptado = base["instalado"] - saldo
    salida.update(fuentes=fuentes, corte=max(f["corte"] for f in fuentes.values()),
                  instalado=base["instalado"], aceptado=aceptado, observado=observado,
                  aceptado_inicial=base["aceptado"], recibido_adicional=observado - saldo,
                  sectores=sectores, retrabajo_pendiente=saldo)
    if base["instalado"] > 0:
        salida["aceptado_pct"] = _porcentaje(aceptado, base["instalado"])
    if lote and observado > 0 and all("lote" in s for s in sectores.values()):
        cantidades = [s["observado"] for s in sectores.values() if s["lote"] == lote.upper()]
        if cantidades:
            subtotal = sum(cantidades)
            salida.update(lote=lote.upper(), observado_lote=subtotal,
                          observado_lote_pct=_porcentaje(subtotal, observado))
    if faltantes:
        return dict(salida, estado="incompleto", faltantes=faltantes)
    if "tarifa_clp" not in salida:
        return conflicto("tarifa")
    return dict(salida, estado="conciliado",
                costo_observado_clp=observado * salida["tarifa_clp"],
                costo_retrabajo_clp=saldo * salida["tarifa_clp"], costo_incurrido_clp=None,
                alcance="La tarifa estima el saldo pendiente. El costo incurrido requiere conciliación separada.",
                causa="No acreditada. La trazabilidad por lote y procedimiento no determina la causa.")


def acreditado(datos, campo):
    """Un conflicto solo permite citar la rama independiente del cálculo."""
    if campo not in INDICADORES or campo not in datos or INDICADORES[campo] not in datos.get("fuentes", {}):
        return False
    if datos.get("estado") == "conciliado":
        return True
    problemas = set(datos.get("faltantes", ())) | set(datos.get("conflictos", ()))
    if datos.get("estado") not in ("contradiccion", "incompleto") or not problemas:
        return False
    return ((campo == "tarifa_clp" and "tarifa" not in problemas)
            or (campo == "retrabajo_pendiente" and problemas == {"tarifa"}))


def _menciona_lote(frase, datos):
    return "lote" in frase or any(
        "lote" in s and re.search(r"\b" + re.escape(s["lote"].lower()) + r"\b", frase)
        for s in datos.get("sectores", {}).values())


def _exigir_lote(frase, datos):
    lotes = {s["lote"].lower() for s in datos.get("sectores", {}).values() if "lote" in s}
    mencionados = {l for l in lotes if re.search(r"\b" + re.escape(l) + r"\b", frase)}
    if mencionados != {datos.get("lote", "").lower()}:
        raise ValueError("Cita únicamente el lote conciliado.")


def indicadores(texto, datos, numero, fecha):
    """Una cifra por frase. La tarifa no acredita gasto ni la trazabilidad causalidad."""
    for frase in re.split(r"[;\n]|(?<=\.)\s+", texto):
        afirmativa = not re.search(r"\b(?:no|sin|falta)\b", frase)
        if afirmativa and re.search(
            r"\b(?:causo|causad[oa]|atribuible|provoco|debido a|culpa|origino|es responsable|"
            r"causa (?:es|confirmada|acreditada)|(?:fue|es) la causa|se debe a|defectuos[oa])\b", frase
        ):
            raise ValueError("La trazabilidad no acredita causalidad.")
        if afirmativa and re.search(r"\b(?:ensayos?|muestras?|laboratorio)\b", frase):
            raise ValueError("Los lotes por sector no acreditan resultados de laboratorio.")
        folios = {f["folio"].lower() for f in datos.get("fuentes", {}).values()}
        citados = set(re.findall(r"\b[de]\d{2,}\b", frase))
        if citados - folios:
            raise ValueError("El folio no pertenece a la conciliación.")
        if set(fecha.findall(frase)) - {datos.get("corte")}:
            raise ValueError("Cita la fecha vigente de la conciliación.")
        frase = fecha.sub("", frase)
        valores = numero.findall(frase)
        if not valores:
            if (re.search(r"\b(?:costo|gasto) (?:ya )?incurrido\b", frase)
                    and re.search(r"\b(?:liquid\w*|conciliad\w*|por conciliar)\b", frase)):
                if (not acreditado(datos, "costo_por_conciliar")
                        or citados - {datos["fuentes"]["reinspeccion"]["folio"].lower()}
                        or not re.search(r"\b(?:falta|pendiente|por (?:conciliar|liquidar)|sin (?:conciliar|liquidar))\b", frase)
                        or re.search(r"\b(?:no|pagad\w*|ya (?:se )?(?:liquid\w*|concili\w*))\b", frase)):
                    raise ValueError("Verifica la liquidación pendiente en el acta de reinspección.")
                yield "costo_por_conciliar"
            continue
        if "%" in frase:
            if not re.fullmatch(r"[0-9]+(?:[.,][0-9]{1,2})?", valores[0]) or len(valores) != 1:
                raise ValueError("Expresa un solo porcentaje por frase.")
            if not re.search(re.escape(valores[0]) + r"\s*%", frase):
                raise ValueError("Usa la unidad % junto al porcentaje.")
            if "observa" in frase and "acept" not in frase:
                campo = "observado_lote_pct"
                _exigir_lote(frase, datos)
            elif "acept" in frase and "observa" not in frase and not _menciona_lote(frase, datos):
                campo = "aceptado_pct"
            else:
                raise ValueError("Distingue la superficie aceptada de la observada por lote.")
            if not acreditado(datos, campo) or float(valores[0].replace(",", ".")) != datos[campo]:
                raise ValueError("Porcentaje sin respaldo para " + campo)
            yield campo
            continue
        if (len(valores) != 1
                or not re.fullmatch(rf"\$?{N}", valores[0])
                or re.search(r"\b(?:mil|millones?|usd|eur|pagado|incurrido|gastado|desembolsado)\b", frase)):
            raise ValueError("Separa cada cifra y no atribuyas un gasto efectivo al retrabajo previsto.")
        if ("clp" in frase or "$" in frase) and re.search(r"\b(?:instalado|aceptado|desembolso|real|gasto)\b", frase):
            raise ValueError("La tarifa solo acredita el presupuesto del retrabajo pendiente.")
        if "clp" in frase or "$" in frase:
            if re.search(r"\b(?:tarifa|precio unitario|por m2|clp/m2)\b", frase):
                if not re.search(r"(?:/\s*|\bpor (?:cada )?)(?:m2|metro cuadrado)\b", frase):
                    raise ValueError("Cita la tarifa de reparación en CLP por m².")
                campo = "tarifa_clp"
            elif "observad" in frase and "pendiente" not in frase:
                campo = "costo_observado_clp"
            elif re.search(r"\b(?:retrabajo|reparar|reparacion|pendiente|previsto)\b", frase):
                campo = "costo_retrabajo_clp"
            else:
                raise ValueError("Identifica el costo pendiente de reparación.")
        elif re.search(r"\bm2\b", frase):
            campos = [k for k, pat in (("correccion_declarada", r"declar\w*|informad\w*"),
                       ("recibido_adicional", r"adicional\w*|correccion(?:es)? recibid[ao]s?(?: y firmad[ao]s?)? "
                                              r"(?:por (?:la )?inspeccion|en (?:la )?reinspeccion)"),
                       ("instalado", r"instalad[oa]s?|instalaron"),
                       ("aceptado", r"aceptad\w*"),
                       ("observado", r"observad\w*"), ("retrabajo_pendiente", r"pendientes?|abiert\w*|por reparar"))
                      if re.search(rf"\b(?:{pat})\b", frase)]
            if set(campos) == {"aceptado", "recibido_adicional"}:
                campos = ["recibido_adicional"]
            if campos == ["observado"] and _menciona_lote(frase, datos):
                _exigir_lote(frase, datos)
                campos = ["observado_lote"]
            if len(campos) != 1:
                raise ValueError("Expresa cada superficie con un solo concepto.")
            campo = campos[0]
        else:
            raise ValueError("Expresa el retrabajo en m² o CLP.")
        if campo in ("correccion_declarada", "recibido_adicional"):
            rol = INDICADORES[campo]
            origenes = {f["folio"].lower() for k, f in datos.get("fuentes", {}).items()
                        if k == rol or (rol == "reinspeccion" and k.startswith("recepcion_"))}
            if citados - origenes:
                raise ValueError("Separa el correo de corrección del acta de reinspección.")
        if not acreditado(datos, campo) or int(valores[0].replace(".", "").replace("$", "")) != datos[campo]:
            raise ValueError("La cantidad citada no coincide con " + campo)
        yield campo
