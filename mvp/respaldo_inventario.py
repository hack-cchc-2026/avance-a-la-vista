"""Contraste del concepto, la unidad, la guía y las fuentes de cada saldo citado."""
import re

from alcance_obra import PARTIDA_W
import inventario
from lectura_acta import ENTERO

_FOLIO = re.compile(r"\b[a-z]{1,4}\d{2,}\b")
_REVISION = re.compile(r"\brevision(?: consultada)?\s*:?\s*(\d+)\b(?=\s*(?:[,.](?!\d)|$|[)\]]))")
_CONCEPTOS = {
    "precio_unitario_clp": r"precio|valor unitario|por (?:tonelada|unidad|kilo|metro)",
    "saldo_inicial": r"saldo inicial|existencia inicial",
    "recibido": r"recibid[ao]s?|recepciones|se recibieron|ingresaron|entraron|entro|ingreso",
    "patio": r"disponibles?|patio",
    "incorporado": r"incorporad[ao]s?",
    "merma_admisible": r"merma (?:admisible|admitida|permitida)",
    "previsto": r"previst[ao]s?|cubicacion",
    "salida_patio": r"salidas? (?:total(?:es)? )?del patio|salio del patio|salieron del patio|del patio sali(?:o|eron)",
    "exceso_inicial": r"exceso|excedente|exced(?:e|en|ia|io|ieron)|diferencia inicial|desvio inicial|por encima de lo previsto",
    "adicional": r"adicional(?:es)?|fuera del alcance",
    "segregado": r"segregad[ao]s?|segregacion|inmovilizad[ao]s?|jaula",
    "reserva": r"reservad[ao]s?|reserva|se (?:pidio|solicito)|solicitad[ao]s?",
    "despachado": r"despachad[ao]s?|despacho|salidas?|envio",
    "traslado_conciliado": r"traslad(?:o|ad[ao]s?)|conciliad[ao]s?|se (?:puede[n]? )?(?:conciliar|descontar)|"
                           r"recepcion en destino|recibid[ao]s? en destino",
    "pendiente": r"pendientes?|sin (?:aclarar|conciliar|justificar|explicar|respaldo)|por (?:aclarar|conciliar|"
                 r"justificar|explicar|investigar)|diferencia|saldo|quedan?|restan?|remanente|residual",
}
_ATRIBUCION = re.compile(
    r"\b(?:sustraccion|hurto|robo|sustrajeron|sustrajo|hurtaron|robaron|robadas?|sustraid[ao]s?|"
    r"perdida (?:real|confirmada|comprobada)|merma (?:real|medida|efectiva)|"
    r"(?:procede|aprueb[ao]|aprobar|aprobamos|autoriz(?:o|a|ada|ar|an|amos)) (?:la |una )?baja|"
    r"baja (?:esta |queda |fue )?(?:autorizada|aprobada|procede)|apruebala|autorizala|"
    r"(?:son|fueron) dos envios|"
    r"(?:dar|da|debe darse|doy) de baja|(?:cerrar|cierro|cierra) la auditoria)\b")
_NEGACION = re.compile(
    r"\b(?:(?:no|ni|evita|impide|descartar) (?:(?!(?:pero|aunque|y|sin embargo)\b)[a-z]+ ){0,8}|"
    r"(?:sin|falta) (?:(?:prueba|evidencia|indicio|respaldo)s? (?:de |para ))?)(?:un |una |la |el )?$")
_ACUSE = re.compile(
    r"\b(?:se (?:recibio|recibieron) en destino|(?:guia|carga) (?:ya )?recibida|hay (?:un )?acuse|"
    r"con (?:despacho (?:firmado )?y )?(?:el )?acuse|"
    r"acuse (?:recibido|confirmado)|(?:confirma|acredita|consta) (?:la )?recepcion|"
    r"(?:se puede|puedes|corresponde|debes|procede|puede) (?:ya )?descontar(?:se)?|descuenta el traslado)\b")
