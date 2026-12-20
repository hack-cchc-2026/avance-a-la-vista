"""Importe de un subcontrato en el fragmento autorizado de una sola acta de GRAIL."""

import re

from alcance_obra import SC, PESOS
from archivo import normalizar


_TITULO = re.compile(r"^(?:sub)?contrato\b")
_NO_VIGENTE = re.compile(
    r"\b(?:propuest[ao]|borrador|pendiente|anulad[ao]|sustituid[ao]|estimad[ao]|cotizacion|"
    r"sin firma|sin efecto|sin aprobar|no vigente|historica?|preliminar|hipotetic[ao])\b"
)
_CONTRATADO = re.compile(
    r"^(?:(?:se )?(?:sub)?contrat(?:aron|o)\b.*?\bpor|(?:el )?(?:valor|monto|importe|precio)"
    r"(?: total)? (?:contratado|del (?:sub)?contrato)(?: de| es de| asciende a)?|"
    r"(?:sub)?contrato(?: original)?(?: de .+? por| por| de)?)\s*[:=]?\s*$"
)
_AJENO = re.compile(r"\b(?:presupuesto|costo|saldo|anticipo|retencion|pago|abono|multa|no|si)\b")
_FOLIO = re.compile(r"\b(?:folio\s+)?([a-z]{1,8}-?\d{1,8})\b", re.I)
_DUDA = re.compile(
    r"\b(?:sin (?:respaldo|verificar|confirmar)|pendiente|por comprobar|no (?:consta|puedo|se|esta)|"
    r"falta (?:comprobar|verificar|confirmar)|desconocid[oa])\b"
)


def extraer(fila):
    """Sin inferir el importe desde un precio unitario, otra oración o metadatos del índice."""
    lugar = fila.get("ubicacion") or {}
    ref, folio = fila.get("fragmento"), fila.get("folio")
    if not (fila.get("tipo") == "acta" and re.fullmatch(r"memoria_obra:\d+", str(fila.get("fuente")))
            and isinstance(lugar, dict) and fila.get("partida") and folio and ref and lugar.get("ref") == ref
            and lugar.get("folio") == folio and fila.get("fecha_hecho") == lugar.get("corte")
            and lugar.get("corte") and not fila.get("truncado") and fila.get("estado") == "vigente"
            and fila.get("vigencia") == "revision_actual"):
        return
    titulo = normalizar(lugar.get("asunto") or "")
    cuerpo = normalizar(fila.get("contenido") or "")
    codigos = set(SC.findall(titulo))
    if (not _TITULO.search(titulo) or len(codigos) != 1 or _NO_VIGENTE.search(titulo+" "+cuerpo)
            or set(SC.findall(cuerpo)) - codigos):
        return
    importes = set()
    for frase in re.split(r"[;\n]|(?<=\.)\s+", cuerpo):
        frase = SC.sub("", frase).strip()
        monedas = list(PESOS.finditer(frase))
        if len(monedas) != 1 or _AJENO.search(frase):
            continue
        m = monedas[0]
        if not _CONTRATADO.fullmatch(frase[:m.start()]) or not re.fullmatch(
            r"(?:\s+clp)?(?:\s+netos?)?\.?", frase[m.end():]
        ):
            continue
        importes.add((m[1] or m[2]).replace(".", ""))
    if len(importes) == 1:
        return next(iter(codigos)).upper(), next(iter(importes))


def menciona(texto):
    return bool(SC.search(texto) or re.search(r"\bsubcontratos?\b", texto))


def comprobar(frase, candidatos, importe, moneda):
    """Exigir que fecha, partida, folio y código del importe citado pertenezcan a la misma fila."""
    contratos = {m.upper() for m in SC.findall(frase)}
    partidas = set(re.findall(r"\bpartida\s+([\w-]+)", frase))
    for codigo in SC.finditer(frase):
        if m := re.match(r"\s+(?:de|para)\s+([a-z][\w-]*)", frase[codigo.end():]):
            if m[1] not in {"clp", "la", "un", "una"}:
                partidas.add(m[1])
    folios = {m.upper() for m in _FOLIO.findall(SC.sub("", frase))}
    folios -= {"M2", "M3"} | {h.partida.upper() for _, h in candidatos}
    if (moneda != "clp" or len(contratos) != 1 or len(folios) != 1 or _DUDA.search(frase)
            or re.search(r"\b(?:usd|uf|eur|millones?|presupuesto|estimado|propuesto)\b", frase)):
        raise ValueError("Cita juntos el importe contratado en CLP, el código de subcontrato y su folio vigente.")
    return [(k, h) for k, h in candidatos if h.indicador == "subcontrato_clp"
            and re.fullmatch(r"/evidencias/\d+/contenido", h.ruta)
            and (not partidas or partidas == {h.partida.lower()})
            and h.orden in contratos and h.folio.upper() in folios
            and h.valor == importe.lstrip("$").replace(".", "")]


def pendiente(texto):
    return any(menciona(frase) and _DUDA.search(frase)
               for frase in re.split(r"[;\n]|(?<=\.)\s+", normalizar(texto)))
