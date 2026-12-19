"""Un material crítico por promesa. El respaldo queda en la obra."""
from datetime import date

from obras import cadena, exigir

HITOS = ("despacho", "recepcion_parcial", "disponible")


def fecha(valor):
    return date.fromisoformat(cadena(valor, 10, 10)).isoformat()


def emitir(b, datos, local):
    if "abastecimiento" not in b:
        return
    a = b["abastecimiento"]
    exigir(isinstance(a, dict) and type(a.get("pedido_confirmado")) is bool,
           "Indica si el pedido está confirmado.")
    necesidad = fecha(a.get("necesidad"))
    exigir(datos["corte"] and datos["corte"] < necesidad <= datos["meta"],
           "La necesidad debe ser posterior al corte y hasta la fecha comprometida.")
    local["material"] = cadena(a.get("material"), 2, 120)
    datos["abastecimiento"] = dict(necesidad=necesidad, pedido_confirmado=a["pedido_confirmado"])


def estado(registros):
    filas = {}
    for r in reversed(registros):
        d = r["datos"]
        if r["tipo"] == "promesa" and "abastecimiento" in d:
            filas[r["id"]] = dict(**d["abastecimiento"], promesa=r["id"], emision=d["corte"],
                                  material=r.get("material"), hitos=[], cumple=None,
                                  estado="Sin hitos", siguientes=HITOS)
        elif r["tipo"] == "suministro" and d["promesa"] in filas:
            f = filas[d["promesa"]]
            f["hitos"].append(d)
            f.update(estado=d["estado"], cumple=d["cumple"],
                     siguientes=HITOS[HITOS.index(d["hito"])+1:])
    return list(reversed(filas.values()))


def registrar(b, registros, corte):
    pid = b.get("promesa")
    exigir(type(pid) is int, "Identifica la promesa.")
    f = next((x for x in estado(registros) if x["promesa"] == pid), None)
    hito = b.get("hito")
    exigir(f and hito in f["siguientes"], "Revisa la promesa y el orden de los hitos.")
    dia = fecha(b.get("fecha_hito"))
    exigir(corte and f["emision"] < dia <= corte and
           (not f["hitos"] or dia >= f["hitos"][-1]["fecha"]),
           "Usa una fecha posterior a la emisión, desde el último hito y hasta el corte actual.")
    cumple = None
    resultado = "Despacho" if hito == "despacho" else "Recepción parcial"
    if hito == "disponible":
        exigir(b.get("total") is True, "Confirma la disponibilidad total utilizable.")
        dias = (date.fromisoformat(dia) - date.fromisoformat(f["necesidad"])).days
        cumple = dias <= 0
        resultado = "Disponible a tiempo" if cumple else f"Disponible con atraso de {dias} día" + ("s" if dias > 1 else "")
    datos = dict(promesa=pid, hito=hito, fecha=dia, corte=corte, cumple=cumple, estado=resultado)
    return datos, dict(evidencia=cadena(b.get("folio"), 3, 300))
