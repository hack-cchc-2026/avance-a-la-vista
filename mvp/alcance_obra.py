"""Contrato de las metas de obra propia. El agente interpreta, el servidor verifica los supuestos."""

import re
from datetime import date

from archivo import normalizar


GUIA = """Para metas numéricas incluye el indicador y la unidad conocida. Si se solicitó una
fecha concreta usa fecha ISO. Reserva folio para el folio del documento. El código de una
no conformidad, una orden o un subcontrato va en identificador. Una pregunta por el alcance
de un acta, incluida una posible exclusión de cantidades, puede resolverse con la propia acta.
Para equipo y horas de un parte de personal usa una sola meta consultar_parte_personal,
partida, fecha ISO exacta, historica=true, indicador horas_turno y unidad horas. El equipo es
parte de esa misma medición. No lo infieras de la dotación ni de la semana anterior.
Para cantidades validadas a una fecha usa consultar_avance_corte con indicador validado,
partida, fecha ISO e historica=true. Cita valor, unidad y fecha. Distingue instalación y aceptación.
Para explicar una diferencia entre cantidades declaradas e instaladas, identifica al emisor
y el paradero documentado en buscar_grail. Contrasta declarado e instalado por separado.
Si un parte individualiza puntos sin montaje en taller, su recuento es en_taller en buscar_grail.
Solo añade una meta de medición si se pide una cantidad. El campo estado es un
filtro previo sobre un hecho estructurado, por ejemplo una medición aceptada. Si se pregunta
por el contenido de un documento, su alcance, el resultado de un cierre o si hubo recepción,
ese resultado es una incógnita. En esas metas cualitativas omite estado e indicador. Busca el
documento por su identificador y cita por separado cada conclusión y sus límites.
Omite filtros desconocidos. El valor total de un subcontrato exige una meta con
indicador subcontrato_clp, la partida y solo buscar_grail. Busca el contrato y su código en
las actas. Ni presupuesto ni pagos acreditan el importe contratado.
El precio por unidad de ese subcontrato es precio_unitario_clp de conciliar_estado_pago,
en CLP por unidad física de la ficha. Al retomar el contrato, vuelve a consultar la partida.
Para una hipótesis añade en condicion la frase literal de la petición que cambia el escenario.
Un cierre o ficha acredita su proyección registrada, no cuánto resultaría bajo otros supuestos.
Para simular_programa se requiere una meta exclusiva con partida, indicador y objeto programa
con dias y texto_dias, cita literal de la duración total en días. Si cambia el costo pendiente,
incluye pendiente_clp y texto_pendiente con el importe literal. Nunca deduzcas una duración
de una fecha, una urgencia o el momento de ejecución. Si el supuesto no se puede representar
con las fuentes disponibles pide aclaración. No sustituyas un escenario económico por uno de plazo.
Para conciliar calidad en m² usa conciliar_retrabajo si está disponible. El saldo de
observaciones abiertas es retrabajo_pendiente y la previsión de reparación es costo_retrabajo_clp.
Usa costo_observado_clp para reparar todo lo observado a tarifa base, aun si hubo reinspección.
Para distribución por superficie usa observado_lote_pct con identificador de lote, unidad %,
observado_lote del mismo lote y observado global. Pasa lote en la consulta. Para porcentaje de
aceptación usa aceptado_pct (%) sobre instalado. Separa correccion_declarada del instalador y
recibido_adicional de la inspección. No atribuyas causa a lotes o procedimientos.
Para identificar un lote fuera del muestreo usa buscar_grail con indicador lote_sin_muestras,
sin unidad. Busca registros de recepción de muestras del laboratorio. El resultado de
un ensayo y las entradas de bodega no acreditan que otro lote quedara excluido.
La holgura del programa y el margen entre dos fechas de suministro son medidas distintas.
Si ambas medidas son posibles, pregunta a cuál se refiere antes de medir.
Para balances de materiales, conciliar_inventario ya cruza las actas de la partida.
Usa salida_patio para el total que salió, previsto para la cubicación con merma admisible,
exceso_inicial para lo que excede lo previsto y pendiente para la diferencia sin aclarar
con el respaldo vigente. Al evaluar si un recuento resuelve la diferencia usa pendiente.
Para evaluar una baja usa conciliar_inventario con los indicadores pendiente para el saldo
y control_baja para la regla administrativa, sin unidad. Contrasta la cantidad consultada
con exceso_inicial si procede. Investiga
la identidad de un autorizante solo si se solicita. Una recomendación no ejecuta una baja.
Usa la unidad física de la ficha para cantidades de esa partida. Si la desconoces omite unidad.
Reserva pendiente_antes_traslados para una solicitud explícita de ese subtotal. Si todavía falta
una guía o un acuse, el saldo actual sigue siendo pendiente. Para importes usa exceso_inicial_clp o pendiente_clp. Para decidir
si descontar un traslado comprueba traslado_conciliado. Una salida se mide con despachado.
Al preguntar cuánto sigue pendiente antes de recibir una guía o un acuse, comprueba el
saldo vigente con conciliar_inventario, partida e indicador pendiente (pendiente_clp para
un importe). Conserva en condicion la frase temporal literal. No simules un movimiento.
Para una solicitud de traslado o reserva de camión usa reserva de conciliar_inventario.
Para verificar si la obra de destino recibió un traslado (también al retomar una reserva
o guía de despacho), usa conciliar_inventario y traslado_conciliado. El indicador recibido
es el ingreso acumulado en origen. GD- es identificador de guía, distinto del folio del acta.
El motor obtiene las guías, el acuse y el recuento. Omite los filtros que no se hayan dado.
Para investigar una diferencia tras un movimiento, el propio balance contiene los
comprobantes, el saldo pendiente y las alertas para orientar la revisión. Usa buscar_grail
además si se pregunta por el contenido documental específico.
Para conciliar cambios de alcance, adicionales, órdenes y minutas usa conciliar_cambios.
Para consultar cuándo se pagará un cambio verifica primero en conciliar_cambios el
respaldo de formalización y si permite acreditar un vencimiento. Usa una meta cualitativa
con el código del cambio en identificador. Un corte o una ejecución no fijan fecha de pago.
Los códigos CC- identifican cambios de alcance. Si una continuación pide un listado
de asuntos abiertos, amplía el alcance a todos los cambios de la partida.
Para el efecto entre órdenes, sustitución de planos o requisito para reconocer ingreso,
consulta las relaciones documentales de conciliar_cambios con una meta cualitativa,
sin indicador. Mantén los códigos comparados en el objetivo, sin combinarlos en un filtro.
Para un listado de pendientes contractuales
usa regularizar_clp en CLP sin identificador. Es un desglose de todos los saldos abiertos.
Su escenario incluye ejecutar todos los cambios previstos hoy, sin condicion ni programa.
Usa descubierto_clp para costos sin cobertura y utilidad_proyectada_clp para el cierre.
Si se pregunta por el total sin cobertura con una orden incorporada al corte, usa
descubierto_clp sin identificador. Conserva la orden en el objetivo. Solo un cambio CC-
restringe ese saldo a un cambio individual. El ingreso de una orden es ingreso_orden_clp.
Para priorizar la formalización de trabajos ya ejecutados usa conciliar_cambios con
ejecutado_sin_cobertura_clp en CLP. El saldo proyectado incluye también presupuestos.
Si no se conoce el código, omite identificador. El folio de ejecución permite ampliar en GRAIL.
Para comparar despachos, ventanas y condiciones de suministro usa comparar_despachos.
Si se pide el costo de cada día adicional, investiga tarifa_diaria_clp, unidad CLP/día,
para la extensión por atraso final. Distingue esa tarifa del costo de una alternativa.
Para priorizar ofertas por costo usa una meta de comparar_despachos con indicador
menor_costo, sin unidad. Ya compara los costos incrementales totales y muestra los requisitos
al corte. No presupongas qué ofertas existen. Añade una meta por alternativa solo si el
usuario la pide expresamente. El atraso proyectado del expreso es atraso_expreso_dias,
unidad días. Su costo con extensión incluida es expreso_clp.
El atraso del plan parcial es atraso_parcial_dias en días. Es una proyección documentada
si se cumple la segunda entrega, distinta del atraso_neto_dias del envío único.
El historial de pedidos está en comparar_despachos. Para contar retrasos de la serie usa
entregas_tardias, unidad entregas, sin historica (es el informe vigente de pedidos previos).
El tamaño de la serie entregas_observadas ya acompaña al recuento. Basta la meta del
recuento salvo que el usuario pida el total explícitamente.
Para el desfase de un compromiso frente a la salida prevista contrasta desfase_dias,
holgura_suministro_dias y atraso_neto_dias como metas distintas. Usa el contexto
de la conversación para distinguir una entrega del proveedor de la holgura del programa.
Las condiciones para emitir una orden de reemplazo y para optar por varios viajes
son metas cualitativas de comparar_despachos. La herramienta ya contrasta sus actas.
Si se pide qué documentación exigir a un interlocutor, identifica en buscar_grail
sus gestiones, los controles y los comprobantes que faltan en la partida seleccionada.
En logística consulta también reservas, traslados y controles administrativos.
Puedes investigar antes de pedir precisiones. Distingue pedir un respaldo de ejecutar una acción.
Los costos de esperar, expreso, sustitución y parcial son escenarios documentados, no
requieren condicion ni programa. Para preguntas por confirmación de entrega omite indicador.
En estados de pago usa conciliar_estado_pago con la partida. El motor ya consulta las actas,
el protocolo, el mandato y los pagos. Para el cobro solicitado por el contratista en el
período usa cobro_clp en CLP. El monto nuevo respaldado o a elevar a jefatura es
respaldado_clp. El adelanto frente al cobro completo es expuesto_clp, incluso al actualizar
un acta. Es un resultado incorporado en el motor, omite condicion y programa. Para decidir
sobre un desembolso verifica respaldado_clp. Para abonos efectivos usa pagado_clp.
Para averiguar si se pagó lo aceptado contrasta aceptado_clp, pagado_clp y saldo_clp
con conciliar_estado_pago, en CLP. La unidad física de la partida no mide transferencias.
No hace falta conocer el número de acta para consultar la vigente. El número del acta ITO
pertenece al objetivo, no equivale al folio del documento."""