_PRUEBAS_TRASLADO = re.compile(r"\bcon despacho (?:firmado )?y (?:el )?acuse(?: de recepcion)?\b")
_ENUMERACION_NEGADA = re.compile(
    r"\bno (?:acredita|prueba|demuestra|confirma|implica) "
    r"(?:(?:una? )?(?:causa|sustraccion|perdida|robo|hurto|merma real), ){1,4}(?:una? )?$")
_REVISION_PREVIA = re.compile(
    r"\b(?:revisar|verificar|comprobar) (?:los )?(?:movimientos|comprobantes|antecedentes|documentos)"
    r"(?: y (?:los )?(?:comprobantes|movimientos|documentos))? antes de $")


def verificar_decision(texto):
    for m in _ATRIBUCION.finditer(texto):
        antes = texto[:m.start()]
        # Una pregunta por la competencia no equivale a ejercerla.
        if (m[0] == "autorizar la baja" and texto[m.end():].strip() == "?"
                and re.search(r"¿(?:quien|que documento|cual es el folio)\b[^.?!¿\n]{0,140} "
                              r"(?:puede|para) $", antes)):
            continue
        if m[0] == "cerrar la auditoria" and _REVISION_PREVIA.search(antes):
            continue
        if m[0] in ("merma real", "perdida real", "sustraccion", "robo", "hurto") and _ENUMERACION_NEGADA.search(antes):
            continue
        if re.match(r" no (?:esta|consta|se ha|se midio|se acredita)", texto[m.end():]):
            continue
        if not _NEGACION.search(antes) or re.search(r"\bdejar de $", antes):
            raise ValueError("La diferencia no acredita una causa, una merma real ni una autorización de baja.")


def _control_baja(frase, datos, mencionados):
    if not re.search(r"\bregistr(?:ar|a|en|es|amos) (?:(?:la|las|una) )?perdidas?\b", frase):
        return False
    if (not datos.get("control_baja") or mencionados - {datos["fuentes"]["criterio"]["folio"].lower()}
            or not re.search(r"\b(?:revisar|revisa|verificar|verifica|comprobar) (?:los )?movimientos externos y "
                             r"(?:la )?segregacion\b", frase)
            or not re.search(r"\b(?:antes de registrar (?:las )?perdidas|no registrar perdidas antes de revisar)\b", frase)
            or re.search(r"\b(?:sin|innecesari[ao]|ya|no(?! registrar perdidas antes de))\b", frase)):
        raise ValueError("Verifica el control previo a registrar pérdidas y cita el acta administrativa.")
    return True


def verificar_saldo(datos, hechos):
    """Un subtotal que cambia con el acuse necesita su saldo neto en el mismo balance."""
    campos = {h["indicador"] for h in hechos}
    if datos.get("traslado_conciliado") and "pendiente_antes_traslados" in campos and "pendiente" not in campos:
        raise ValueError("Además del subtotal previo a traslados, cita el saldo pendiente actual "
                         "del mismo balance en otra frase, con cantidad y unidad.")


def _concepto(frase, dinero, datos):
    # Los complementos de comparación no son otros saldos.
    # El despacho que documenta un traslado con acuse no es un segundo importe.
    # El acuse se comprueba antes, sobre las guías de la frase original.
    if re.search(r"\b(?:traslado|conciliad[oa]s?|se conciliaron)\b", frase):
        frase = _PRUEBAS_TRASLADO.sub("", frase)
    previo = re.search(r"\bantes de (?:descontar )?(?:los |el )?traslados?\b", frase)
    frase = re.sub(r"\b(?:sobre|frente a|respecto (?:a|de)) lo previsto\b", "", frase)
    frase = re.sub(r"\b(?:antes de recibir (?:la )?guia|(?:tras|despues de) (?:el |la )?(?:acuse|traslado)|"
                   r"antes de (?:descontar )?(?:los |el )?traslados?)\b", "", frase)
    campos = {k for k, patron in _CONCEPTOS.items() if re.search(rf"\b(?:{patron})\b", frase)}
    if "exceso_inicial" in campos:
        campos -= {"previsto", "pendiente"}
    if "salida_patio" in campos:
        campos -= {"patio", "despachado"}
        if "exceso_inicial" in campos:
            campos.discard("salida_patio")
    if "traslado_conciliado" in campos and "en destino" in frase:
        campos.discard("recibido")
    if "previsto" in campos and "con merma" in frase:
        campos.discard("merma_admisible")
    if "reserva" in campos:
        campos.discard("traslado_conciliado")
    if "saldo_inicial" in campos or (len(campos) > 1 and re.search(r"\b(?:quedan?|restan?)\b", frase)
                                    and not re.search(r"\b(?:pendientes?|diferencia|saldo)\b", frase)):
        campos.discard("pendiente")
    if len(campos) != 1:
        raise ValueError("Separa cada cantidad del inventario con un solo concepto y su propia cita.")
    campo = campos.pop()
    if previo and campo == "pendiente":
        campo = "pendiente_antes_traslados"
    if dinero and campo in ("pendiente", "exceso_inicial"):
        campo += "_clp"
    if dinero != campo.endswith("_clp") or campo not in datos:
        raise ValueError("Revisa la unidad o la valorización disponible del inventario.")
    return campo


