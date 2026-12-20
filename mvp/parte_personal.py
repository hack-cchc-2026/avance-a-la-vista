"""Parte semanal de personal. El código de equipo y las horas se acreditan juntos."""
import re

from archivo import normalizar
import lectura_acta

DESCRIPCION = (
    "Recupera el equipo y sus horas totales de una semana en el parte de personal de la partida "
    "por fecha ISO exacta. Indicador horas_turno, unidad horas. Responde en una sola línea "
    "«AAAA-MM-DD, equipo CÓDIGO, N horas [E1]» con la referencia real. No es dotación ni costo."
)


def consultar(p, origen, actas):
    if actas["estado"] not in ("verificada", "sin_resultados"):
        return {"estado": actas["estado"]}
    resultado = None
    for f in actas["evidencias"]:
        if f["corte"] != origen["corte"] or f["restringida"] or not f["folio"]:
            continue
        asunto, texto = normalizar(f["asunto"] or ""), normalizar(f["texto"])
        if lectura_acta.situacion(asunto, texto)["estado"] != "constatado":
            continue
        for frase in re.split(r"\.\s+|;", texto.rstrip(".")):
            frase = frase.strip()
            if not frase.endswith(" en la semana"):
                continue
            for campo, valor, _ in lectura_acta.cifras(frase, p):
                if campo != "horas_turno":
                    continue
                # El lector solo reconoce «<equipo> registra ... personas con ... horas».
                if resultado:
                    return {"estado": "contradiccion"}
                fuente = {k: f[k] for k in ("folio", "evento", "ref")}
                resultado = dict(tipo="parte_personal", partida=p["codigo"], corte=origen["corte"],
                                 vigencia=origen["vigencia"], fuente=origen["fuente"], fuentes={"parte": fuente},
                                 equipo=frase.split()[0].upper(), horas_turno=valor, unidad="horas")
    return resultado or {"falta": "Sin un parte semanal verificable para esa partida y fecha."}


def verificar(bloque, datos):
    if datos.get("tipo") != "parte_personal":
        raise ValueError("Falta el parte de personal del corte solicitado.")
    fecha, equipo, horas = (re.escape(str(datos[k]).lower()) for k in ("corte", "equipo", "horas_turno"))
    folio = re.escape(datos["fuentes"]["parte"]["folio"].lower())
    texto = normalizar(bloque).strip(" .\n-*")
    if not re.fullmatch(
        rf"(?:parte (?:de personal )?del )?{fecha}[ ,:·—-]+(?:equipo )?{equipo}[ ,:·—-]+"
        rf"(?:(?:registro|acumulo) )?{horas} (?:horas?|h|hh)(?: totales)?(?: en la semana)?"
        rf"(?:[ ,·-]+(?:segun |folio )?{folio})?", texto
    ):
        raise ValueError("Cita el parte en una sola línea con su fecha ISO, equipo y horas totales "
                         "en este orden. Usa «AAAA-MM-DD, equipo CÓDIGO, N horas [E1]» con la cita real.")