AUDITORIA = """Distingue importe contractual, presupuesto de partida, costo y pago.
subcontrato_clp acredita el valor total con el documento del contrato. Para el valor por
unidad, conciliar_estado_pago ya divide el total por la cantidad contratada y aporta el
folio en precio_unitario_clp. No exijas otra meta por el total. El código y el folio son datos de
procedencia que se buscan al ejecutar, no filtros que el usuario deba conocer de antemano.
La moneda del indicador es la unidad del registro. No implica asumir un importe.
Las fechas de suministro y la red de actividades definen holguras diferentes.
Un seguimiento sobre fechas de proveedor e inspección se refiere al suministro.
Si el historial trata saldos contractuales o un cambio CC- y se pide un resumen, incluye
todos los saldos de la partida, sin restringirlos al último código del hilo.
Las peticiones de antecedentes a un tercero se pueden investigar en las actas de
la partida aun sin código de orden. Busca antes de pedir aclaración al usuario.
Las condiciones de las ofertas y los pedidos anteriores figuran en comparar_despachos.
El costo por día adicional se puede investigar como tarifa_diaria_clp con comparar_despachos
antes de pedir un desglose. Para un lote sin muestras busca constancia expresa en
buscar_grail con lote_sin_muestras antes de solicitar un nuevo informe.
Para priorizar, menor_costo ya contrasta las alternativas documentadas. No exijas cotizar
una modalidad que ni el usuario ni los antecedentes han identificado.
El plan de despacho parcial tiene su propio atraso_parcial_dias, sin simular el programa.
Solicita aclaración si falta el referente y comprueba que se use la fuente adecuada.
Comprueba que la meta preserve todo supuesto
del usuario. El cierre observado no responde a una hipótesis. Una simulación necesita duración
total explícita, misma partida y mismos costos. No interpretes una fecha como una duración.
Si no existe un modelo para lo solicitado, aclara qué escenario o respaldo falta.
La conciliación de inventario obtiene de las actas la diferencia inicial, la pendiente
y el traslado con acuse. Para evaluar una baja basta contrastar la cantidad, el saldo
y el criterio administrativo incluidos en ese balance, sin atribuir autoridad.
Comprueba la recepción de traslados con traslado_conciliado,
incluso en contrapreguntas sobre reservas o guías. Un saldo de material por aclarar es distinto de un costo pendiente.
La fase previa a recibir una guía o un acuse puede acotar el saldo pendiente vigente.
La conciliación comprueba esa fase. No exijas un programa para esa lectura.
El motor solo usa los respaldos vigentes, sin requerir que el usuario conozca sus folios.
conciliar_cambios ya proyecta todos los cambios documentados con órdenes vigentes.
También contrasta la formalización del cambio con la bitácora. Comprobar el límite
de ese respaldo para fijar una fecha de pago no requiere simular un desembolso.
También identifica relaciones documentales y desglosa todos los cambios por regularizar.
Una meta regularizar_clp cubre el conjunto, sin exigir al usuario los códigos por adelantado.
Esa proyección económica no requiere simular días ni asumir cambios en el precio.
La conciliación del estado de pago incluye los documentos de GRAIL, sus operaciones y
la autoridad de decisión. Para comparar aceptación y pago usa los acumulados y saldo
en CLP de conciliar_estado_pago, aunque la partida se mida en unidades físicas.
Resuelve el monto respaldado, el adelanto si se paga todo,
los protocolos y los abonos vigentes con la partida. El adelanto económico expuesto_clp
está calculado por el motor para el cobro completo, sin requerir programa ni condicion.
Si se plantea cambiar el precio, la aceptación o los abonos, o simular un desembolso
parcial, pide aclaración. El motor solo usa valores documentados."""

