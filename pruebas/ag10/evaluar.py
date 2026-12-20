"""Mide el buscador de producción sobre eventos sintéticos, sin tocar la instalación."""
import argparse
import asyncio
from contextlib import closing
import json
import os
import re
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from casos import preparar

MVP = Path(os.getenv("AG10_MVP", Path(__file__).resolve().parents[2]/"mvp"))
sys.path.insert(0, str(MVP))
import consulta_grail
import gestion
import grail_obras
import indice_grail


async def poblar(corpus):
    gestion.preparar()
    db = Path(gestion.ruta_gestion())
    raiz = db.parent / ".grail" / db.name
    raiz.mkdir(parents=True)
    with closing(gestion.conectar()) as con:
        for oid in (1, 2):
            con.execute("INSERT INTO proyectos VALUES (?,2,0,'{}')", (oid,))
            con.execute("INSERT INTO cuentas VALUES (?,?,'Ensayo',X'00',X'00','lector',1,?,1,0,0)",
                        (oid, f"lector{oid}", json.dumps([oid])))
            con.execute("INSERT INTO sesiones VALUES (?,?,4102444800)", (str(oid), oid))
        for n, doc in corpus.items():
            d = doc["datos"]
            con.execute("""INSERT INTO memoria_obra VALUES
                (?,?,?,?, 'acta','prueba',?,'{}',?,?,NULL)""", (n, doc["obra"], doc["revision"],
                d["partida"], d["corte"]+" 08:00:00", json.dumps(d, ensure_ascii=False),
                f"{doc['obra']:032x}"))
        con.commit()
        for oid in (1, 2):
            while await grail_obras.proyectar(con, raiz, oid):
                pass


def recuperar(c):
    consulta = " ".join(filter(None, [c["historial"], c["pregunta"]]))
    try:
        r = consulta_grail.buscar_obra(sid=str(c["permisos"][0]), obra=c["obra"],
                revision=c["revision"], consulta=consulta, modo="cascade", limite=10)
    except gestion.Acceso as exc:
        if exc.codigo != 403 or c["abstener"] != "sin permiso":
            raise
        return [], "denegada"
    if r["estado"] not in ("verificada", "sin_resultados"):
        raise RuntimeError(f"{c['id']} · {r['estado']}")
    return [(int(e["fuente"].split(":")[1]), e["contenido"]) for e in r["evidencias"]], r["estado"]


def respalda(hecho, filas):
    """Exige los campos en el fragmento devuelto, incluso si el ID fue correcto."""
    for n, texto in filas:
        if n != hecho["fuente"]:
            continue
        if all(re.search(re.escape(json.dumps({k: hecho[k]}, ensure_ascii=False)[1:-1]) + r"(?=\s*[,}])", texto)
               for k in ("partida", "corte", "indicador", "valor", "unidad")):
            return True
    return False


def medir(c, corpus, filas, estado):
    ids = [n for n, _ in filas]
    obligatorias = set(c["obligatorias"])
    obsoletas = {d["datos"]["sustituye"] for d in corpus.values() if "sustituye" in d["datos"]}
    fuga = (c["obra"] not in c["permisos"] and estado != "denegada") or any(
        corpus[n]["obra"] != c["obra"] or corpus[n]["revision"] > c["revision"] for n in ids)
    salida = dict(id=c["id"], categoria=c["categoria"], fuentes=ids, estado=estado,
                  fuga=int(fuga), obsoletas=len(set(ids) & obsoletas))
    if c["abstener"]:
        salida["vacia"] = int(not filas)
        return salida
    for k in (5, 10):
        aciertos = len(obligatorias.intersection(ids[:k]))
        salida[f"R{k}"] = aciertos/len(obligatorias)
        salida[f"P{k}"] = aciertos/k
    if len(obligatorias) > 1:
        salida["compuesta"] = int(obligatorias <= set(ids[:10]))
    salida["respaldo"] = int(all(respalda(h, filas[:10]) for h in c["hechos"]))
    return salida


def ejecutar():
    return ejecutar_juego(*preparar())


def ejecutar_juego(corpus, casos):
    resultados, contextos = [], {}
    with TemporaryDirectory() as ruta, patch.dict(os.environ, {"OBRA_DB": str(Path(ruta)/"ensayo.db")}):
        asyncio.run(poblar(corpus))
        for c in casos:
            filas, estado = recuperar(c)
            resultados.append(medir(c, corpus, filas, estado))
            contextos[c["id"]] = filas
    return casos, resultados, contextos


def resumen(resultados):
    def tasas(filas):
        r = {}
        for k in ("R5","R10","P5","P10","compuesta","vacia","respaldo","fuga","obsoletas",
                  "cifras","abstencion","citas","error_critico","formato_invalido","permiso_denegado"):
            v = [f[k] for f in filas if k in f]
            if v:
                r[k] = round(100*sum(v)/len(v), 2) if k not in ("fuga","obsoletas","error_critico","formato_invalido","permiso_denegado") else sum(v)
        return r
    categorias = dict.fromkeys(f["categoria"] for f in resultados)
    return {**{k: tasas([r for r in resultados if r["categoria"] == k]) for k in categorias},
            "total": tasas(resultados)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--salida", type=Path)
    args = parser.parse_args()
    casos, filas, contextos = ejecutar()
    informe = dict(indice=indice_grail.EMBEDDING, resumen=resumen(filas), resultados=filas)
    print(json.dumps(informe["resumen"], ensure_ascii=False, indent=2))
    if args.salida:
        args.salida.write_text(json.dumps(informe, ensure_ascii=False, indent=2)+"\n")
