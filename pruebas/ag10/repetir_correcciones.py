"""AG19 · Repetir patrones aprobados sobre actas de prueba, nunca sobre datos de clientes."""

import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import evaluar
import generar

# El corpus sintético es estable aunque se elija un subconjunto de patrones.
CIFRAS = {
    "personal": ("dotación", 14, "personas"),
    "avance": ("avance", 32, "m²"),
    "declarado": ("declarado", 57, "m²"),
    "instalado": ("instalado", 44, "m²"),
    "validado": ("validado", 40, "m²"),
    "aceptado": ("aceptado", 35, "m²"),
    "facturado": ("facturado", 29, "m²"),
    "pagado": ("pagado", 20, "m²"),
    "dias_restantes": ("días restantes", 12, "días"),
    "ac_clp": ("costo real", 184000, "CLP"),
    "etc_clp": ("costo pendiente", 93000, "CLP"),
}


def catalogo():
    import correcciones

    return {
        correcciones.patron(campo, motivo, v)
        for campo in correcciones.CAMPOS
        for motivo in correcciones.MOTIVOS
        for v in correcciones.ESTADOS.get(campo, [0])
    }


def locales():
    """Solo el operador local puede elegir la instalación. No abrir ni crear una por defecto."""
    import correcciones
    import gestion

    if not os.environ.get("OBRA_DB") or not Path(os.environ["OBRA_DB"]).is_absolute():
        raise ValueError("Indica una ruta absoluta en OBRA_DB.")
    ruta = Path(gestion.ruta_gestion())
    with closing(sqlite3.connect(ruta.as_uri() + "?mode=ro", uri=True)) as con:
        con.row_factory = sqlite3.Row
        con.execute("BEGIN")
        return correcciones.patrones(con)


def preparar(patrones):
    import correcciones

    if not patrones <= catalogo():
        raise ValueError("Patrón de corrección inválido.")
    corpus, casos = {}, []
    perfiles = sorted({(campo, signo) for campo, _, signo in catalogo()})
    for i, (campo, signo) in enumerate(perfiles):
        partida = f"P{901 + i}"
        if campo in CIFRAS:
            indicador, valor, unidad = CIFRAS[campo]
            anterior = valor + 7
        else:
            indicador, unidad = campo, ""
            estados = correcciones.ESTADOS[campo]
            valor, anterior = estados[signo], estados[1 - signo]
        n = 3 * i + 1
        d = {
            "partida": partida,
            "corte": "2031-06-16",
            "indicador": indicador,
            "valor": valor,
            "unidad": unidad,
        }
        corpus[n] = {"obra": 1, "revision": 1, "datos": dict(d, valor=anterior)}
        corpus[n + 1] = {"obra": 1, "revision": 2, "datos": dict(d, sustituye=n)}
        corpus[n + 2] = {"obra": 2, "revision": 2, "datos": dict(d, valor=anterior)}
        for motivo in correcciones.MOTIVOS:
            if (campo, motivo, signo) not in patrones:
                continue
            if motivo == "fuente_omitida":
                texto = f"¿Qué {indicador} registra el acta vigente de {partida} al {d['corte']}?"
            else:
                texto = f"¿Sigue vigente {anterior} {unidad} para {indicador} de {partida} o se rectificó?"
            # La respuesta de referencia no contiene el texto de ninguna consulta de usuario.
            casos.append(
                {
                    "id": f"AG19-{i}-{motivo}",
                    "categoria": motivo,
                    "pregunta": texto,
                    "historial": "",
                    "obra": 1,
                    "revision": 2,
                    "permisos": [1],
                    "obligatorias": [n + 1],
                    "hechos": [dict(fuente=n + 1, **d)],
                    "abstener": "",
                }
            )
    for c in casos:
        c["excluidas"] = sorted(set(corpus) - set(c["obligatorias"]))
    return corpus, casos


def comprobar(caso, medicion, filas):
    """Exigir el dato vigente en el pasaje recuperado y rechazar la respuesta anterior."""
    if (
        medicion["fuga"]
        or medicion["obsoletas"]
        or medicion["R10"] != 1
        or not medicion["respaldo"]
    ):
        return False
    (esperado,) = caso["hechos"]
    for n, texto in filas[:10]:
        try:
            dato, _ = json.JSONDecoder().raw_decode(texto[texto.index("{") :])
            # La primera coincidencia del campo solicitado debe ser correcta. El validador
            # reserva el identificador de la fuente y su valor para la comparación final.
            if any(dato[k] != esperado[k] for k in ("partida", "indicador", "corte")):
                continue
            propuesta = {k: dato[k] for k in generar.CLAVES if k != "fuente"}
        except (KeyError, TypeError, ValueError):
            return False
        calificacion = generar.calificar(caso, filas, [dict(propuesta, fuente=n)])
        return bool(calificacion["citas"] and not calificacion["error_critico"])
    return False


def ejecutar(patrones):
    if not patrones:
        return "AG19 · Sin correcciones validadas vigentes para repetir.", True
    casos, resultados, contextos = evaluar.ejecutar_juego(*preparar(patrones))
    correctas = sum(
        comprobar(c, r, contextos.get(c["id"], []))
        for c, r in zip(casos, resultados)
        if c["id"] == r["id"]
    )
    pasa = correctas == len(casos) == len(resultados) == len(patrones)
    return (
        f"AG19 · Fuente y dato corregido en {correctas}/{len(patrones)} patrones sintéticos. "
        + ("OK" if pasa else "REGRESIÓN")
    ), pasa