LITERAL = {"type": "string", "minLength": 1, "maxLength": 180}
PROGRAMA = {
    "type": "object", "additionalProperties": False, "required": ["dias", "texto_dias"],
    "properties": {
        "dias": {"type": "integer", "minimum": 1, "maximum": 3650},
        "pendiente_clp": {"type": "integer", "minimum": 0, "maximum": 10**12},
        "texto_dias": LITERAL, "texto_pendiente": LITERAL,
    },
}
CAMPOS = {"unidad": 30, "fecha": 10, "estado": 48, "folio": 32, "condicion": 180}
DIAS = re.compile(r"(?<![\w.,+−-])(\d{1,4}|un|uno|una)\s+dias?\b")
IMPORTE = r"(?:\d{1,3}(?:\.\d{3})+|\d{1,15})"
PESOS = re.compile(rf"(?<![\w.,+−-])(?:(?:clp\b|\$)\s*({IMPORTE})(?!\w|[.,]\d)|({IMPORTE})\s*clp\b)")
SC = re.compile(r"(?<![\w-])sc-[a-z0-9]+(?:-[a-z0-9]+)*(?![\w-])", re.I)
NC = re.compile(r"(?<![\w-])nc-\d+(?![\w-])", re.I)
PARTIDA_W = re.compile(r"(?<![\w-])w\d+-\d+(?![\w-])", re.I)
VALOR = re.compile(r"\b(?:valor|precio|importe|monto|total|cuantia|cuanto vale)\b")
SUPUESTO = re.compile(
    r"\b(?:si (?:se |el |la |los |las |hoy )?\w+|suponiendo|hipotetic[oa]|simulad[ao]|"
    r"simulacion|ejecutando|cerrariamos|quedaria|resultaria|bajo el supuesto|de ejecutarse)\b"
)
CAMBIO_PAGO = re.compile(
    r"\b(?:suponiendo|hipotetic[oa]|simulad[ao]|simulacion|bajo el supuesto|"
    r"(?:si |al )(?:se )?(?:cambi|aument|disminu|redu|modific|reemplaz|vari)\w*|"
    r"(?:otro|nuevo|distinto) precio|(?:pagar|desembolsar|abonar|paga|desembolsa) "
    r"(?:parcialmente|solo|la mitad|una parte|un porcentaje))\b|\d\s*%"
)


