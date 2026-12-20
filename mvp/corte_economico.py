"""Cálculos de solo lectura sobre la ficha guardada en un corte de la obra autorizada."""

import json
from datetime import date

import evolucion
from obras import exigir, numero, validar


DESCRIPCION = (
    "Motor de ficha económica de la obra completa por fecha o número de corte. "
    "Elige fecha (AAAA-MM-DD) o numero (ordinal desde 1), nunca ambos. "
    "En la ficha, los totales económicos por corte corresponden a la obra completa. "
    "La partida seleccionada en la interfaz es contexto, no restringe una suma global. "
    "Si el usuario o el hilo piden solo una partida no uses los totales de obra. "
    "Declara expresamente el alcance de obra en el resultado. Para un corte específico "
    "usa una meta historica=true sin partida y como identificador la fecha ISO o el ordinal en dígitos. "
    "Indicadores CLP: costo_registrado_clp, costo_pendiente_clp, costo_directo_clp "
    "(suma registrado y pendiente, sin gastos generales), gastos_generales_clp, "
    "costo_total_clp, contrato_clp, utilidad_clp (contrato menos costo total con gastos generales). "
    "Cita el indicador resultante y sus operandos con el corte. No simules ni extrapoles."
)


def ficha_corte(con, fuente, *, fecha=None, numero_corte=None):
    exigir((fecha is None) != (numero_corte is None), "Indica la fecha o el número de corte.")
    if fecha is not None:
        exigir(isinstance(fecha, str) and date.fromisoformat(fecha).isoformat() == fecha,
               "Fecha de corte inválida.")
    else:
        numero(numero_corte, 1)

    oid = fuente["obra"]
    cortes = (c for c in evolucion.serie(con, oid) if c["revision"] <= fuente["revision"])
    elegido = next(((i, c) for i, c in enumerate(cortes, 1)
                    if i == numero_corte or (fecha is not None and c["fecha"] == fecha)), None)
    if not elegido:
        return None

    ordinal, corte = elegido
    revision = corte["revision"]
    fila = con.execute(
        """SELECT cambios.contenido, memoria_obra.id FROM cambios JOIN memoria_obra
           ON memoria_obra.obra=cambios.obra AND memoria_obra.revision=cambios.revision
           AND memoria_obra.tipo='programa'
           WHERE cambios.obra=? AND cambios.revision=?""", (oid, revision)
    ).fetchone()
    exigir(fila is not None, "No hay programa verificable en el corte.")
    ficha = validar(json.loads(fila[0]))
    return ficha, {
        "fuente": dict(fuente, tipo=corte["origen"], revision=revision, evento=fila[1]),
        "corte": corte["fecha"],
        "numero_corte": ordinal,
        "vigencia": "historica" if revision < fuente["revision"] else "revision_actual",
    }


def calcular(con, fuente, *, fecha=None, numero_corte=None):
    resultado = ficha_corte(con, fuente, fecha=fecha, numero_corte=numero_corte)
    if not resultado:
        return {"falta": "No hay ficha registrada para ese corte. Verifica la fecha o su número."}
    ficha, origen = resultado
    registrado = sum(p["real"] for p in ficha["partidas"])
    pendiente = sum(p["pendiente"] for p in ficha["partidas"])
    return {
        **origen,
        "alcance": "obra completa",
        "moneda": "CLP",
        "costo_registrado_clp": registrado,
        "costo_pendiente_clp": pendiente,
        "costo_directo_clp": registrado + pendiente,
        "gastos_generales_clp": ficha["generales"],
        "costo_total_clp": ficha["costo"],
        "contrato_clp": ficha["contrato"],
        "utilidad_clp": ficha["utilidad"],
    }