def _recepcion_destino(frase, movimientos, con_guia):
    """El consolidado de ingresos de la obra no acredita la entrega de una guía."""
    recepcion = re.search(r"\b(?:recepcion|recibid[ao]s?|se recibio|se recibieron|recibio)\b", frase)
    if not recepcion:
        return frase
    destinos = {g["destino"] for g in movimientos}
    # Mirar solo el complemento de recepción. «En la reserva», «en el corte»
    # y otras preposiciones de la frase pueden referirse a otro concepto.
    antes, despues = frase[:recepcion.start()], frase[recepcion.end():]
    lugar = re.match(r"(?: \d+ [\w²]+)? en (?:la )?(?:obra )?([\w-]+(?: [\w-]+)*)", despues)
    if not lugar:
        lugar = re.search(r"\ben (?:la )?(?:obra )?([\w-]+(?: [\w-]+)*)[, ]+$", antes)
    if not lugar and recepcion[0] == "recibio":
        lugar = re.fullmatch(r"(?:- )?(?:la obra )?([\w-]+(?: [\w-]+)*)", antes.strip())
    destino = False
    if lugar:
        nombre = lugar[1]
        if not re.match(r"(?:origen|obra de origen|de origen|total|patio|bodega)\b", nombre):
            # Una obra nombrada solo puede respaldarse con sus propias guías.
            limite = (r"(?=$| (?:acreditada|confirmada|correspondiente|mediante|sigue|fue|es|esta|no|por|con|se|"
                      r"sin|de|del|segun|pendiente|\d+)\b)")
            opciones = {"destino", "receptora"}
            if len(destinos) == 1:
                obra, = destinos
                opciones.update((obra, "destino " + obra))
            if not any(re.match(re.escape(lugar) + limite, nombre) for lugar in opciones):
                raise ValueError("Indica la recepción en destino sin añadir otra obra o mezclar conceptos.")
            destino = True
    if not (destino or con_guia):
        return frase
    if not movimientos or any(g["estado"] != "recibida" for g in movimientos):
        if (_NEGACION.search(frase[:recepcion.start()])
                or re.match(r" (?:en [\w -]+? )?(?:no |pendiente|sin |por confirmar)", frase[recepcion.end():])):
            return frase
        if re.search(r"\b(?:recibio|se recibieron|recibid[ao]s?|acreditada|confirmada|consta)\b", frase):
            raise ValueError("Falta el acuse del destino para acreditar la recepción.")
    return frase[:recepcion.start()] + "traslado" + frase[recepcion.end():]