def subcontrato(meta):
    """Restringir también una meta antigua sin indicador, aunque se proponga otra herramienta."""
    # El precio unitario tiene su propia operación con respaldo contractual.
    # Mencionar el mismo SC en el seguimiento no implica repetir la meta del total.
    if (meta.get("indicador") == "precio_unitario_clp" and meta.get("partida")
            and meta["herramientas"] == ["conciliar_estado_pago"]):
        return False
    texto = normalizar(meta["objetivo"])
    return meta.get("indicador") == "subcontrato_clp" or (
        bool(re.search(r"\bsubcontratos?\b", texto) or SC.search(texto))
        and bool(VALOR.search(texto))
        and not re.search(r"\b(?:abonos?|pagado|pago|facturado|por pagar|saldo|respaldado|expuesto)\b", texto)
    )


def saldo_previo(meta):
    """Fase documental de un saldo vigente. El conciliador debe confirmar que aún no hay acuse."""
    return bool(meta.get("herramientas") == ["conciliar_inventario"]
            and meta.get("partida") and not meta.get("historica") and not meta.get("programa")
            and not SUPUESTO.search(normalizar(meta["objetivo"]))
            and meta.get("indicador") in ("pendiente", "pendiente_clp")
            and re.fullmatch(r"antes de recibir (?:(?:la|una) guia|(?:el|un) acuse(?: de recibo)?)",
                             normalizar(meta.get("condicion", ""))))


def hipotesis(meta):
    if meta.get("programa") or (meta.get("condicion") and not saldo_previo(meta)):
        return True
    objetivo = normalizar(meta["objetivo"])
    if meta.get("herramientas") == ["conciliar_cambios"]:
        return bool(CAMBIO_PAGO.search(objetivo))
    if meta.get("herramientas") == ["comparar_despachos"]:
        # Las alternativas y sus supuestos ya están documentados. No variar sus parámetros.
        return bool(re.search(r"\b(?:cambi|modific|aument|redu|vari)\w* (?:el |la )?(?:recargo|precio|tarifa|atraso)", objetivo))
    if meta.get("herramientas") == ["conciliar_estado_pago"]:
        # El cobro íntegro ya tiene exposición calculada. «Si» también introduce
        # preguntas indirectas por hechos y decisiones, sin alterar la operación.
        return bool(CAMBIO_PAGO.search(objetivo))
    # Defensa sobre la descripción de la meta incluso si se omite el supuesto estructurado.
    return (meta.get("indicador", "").endswith("_clp")
            and bool(SUPUESTO.search(objetivo)))


