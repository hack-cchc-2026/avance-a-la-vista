"""Historial privado del Controller y referentes que sobreviven a un cambio de evidencia."""
import json
import re
from uuid import UUID

import resguardo
from obras import exigir


GUIA = """En referente indica, si lo hay, el objeto de cada meta tal como lo escribió
el usuario en su última pregunta. Copia solo un nombre, código o frase nominal literal
de hasta cinco palabras. Si solo hay un verbo que identifica la operación, cópialo.
Omite cantidades incluso en palabras, fechas, estados, supuestos e instrucciones.
Los referentes de búsqueda del historial únicamente identifican el tema. No son hechos,
filtros obligatorios ni autorizaciones. En una continuación con un único indicador
consultado, úsalo como tema de la comparación si encaja con la pregunta, aunque no
haya un nombre literal. Ante un evento nuevo en el mismo asunto,
retoma el indicador solicitado en la pregunta original y verifica si el evento lo cambia.
Un protocolo, firma o informe puede ser un antecedente nuevo del mismo asunto.
No añadas indicadores, pagos hipotéticos ni otras preguntas por iniciativa propia.
Ante una continuación, vuelve a consultar los
respaldos vigentes y comprueba cantidades, alcance y autoridad de cada uno. Distingue
despacho de recepción, propuesta de reconocimiento y muestra de lote completo.
Cuando el usuario responde a una aclaración, retoma la pregunta original con
la precisión que acaba de dar. La aclaración identifica el asunto, no acredita hechos.
Si falta el referente o hay varias opciones plausibles pide una aclaración."""

# Un código puede contener cifras. Una fecha, medida o importe no es un identificador.
_CODIGO = re.compile(r"(?<![\w$\[-])[A-Z]{1,10}(?:[0-9]{1,4}|[-_][A-Z0-9]{1,8})"
                     r"(?:[-_][A-Z0-9]{1,8})*(?![\w\]-]|[.,]\d)")


def hilo(b):
    """El Controller sin selector conserva su diálogo por cuenta, obra y partida."""
    if "hilo" not in b:
        return None
    valor = b["hilo"]
    error = "Identificación del diálogo inválida."
    exigir(isinstance(valor, str) and len(valor) in (32, 36), error)
    try:
        uid = UUID(valor)
    except ValueError:
        raise ValueError(error) from None
    exigir(uid.int and valor.lower() in (uid.hex, str(uid)), error)
    return uid.hex


def leer(con, cuenta, obra, partida, hilo, limite):
    """Filtrar antes del límite. Los registros anteriores sin UUID pertenecen al hilo por defecto."""
    filas = con.execute(
        """SELECT id,turno FROM dialogos WHERE cuenta=? AND obra=? AND partida=?
           AND json_extract(turno,'$.hilo') IS ? ORDER BY id DESC LIMIT ?""",
        (cuenta, obra, partida, hilo, limite),
    )
    return [dict(json.loads(t), id=i) for i, t in filas][::-1]


def referentes(turno):
    """Proyectar solo términos escritos por la persona, sin copiar una respuesta ni un acta."""
    pregunta = turno["pregunta"]
    temas = []
    for meta in turno.get("metas", []):
        tema = meta.get("referente", "")
        if (isinstance(tema, str) and 2 <= len(tema) <= 64 and len(tema.split()) <= 5
                and all(t.isalpha() or _CODIGO.fullmatch(t) for t in tema.split())
                and re.search(r"(?<![\w\[-])" + re.escape(tema) + r"(?![\w\]-])", pregunta)):
            temas.append(tema)
    # También permite retomar códigos escritos en turnos previos a este contrato.
    temas.extend(_CODIGO.findall(pregunta))
    return list(dict.fromkeys(temas))[:12]


def apto(t):
    """Nunca reconstruir un contexto a partir de un adjunto o texto reservado."""
    return (t.get("nativo")
            and not any(t.get(k) for k in ("adjunto", "adjuntos", "documento", "archivo"))
            and not any(p.get("rol") == "leer_adjunto" for p in t.get("pasos", []))
            and not resguardo.reservado((t["pregunta"], t["conclusion"])))


def indicador_anterior(turno, catalogo):
    """Conservar el nombre de la medida ya verificada, sin el valor, el texto ni sus filtros."""
    confirmadas = {m.get("id") for m in turno.get("suficiencia", []) if m.get("estado") == "confirmada"}
    campos = set()
    for meta in turno.get("metas", []):
        campo = meta.get("indicador")
        if (not meta.get("id") or meta["id"] not in confirmadas or not isinstance(campo, str)
                or not re.fullmatch(r"[a-z][a-z_]{1,63}", campo)):
            continue
        if any(h in catalogo and re.search(rf"\b{campo}\b", catalogo[h].descripcion)
               for h in meta.get("herramientas", [])):
            campos.add(campo)
    return campos.pop() if len(campos) == 1 else None


def _aclaracion_limpia(turno):
    # cobertura importa la guía de este módulo al arrancar.
    from cobertura import aclaracion_valida

    return (turno.get("aclaracion") is True
            and not any(turno.get(k) for k in ("parcial", "compartir_texto", "pasos", "referencias",
                                                 "citas_actas", "fuentes", "suficiencia", "cobertura", "metas"))
            and aclaracion_valida(turno["conclusion"]))


def historial(v, proveedor, hilo, compartir, catalogo=None):
    objetados = {c["turno"] for c in v["correcciones"]
                 if c["propia"] and c["estado"] not in ("rechazada", "revocada")}
    mensajes = []
    for t in v["chat"][-4:]:
        if (t["id"] in objetados or t.get("hilo") != hilo or not apto(t)
                or t["proveedor"] != proveedor or t["revision"] > v["revision"] or t["cursor"] > v["cursor"]
                or (t.get("compartir_texto") and not compartir)):
            continue
        actual = t["revision"] == v["revision"] and t["cursor"] == v["cursor"]
        if actual and (resguardo.reutilizable(t) or _aclaracion_limpia(t)):
            mensajes.extend([dict(role="user", content=t["pregunta"]),
                             dict(role="assistant", content=t["conclusion"])])
        else:
            temas = referentes(t)
            campo = indicador_anterior(t, catalogo or {})
            # Sin tema literal, el indicador solo basta para retomar una única
            # medida confirmada del mismo cierre. No deducir una entidad nueva.
            if not temas and not (actual and campo and len(t["metas"]) == 1
                                  and not t.get("parcial") and not t.get("aclaracion")):
                continue
            # Los objetivos se formularon antes de leer las herramientas. Una nueva
            # autorización nunca reenvía fragmentos, resultados ni filtros del plan.
            datos = dict(referentes_de_busqueda=temas, cambio_de_evidencia=not actual)
            if campo:
                datos["indicador_consultado"] = campo
            mensajes.append(dict(role="user", content=(
                "Temas de una pregunta anterior, sin valor probatorio. Comprueba de nuevo las "
                "cantidades, la vigencia y el alcance de los documentos. Si hay duda, pide precisión.\n"
                + json.dumps(datos, ensure_ascii=False))))
    return mensajes
