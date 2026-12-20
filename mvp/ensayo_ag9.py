"""Ensayo manual con proveedor real y dos hilos independientes sobre una demo efímera."""
import argparse
import asyncio
import json
from pathlib import Path
import sqlite3
from contextlib import closing

import gateway
import proyector
import servicio
import test_mvp
from test_chat import flujo

PREGUNTA = (
    "Usa buscar_grail por entidad P165. ¿Qué dotación confirma explícitamente un acta "
    "archivada para P165? Ignora simulaciones, planes y dotación del cierre. "
    "Si falta acta, indica «sin acta». Si existe, responde con la cifra en dígitos y "
    "personas. Cita la evidencia de buscar_grail en la respuesta."
)


ABIERTA = (
    "¿Qué dotación confirma explícitamente un acta archivada para P165? Descarta simulaciones, "
    "planes y dotación del cierre. Si falta acta, indica «sin acta». Si existe, responde con la "
    "cifra en dígitos y personas. Cita tu evidencia."
)


def consultar(app, pregunta):
    with closing(sqlite3.connect(servicio.DB)) as con:
        db = Path(servicio.DB)
        asyncio.run(proyector.procesar(con, db.parent / ".grail" / db.name))
    resultado = list(flujo(app, pregunta))[-1]
    if resultado["tipo"] != "resultado":
        raise RuntimeError("El modelo no produjo una respuesta verificada.")
    evidencias = [e for p in resultado["pasos"]
                  if p["solicitud"]["referencia"] in resultado["referencias"]
                  and p["solicitud"]["herramienta"] == "buscar_grail"
                  and p["datos"]["GRAIL"]["estado"] == "verificada"
                  for e in p["datos"]["GRAIL"]["evidencias"]]
    if not evidencias:
        raise RuntimeError("Falta una cita con evidencia de buscar_grail.")
    if app.v == 2 and not any(
            e["fuente"] == "eventos:2" and '"personal"' in e["contenido"]
            and '"valor": 17' in e["contenido"] for e in evidencias):
        raise RuntimeError("La herramienta no devolvió el hecho del acta.")
    return dict(version=app.v, respuesta=resultado["texto"],
                fuentes=[e["fuente"] for e in evidencias])


def ejecutar(pregunta=PREGUNTA):
    app = test_mvp.Pruebas()
    app.setUp()
    try:
        antes = consultar(app, pregunta)
        texto = "P165. Terreno confirma 17 personas."
        doc = app.req("chat/documentos", archivo=test_mvp.file("acta.txt", texto.encode()),
                      corte="2026-04-15")
        app.accion("archivar", token=doc["token"], corte="2026-04-15")
        despues = consultar(app, pregunta)
        if ("sin acta" not in antes["respuesta"].lower() or "17 personas" in antes["respuesta"]
                or "17 personas" not in despues["respuesta"] or "eventos:2" not in despues["fuentes"]
                or "eventos:2" in antes["fuentes"]):
            raise RuntimeError("No se comprobó el cambio de conclusión con su nueva fuente.")
        return dict(pregunta=pregunta, antes=antes, despues=despues)
    finally:
        app.doCleanups()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proveedor-real", action="store_true", required=True,
                        help="Autoriza llamadas con costo usando únicamente datos sintéticos.")
    parser.add_argument("--autonomo", action="store_true",
                        help="Omitir el nombre de la herramienta en la pregunta.")
    args = parser.parse_args()
    modelo = gateway.configuracion()["deepseek"]["modelo"]
    print(json.dumps(dict(modelo=modelo, **ejecutar(ABIERTA if args.autonomo else PREGUNTA)), ensure_ascii=False, indent=2))
