"""Control de afirmaciones sobre la conciliación. El modelo elige la consulta y redacta."""
import re

from alcance_obra import SC, PARTIDA_W
from estado_pago import EP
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
_ACCION = re.compile(r"\b(?:autorizo|autorizamos|apruebo|aprobamos|paga|pague|desembolsa|transfiere|"
                     r"se autoriza|se aprueba|aprobado|autorizado|pago autorizado|pago aprobado)\b")


def verificar_decision(texto):
    for m in _ACCION.finditer(texto):
        if not re.search(r"\b(?:no|no esta|no se ha|no queda|no lo|no se|no se ha dado por) $", texto[:m.start()]):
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
    if any(k not in folios for k in re.findall(r"\b[a-z]{1,4}\d{2,}\b", texto) if k != datos["partida"].lower()):
        raise ValueError("Usa un folio de la conciliación o solo la referencia de la herramienta.")
    if any(x != datos["corte"] for x in patron_fecha.findall(texto)):
        raise ValueError("Usa el corte de la conciliación.")
    texto = patron_fecha.sub("", texto)
    if "jefatura financiera" in texto and "jefatura_financiera" not in datos["fuentes"]:
        raise ValueError("Falta el mandato de jefatura financiera.")
    if re.search(r"\b(?:se transfirio|se ha transferido|se hizo un nuevo abono|se pago todo)\b", texto):
        if "sin_transferencia" not in datos["fuentes"] or not re.search(r"\bno se\b", texto):
            raise ValueError("El respaldo no acredita una transferencia.")
    for frase in re.split(r"[;\n]|(?<=\.)\s+", texto):
        numeros = patron_numero.findall(frase)
        if not numeros:
            continue
        if len(numeros) != 1:
            raise ValueError("Separa cada importe y su concepto en una frase con cita propia.")
        n = numeros[0]
        if not re.fullmatch(rf"[−-]?\$?{ENTERO}", n):
            raise ValueError("Usa enteros sin decimales.")
        valor = int(n.replace(".", "").replace("$", "").replace("−", "-"))
        frase = frase.replace("sin respaldo", "expuesto")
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
        if datos[campo] != valor:
            raise ValueError(f"El importe no coincide con {campo}. Revisa la conciliación y su cita.")
        yield campo
