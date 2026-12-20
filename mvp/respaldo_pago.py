"""Control de afirmaciones sobre la conciliación. El modelo elige la consulta y redacta."""
import re

from alcance_obra import SC, PARTIDA_W
from archivo import normalizar
from estado_pago import ACTA, EP, INDICADORES
from lectura_acta import ENTERO

_CONCEPTOS = {
    "expuesto_clp": r"expuest[ao]s?|exposicion|adelantad[ao]s?|adelanto|sin (?:respaldo|cobertura)",
    "respaldado_clp": r"respaldad[ao]s?|con respaldo|respaldo|elevar|presentar|sustentad[ao]s?",
    "pagado_clp": r"pagad[ao]s?|se pago|abonad[ao]s?|abonos? previos?|transferid[ao]s?",
    "aceptado_clp": r"aceptad[ao]s?|aceptacion|recepcionad[ao]s?",
    "precio_unitario_clp": r"precio unitario|valor unitario|por unidad",
    "cobro_clp": r"cobro|solicitad[ao]s?|solicitud",
    "contrato_clp": r"contrato|contratad[ao]s?",
    "saldo_clp": r"saldo",
}
_ACCION = re.compile(r"\b(?:autorizo|autorizamos|apruebo|aprobo|aprobamos|aprueba|autoriza|paga|pague|desembolsa|"
                     r"transfiere|aprobad[oa]s?|autorizad[oa]s?|procede a pagar|puedes pagar|debes pagar)\b")
_TRANSFERENCIA = re.compile(
    r"\b(?:se transfirio|se ha transferido|(?:hubo|hay|se hizo|se registro) (?:un )?(?:nuevo abono|transferencia)"
    r"|se pago todo|se pago el total|se ha pagado todo)\b")
_FOLIO = re.compile(r"\b[a-z]{1,4}\d{2,}\b")
_PAGO_COMPLETO = re.compile(
    r"\b(?:si (?:se )?(?:paga|desembolsa)|al (?:pagar|desembolsar))(?: integramente)? "
    r"(?:(?:el |todo el )?cobro(?: completo| integro| total)?|la (?:solicitud completa|totalidad solicitada))\b")
_DESCUENTO = re.compile(
    r"\b(?:(?:se descuentan?|descontad[oa]s?) (?:de la |del )(?:monto |importe |acumulado )?(?:aceptado|aceptacion)"
    r"|(?:descontar|descontando|deducir|deduciendo) (?:los )?(?:abonos|pagos) (?:previos|anteriores)"
    r"(?: de la aceptacion acumulada| del acumulado aceptado)?)\b")


def verificar_decision(texto):
    for m in _ACCION.finditer(texto):
        antes = texto[:m.start()]
        if re.search(r"\bno (?:esta |se ha |queda |lo |se |se ha dado por )?$", antes):
            continue
        if re.search(r"\bno [^.\n]{0,100}\bni $", antes):
            continue
        if re.search(r"\bsi (?:se |jefatura |usted )?$", antes):
            continue
        raise ValueError("El cálculo no autoriza desembolsos. Distingue la recomendación de la decisión humana.")


def indicadores(texto, datos, patron_numero, patron_fecha):
    """Asociar una magnitud por frase, incluso si el mismo importe aparece en varios campos."""
    if datos.get("estado") != "conciliado":
        if patron_numero.search(texto):
            raise ValueError("Falta conciliar el cobro. No presentes cifras.")
        return
    for patron, campo in ((SC, "subcontrato"), (EP, "solicitud"), (PARTIDA_W, "partida")):
        if any(x.upper() != datos[campo].upper() for x in patron.findall(texto)):
            raise ValueError("La referencia no coincide con la conciliación.")
        texto = patron.sub(" ", texto)
    folios = {f["folio"].lower() for f in datos["fuentes"].values()}
    if set(_FOLIO.findall(texto)) - folios - {datos["partida"].lower()}:
        raise ValueError("Usa un folio de la conciliación o solo la referencia de la herramienta.")
    acta = datos["fuentes"]["aceptacion_ito_firmada"].get("acta")
    if any(int(x) != acta for x in ACTA.findall(texto)):
        raise ValueError("La numeración debe corresponder al acta firmada.")
    texto = ACTA.sub("acta", texto)
    if "jefatura financiera" in texto and "jefatura_financiera" not in datos["fuentes"]:
        raise ValueError("Falta el mandato de jefatura financiera.")
    for transferencia in _TRANSFERENCIA.finditer(texto):
        if "sin_transferencia" not in datos["fuentes"] or not re.search(r"\bno $", texto[:transferencia.start()]):
            raise ValueError("El respaldo no acredita una transferencia.")
    for frase in re.split(r"[;\n]|(?<=\.)\s+", texto):
        mencionados = set(_FOLIO.findall(frase)) & folios
        fechas = {f["corte"] for f in datos["fuentes"].values() if f["folio"].lower() in mencionados}
        if set(patron_fecha.findall(frase)) - (fechas or {datos["corte"]}):
            raise ValueError("Usa el corte de la conciliación o la fecha del folio citado.")
        frase = patron_fecha.sub("", frase)
        numeros = patron_numero.findall(frase)
        if not numeros:
            continue
        if len(numeros) != 1:
            raise ValueError("Separa cada importe y su concepto en una frase con cita propia.")
        n = numeros[0]
        if not re.fullmatch(rf"[−-]?\$?{ENTERO}", n):
            raise ValueError("Usa enteros sin decimales.")
        valor = int(n.replace(".", "").replace("$", "").replace("−", "-"))
        frase = _DESCUENTO.sub("", _PAGO_COMPLETO.sub("", frase.replace("sin respaldo", "expuesto")))
        campos = {k for k, patron in _CONCEPTOS.items() if re.search(rf"\b(?:{patron})\b", frase)}
        if not ("$" in n or re.search(r"\bclp\b", frase)):
            if not re.search(rf"\b{re.escape(datos['unidad'].lower())}s?\b", frase):
                raise ValueError("Expresa cada importe en CLP.")
            campos = {"cantidad_aceptada" if k == "aceptado_clp" else "cantidad_contratada"
                      for k in campos if k in ("aceptado_clp", "contrato_clp")}
        if (len(campos) != 1 or re.search(r"\b(?:millones?|miles|mil|usd|eur)\b|%", frase)
                or re.search(r"\bno (?:se pago|se ha pagado|esta[n]? respaldad[ao]s?|se aceptaron)\b", frase)):
            raise ValueError("Indica solo un concepto por importe, sin abreviar ni negar la cifra.")
        campo = campos.pop()
        if campo == "precio_unitario_clp" and not re.search(
                rf"(?:/\s*|\bpor (?:cada )?){re.escape(normalizar(datos['unidad']))}\b", frase):
            raise ValueError("Indica el precio unitario en CLP por unidad física de la partida.")
        if campo not in ("respaldado_clp", "expuesto_clp", "saldo_clp") and mencionados:
            origen = datos["fuentes"][INDICADORES[campo]]["folio"].lower()
            if origen not in mencionados:
                raise ValueError("El folio indicado no acredita ese concepto.")
        if datos[campo] != valor:
            raise ValueError(f"El importe no coincide con {campo}. Revisa la conciliación y su cita.")
        yield campo
