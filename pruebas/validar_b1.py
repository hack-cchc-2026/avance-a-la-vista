"""Verificar las cuatro combinaciones CChC sin persistir ni publicar los libros."""
import argparse
import base64
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"mvp"))
import cchc


def archivo(d, patron):
    ruta, = d.glob(patron)
    return base64.b64encode(ruta.read_bytes()).decode()


def verificar(raiz):
    for prefijo,esperado in (("A_", (71,113,7990359070,"2028-09-26")),
                             ("B_", (54,34,728309326,"2028-01-03"))):
        carpeta, = raiz.glob(prefijo+"*")
        for ext in ("xlsx","xml"):
            base,obra = cchc.preparar(dict(presupuesto=archivo(carpeta,"01*.xlsx"),
                                          programa=archivo(carpeta,"02*."+ext)))
            resultado = len(base["items"]),len(obra["partidas"]),sum(p["precio"] for p in obra["partidas"]),obra["entrega"]
            if resultado != esperado:
                raise ValueError((ext,resultado,esperado))
            for t,p in zip(base["tareas"],obra["partidas"],strict=True):
                if (t["inicio"],t["fin"]) != (p["inicio"],p["fin"]):
                    raise ValueError("Fechas distintas en "+t["id"])
            print(base["nombre"],ext,resultado,round(base["programa"]-base["uf"],4),"UF de diferencia")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directorio",type=Path)
    verificar(parser.parse_args().directorio)
