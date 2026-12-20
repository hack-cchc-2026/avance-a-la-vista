"""Contrastar una fecha del usuario con el término de una partida ya calculado."""
from datetime import date
import re


MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
FECHA = re.compile(
    r"\b(?:(\d{4}-\d{2}-\d{2})|(\d{1,2}) de (" + "|".join(MESES) + r")(?: (?:de |del )?(\d{4}))?)\b"
)


def candidato(pregunta, calculo):
    """Ofrecer al agente solo una comparación inequívoca, sin aceptar fechas generadas."""
    partidas = set(re.findall(r"\bP\d{3}\b", pregunta.upper()))
    fechas = list(FECHA.finditer(pregunta.lower()))
    if len(partidas) != 1 or len(fechas) != 1:
        return None
    fila = next((p for p in calculo["partidas"] if p["id"] in partidas), None)
    if not fila:
        return None
    iso, dia, mes, anio = fechas[0].groups()
    try:
        indicada = date.fromisoformat(iso) if iso else date(
            int(anio or calculo["corte"][:4]), MESES.index(mes) + 1, int(dia))
    except ValueError:
        return None
    fin = date.fromisoformat(fila["proyectado"])
    return dict(partida=fila["id"], fin=str(fin), fecha_indicada=str(indicada),
                diferencia_dias=abs((fin - indicada).days),
                relacion="después" if fin > indicada else "antes" if fin < indicada else "coincide",
                origen_fecha="Hipótesis del usuario, sin acreditación documental",
                origen_fin="Proyección de la partida en el cierre vigente")


GUIA = """ Para contrastar una fecha de término de una partida llama a evaluar_promesa con la
partida si está habilitada. Para la entrega global omite ese parámetro. El estado promesa
corresponde a la obra. Si hay contraste de partida, responde en tres párrafos breves, sin lista:
1. Abre con una conclusión directa de credibilidad. Compara la fecha indicada por el usuario
para esa partida con su fin proyectado, dotación y diferencia en días. No atribuyas la fecha
indicada al motor ni a un acta.
2. Para la obra escribe «Para la obra, entrega proyectada para AAAA-MM-DD» con su atraso y cuántos
respaldos están confirmados del total. El objetivo contractual es otro indicador.
3. Antes de decidir, reúne las condiciones que faltan con sus responsables en una frase.
Usa fechas ISO, cita cada párrafo y no confirmes una promesa si faltan respaldos o la fecha
proyectada es posterior. Omite la versión, el corte, los costos, títulos y la lista de partidas críticas."""


def revisar(texto, evidencias, vinculados, metas):
    """Control de presentación posterior a la verificación normal de cada cita."""
    if not metas or any("evaluar_promesa" not in m["herramientas"] for m in metas):
        return
    for ref, evidencia in evidencias.items():
        if evidencia["codigo"] != "C01":
            continue
        datos = evidencia["datos"]
        contraste = datos.get("contraste_partida")
        if not contraste:
            continue
        rutas = {h["ruta"] for h in vinculados.get(ref, [])}
        if not {"/contraste_partida/fin", "/entrega"} <= rutas:
            raise ValueError("Vincula el fin de la partida y luego la fecha de obra como "
                             "«Entrega proyectada para AAAA-MM-DD». El objetivo no acredita la entrega.")
        lineas = [s for s in texto.splitlines() if s.strip()]
        cita = f"[E{ref}]"
        if (not 2 <= len(lineas) <= 3 or len(texto.split()) > 130
                or not all(v in lineas[0] for v in (contraste["partida"], contraste["fecha_indicada"],
                                                     contraste["fin"], cita))
                or datos["entrega"] not in lineas[1] or not all(cita in linea for linea in lineas)):
            raise ValueError("Usa hasta tres párrafos breves. Primero compara la fecha indicada y el fin "
                             "de la partida. Luego explica la entrega de la obra. Cita ambos párrafos.")
        if datos["responsables_pendientes"] or contraste["relacion"] == "después":
            limpio = texto.lower().replace("**", "")
            if re.search(r"(?<!no )\b(?:está|queda|se da por|ha sido|promesa|compromiso) "
                         r"(?:confirmad[ao]|respaldad[ao]|garantizad[ao])\b|^sí\b", limpio.strip()):
                raise ValueError("No confirmes el compromiso. Distingue la proyección de los respaldos que faltan.")
