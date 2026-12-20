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
    r"\b(?:se (?:ha transferido|transfirio|ha abonado|abono)|(?:hubo|hay|se hizo|se registro) "
    r"(?:un |una )?(?:nuevo abono|transferencia)|se (?:ha pagado|pago) (?:todo|el total|integramente)"
    r"|(?:el |lo )?aceptado (?:ya )?(?:esta|fue|quedo) (?:totalmente )?pagado)\b")
_SIN_GIRO = re.compile(
    r"\b(?:no se (?:ha transferido|transfirio|ha abonado|abono) (?:el )?(?:nuevo )?(?:importe|monto|saldo|cobro)"
    r"|no (?:hubo|hay|se registro|se ha (?:efectuado|realizado)) (?:un |una |la )?(?:nuevo abono|(?:nueva )?transferencia)"
    r"|(?:importe|monto|saldo|cobro|giro)(?: (?:nuevo|recien respaldado))? (?:aun )?"
    r"(?:no (?:se ha transferido|se transfirio|fue transferido)|sigue sin (?:efectuarse|transferirse))"
    r"|sin (?:nueva )?transferencia)\b")
_SALDO = re.compile(
    r"\bsaldo (?:aceptado )?pendiente(?: de pago)?(?: de lo aceptado| del (?:monto|importe) aceptado)?\b")
_PRECIO_CONTRATO = re.compile(r"\b(precio|valor) unitario (?:contratado|del contrato)\b")
_SEGUN_CONTRATO = re.compile(r"\b(?:segun (?:el )?contrato|contrato(?= +folio\b))\b")
_PAGO_PARCIAL = re.compile(
    r"\b(?:no se (?:ha pagado|pago) (?:todo|integramente) lo aceptado"
    r"|lo aceptado (?:se ha pagado|esta pagado|esta cubierto) (?:solo )?parcialmente)\b")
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
    for frase in re.split(r"[;\n]|(?<=\.)\s+", texto):
        mencionados = set(_FOLIO.findall(frase)) & folios
        if _PAGO_PARCIAL.search(frase):
            if not 0 < datos["pagado_clp"] < datos["aceptado_clp"] or "no es cierto" in frase:
                raise ValueError("Contrasta la cobertura con el acumulado aceptado y los pagos.")
            frase = _PAGO_PARCIAL.sub(" ", frase)
            yield "pago_parcial"
        if _TRANSFERENCIA.search(_SIN_GIRO.sub(" ", frase)):
            raise ValueError("El respaldo no acredita una transferencia. Separa el acumulado de un nuevo giro.")
        if _SIN_GIRO.search(frase):
            if (not datos.get("sin_transferencia") or re.search(r"\b(?:ito|contratista|no es cierto)\b", frase)
                    or mencionados - {datos["fuentes"]["sin_transferencia"]["folio"].lower()}):
                raise ValueError("Verifica la falta de transferencia en el último comprobante de Tesorería.")
            yield "sin_transferencia"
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
        frase = _SALDO.sub("saldo", frase)
        frase = _DESCUENTO.sub("", _PAGO_COMPLETO.sub("", frase.replace("sin respaldo", "expuesto")))
        # «Según contrato» identifica el origen del unitario. Un total explícito
        # sigue siendo una segunda magnitud y debe citarse por separado.
        if re.search(r"\b(?:precio|valor) unitario\b", frase):
            if re.search(r"\b(?:total|global)\b", frase):
                raise ValueError("Separa el precio unitario del total contratado.")
            frase = _SEGUN_CONTRATO.sub("", _PRECIO_CONTRATO.sub(r"\1 unitario", frase))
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
        if campo == "pagado_clp" and re.search(r"\b(?:sin pagar|no se ha pagado|no pagad[ao]|no transferid[ao])\b", frase):
            raise ValueError("Separa el acumulado pagado del importe pendiente.")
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