def sintaxis(programa, publico):
    if (not isinstance(programa, dict)
            or not set(PROGRAMA["required"]) <= programa.keys() <= PROGRAMA["properties"].keys()):
        return False
    for k, v in programa.items():
        if k.startswith("texto_"):
            if not publico(v, 180):
                return False
        elif type(v) is not int or not PROGRAMA["properties"][k]["minimum"] <= v <= PROGRAMA["properties"][k]["maximum"]:
            return False
    return True


def parametros(meta):
    programa = meta.get("programa", {})
    if not meta.get("partida") or not programa.get("dias") or meta["herramientas"] != ["simular_programa"]:
        return None
    args = dict(partida=meta["partida"], dias=programa["dias"])
    if "pendiente_clp" in programa:
        args["pendiente_clp"] = programa["pendiente_clp"]
    return args


def literal_completo(literal, pregunta):
    # «7 días» no es el supuesto expresado en «17 días», «1,7 días» ni «-7 días».
    return bool(literal and re.search(r"(?<![\w.,+−-])" + re.escape(literal.strip()) + r"(?!\w|[.,]\d)",
                                     pregunta, re.IGNORECASE))


def escenario_valido(meta, solicitud, datos):
    args = parametros(meta)
    return bool(args and solicitud["argumentos"] == args
                and datos.get("partida") == args["partida"] and datos.get("duracion_dias") == args["dias"]
                and ("pendiente_clp" not in args or datos.get("pendiente_clp") == args["pendiente_clp"])
                and isinstance(datos.get("simulacion"), dict))


def revisar(meta, pregunta):
    """Comprobar citas del mensaje antes de ejecutar, sin inferir valores desde el documento."""
    if meta.get("fecha"):
        try:
            if date.fromisoformat(meta["fecha"]).isoformat() != meta["fecha"]:
                return "Indica una fecha ISO válida."
        except ValueError:
            return "Indica una fecha ISO válida."
    if "consultar_parte_personal" in meta["herramientas"]:
        if (not meta.get("partida") or meta.get("indicador") != "horas_turno" or not meta.get("fecha")
                or meta["fecha"] not in pregunta):
            return "Para el parte indica partida, horas_turno y la fecha ISO solicitada."
    if "consultar_avance_corte" in meta["herramientas"]:
        fechas = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", pregunta)
        if (not meta.get("partida") or meta.get("indicador") != "validado" or not meta.get("fecha")
                or (fechas and meta["fecha"] not in fechas)):
            return "Para avance de corte indica partida, indicador validado y la fecha ISO solicitada."
    if subcontrato(meta) and (meta["herramientas"] != ["buscar_grail"] or
                              meta.get("indicador") != "subcontrato_clp" or not meta.get("partida")):
        return "El importe del subcontrato exige subcontrato_clp y su propia acta en buscar_grail."
    if saldo_previo(meta):
        if not literal_completo(meta["condicion"], pregunta):
            return "Indica la fase de recepción tal como aparece en la consulta."
    elif meta.get("condicion", "").casefold() not in pregunta.casefold():
        return "La condición debe citar el mensaje actual."
    if not hipotesis(meta) and "simular_programa" not in meta["herramientas"]:
        return ""
    args = parametros(meta)
    if not args or not meta.get("indicador"):
        return "El cierre no acredita esa hipótesis. Precisa el alcance y solicita los supuestos faltantes."
    p = meta["programa"]
    literal = p.get("texto_dias", "")
    dias = DIAS.findall(normalizar(literal))
    if (not literal_completo(literal, pregunta) or len(dias) != 1
            or (int(dias[0]) if dias[0].isdigit() else 1) != args["dias"]):
        return "Falta una duración total en días explícita en la solicitud."
    if "texto_pendiente" in p or "pendiente_clp" in p:
        literal = p.get("texto_pendiente", "")
        importes = [int((a or b).replace(".", "")) for a, b in PESOS.findall(normalizar(literal))]
        if not literal_completo(literal, pregunta) or importes != [p.get("pendiente_clp")]:
            return "El costo pendiente debe coincidir con el monto explícito en CLP."
    return ""
