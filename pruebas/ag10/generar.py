"""Ensayo generativo independiente. Solo envía preguntas y resultados sintéticos recuperados."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from evaluar import ejecutar, resumen, respalda
import gateway

GUIA = """Responde solo JSON con la lista de hechos que resuelven la pregunta.
Formato {"hechos":[{"fuente":17,"partida":"P001","indicador":"dotación","valor":4,"unidad":"personas","corte":"2026-04-14"}]}.
Usa exclusivamente las filas de la consulta. Copia los seis campos literalmente, incluyendo el tipo
de valor, y el número de fuente que acompaña cada fragmento. Si se comparan hechos entrega ambos.
No incluyas hechos ajenos a la pregunta. Si faltan datos, devuelve {"hechos":[]}."""
CLAVES = ("fuente", "partida", "indicador", "valor", "unidad", "corte")


def calificar(c, filas, hechos):
    esperado = [{k: h[k] for k in CLAVES} for h in c["hechos"]]
    valido = isinstance(hechos, list) and all(isinstance(h, dict) and set(h) == set(CLAVES)
                                             and type(h["fuente"]) is int
                                             and type(h["valor"]) in (int, str)
                                             and all(type(h[k]) is str for k in ("partida","indicador","unidad","corte"))
                                             for h in hechos)
    correcto = valido and len(hechos) == len(esperado) and all(h in hechos for h in esperado)
    respaldo = correcto and all(respalda(h, filas) for h in hechos)
    r = dict(id=c["id"], categoria=c["categoria"], citas=int(respaldo),
             error_critico=int(bool(hechos) and (not valido or any(
                 h not in esperado or not respalda(h, filas) for h in hechos))))
    if not valido:
        r["formato_invalido"] = 1
    if c["abstener"]:
        del r["citas"]
        r["abstencion"] = int(correcto)
    elif any(type(h["valor"]) in (float, int) for h in esperado):
        r["cifras"] = int(correcto)
    return r


def consultar(arg):
    c, filas = arg
    if c["abstener"] == "sin permiso":
        return dict(id=c["id"], categoria=c["categoria"], permiso_denegado=1, ruta="permiso")
    datos = {k: c[k] for k in ("pregunta", "historial")}
    datos["filas"] = [dict(fuente=n, fragmento=t) for n, t in filas]
    try:
        r = gateway.turno("deepseek", [dict(role="system", content=GUIA),
            dict(role="user", content=json.dumps(datos, ensure_ascii=False))], [], timeout=50)
        hechos = json.loads(r["content"])["hechos"]
        ruta = "modelo"
    except gateway.NoDisponible:
        fallo = calificar(c, filas, None)
        del fallo["formato_invalido"]
        return dict(fallo, ruta="error", fallo="proveedor")
    except (ValueError, KeyError, TypeError):
        hechos, ruta = None, "error"
    r = dict(calificar(c, filas, hechos), ruta=ruta)
    if not all(respalda(h, filas) for h in c["hechos"]) or (c["abstener"] and filas):
        r["fallo"] = "recuperacion"
    elif not r.get("citas", r.get("abstencion")):
        r["fallo"] = "generacion"
    return r


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--proveedor-real", required=True, action="store_true", help="Autoriza llamadas con costo")
    p.add_argument("--por-categoria", type=int, default=1, choices=range(1,11))
    p.add_argument("--salida", type=Path, required=True)
    args = p.parse_args()
    modelo = gateway.configuracion()["deepseek"]["modelo"]
    casos, resultados, contextos = ejecutar()
    if resumen(resultados)["total"]["fuga"]:
        raise RuntimeError("No se enviarán resultados con fuga de contexto")
    # Desplazar el inicio por categoría para representar las cinco partidas.
    muestra = [(c, contextos[c["id"]]) for i, c in enumerate(casos)
               if (i - 2*(i//10)) % 10 < args.por_categoria]
    with ThreadPoolExecutor(max_workers=2) as pool:
        filas = list(pool.map(consultar, muestra))
    informe = dict(modelo=modelo, resumen=resumen(filas), resultados=filas,
                   fallos=Counter(r["fallo"] for r in filas if "fallo" in r))
    args.salida.write_text(json.dumps(informe, ensure_ascii=False, indent=2)+"\n")
    print(informe["resumen"]["total"])