def indicadores(texto, datos, patron_numero, patron_fecha):
    if datos.get("estado") != "conciliado":
        if patron_numero.search(texto) or re.search(r"\b(?:baja|perdidas)\b", texto):
            raise ValueError("Aún no hay un balance de inventario comprobado.")
        return
    folios = {f["folio"].lower() for f in datos["fuentes"].values()}
    for frase in re.split(r"[;\n]|(?<=\.)\s+", texto):
        guias = {x.upper() for x in inventario.GUIA.findall(frase)}
        for patron, admisibles in ((inventario.GUIA, datos["guias"]), (inventario.NC, [datos["nc"]]),
                                   (inventario.ORDEN, [datos.get("orden")]), (PARTIDA_W, [datos["partida"]])):
            if any(x.upper() not in admisibles for x in patron.findall(frase)):
                raise ValueError("Usa el identificador respaldado por el balance de la partida.")
            frase = patron.sub(" ", frase)
        mencionados = set(_FOLIO.findall(frase)) - {datos["partida"].lower()}
        if mencionados - folios:
            raise ValueError("El folio no corresponde al balance citado.")
        fechas = {f["corte"] for f in datos["fuentes"].values() if f["folio"].lower() in mencionados}
        indicadas = set(patron_fecha.findall(frase))
        if indicadas - (fechas or {datos["corte"]}):
            raise ValueError("La fecha no corresponde al corte o al folio citado.")
        # La revisión de la obra es un localizador, no una cantidad de material.
        for revision in _REVISION.findall(frase):
            if str(datos.get("fuente", {}).get("revision")) != revision:
                raise ValueError("La revisión no corresponde a la obra consultada.")
        frase = _REVISION.sub("", patron_fecha.sub("", frase))
        if _control_baja(frase, datos, mencionados):
            if patron_numero.search(frase):
                raise ValueError("Separa el control de baja de las cantidades del balance.")
            yield "control_baja"
            continue
        movimientos = [datos["guias"][g] for g in guias] if guias else list(datos["guias"].values())
        if not movimientos or any(g["estado"] != "recibida" for g in movimientos):
            for m in _ACUSE.finditer(frase):
                if not _NEGACION.search(frase[:m.start()]) and not re.match(r" 0\b", frase[m.end():]):
                    raise ValueError("La reserva y la salida por sí solas no acreditan recepción del destino.")
        frase = _recepcion_destino(frase, movimientos, guias)
        numeros = list(patron_numero.finditer(frase))
        if not numeros:
            continue
        if re.search(r"\bbaja\b", frase) and not re.search(r"\b(?:exceso|diferencia|saldo|pendiente)\b", frase):
            raise ValueError("Separa la recomendación de baja de las cifras. Distingue el exceso inicial "
                             "del saldo pendiente y cita cada medida con su unidad.")
        if re.search(r"\b(?:miles|millones?|mil|usd|eur|no quedan?|no es de|no se recibieron)\b|%", frase):
            raise ValueError("Usa cifras enteras del inventario con su unidad o CLP, sin abreviar ni negar la cifra.")
        vistos = set()
        for m in numeros:
            token = m[0]
            dinero = "$" in token or bool(re.search(r"\bclp\s*$", frase[:m.start()])
                                           or re.match(r"\s*clp\b", frase[m.end():]))
            if (dinero in vistos or not re.fullmatch(rf"[−-]?\$?{ENTERO}", token)
                    or not dinero and not re.match(rf"\s*{inventario.unidad_patron(datos['unidad'])}\b", frase[m.end():])):
                raise ValueError("Separa las cifras y usa la unidad de la partida o CLP.")
            vistos.add(dinero)
            campo = _concepto(frase, dinero, datos)
            origenes = inventario.origenes(datos, campo)
            if mencionados - {f["folio"].lower() for f in origenes}:
                raise ValueError("El folio no respalda ese concepto del inventario.")
            if indicadas and indicadas != {max(f["corte"] for f in origenes)}:
                raise ValueError("Revisa la fecha en que se acreditó ese saldo.")
            if campo == "traslado_conciliado" and datos[campo] and mencionados:
                acuses = {f["folio"].lower() for k, f in datos["fuentes"].items() if k.startswith("acuse_")}
                if not acuses.intersection(mencionados):
                    raise ValueError("La guía de salida requiere el folio del acuse para acreditar un traslado.")
            valor = int(token.replace(".", "").replace("$", "").replace("−", "-"))
            if valor != datos[campo]:
                raise ValueError(f"Revisa el importe o cantidad de {campo} en la conciliación.")
            if guias and campo in ("despachado", "traslado_conciliado"):
                if inventario.cantidad_guias(datos, campo, guias) != valor:
                    raise ValueError("El importe agregado no corresponde a la guía citada.")
            yield campo
