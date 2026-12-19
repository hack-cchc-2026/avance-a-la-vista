"""Experimento local con datos ficticios y sin proveedor de IA."""
import asyncio
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from grail import MemoryProject

check = TestCase()
BASE = "demo-01/ensayo-a/2030-04-15/v1/piso-1/p165"
CASOS = [
    BASE,
    BASE + "/historico",
    BASE.replace("piso-1", "piso-2"),
    BASE.replace("v1", "v2"),
    BASE.replace("ensayo-a", "ensayo-b"),
    BASE.replace("p165", "p040"),
    BASE.replace("04-15", "04-18"),
]


async def comprobar(root):
    ruta = root / "proyecto"
    proyecto = MemoryProject(ruta, embeddings=None)
    for i, categoria in enumerate(CASOS):
        partida = categoria.split("/")[-1].upper()
        respuesta = await proyecto.add_observation(
            title=f"Control sintético {i}",
            content=f"Registro de prueba {i} para {partida}.",
            category=categoria, tags=categoria.split("/"),
            observed_at="2030-04-18T10:00:00Z", slug=f"evento-{i}",
            source=f"evento:{i}",
            entities=[
                {"name": partida, "type": "PARTIDA", "description": "Frente de obra."},
                {"name": "DEMO_01", "type": "OBRA", "description": "Obra ficticia."},
            ],
            relationships=[{"source": partida, "target": "DEMO_01",
                            "relationship_type": "PERTENECE_A",
                            "description": "Partida del presupuesto."}],
        )
        check.assertTrue(respuesta.ok, respuesta.error)
    nuevo = MemoryProject(ruta, embeddings=None)

    async def leer(**filtros):
        resultado = await nuevo.recall(**filtros)
        check.assertTrue(resultado.ok, resultado.error)
        return resultado.data["observations"]

    amplios = await leer(tags=BASE.split("/"))
    print("Coincidencias por etiquetas:", len(amplios))
    check.assertGreater(len(amplios), 1)
    for categoria in CASOS:
        candidatos = await leer(category=categoria)
        if categoria == BASE:
            check.assertEqual(len(candidatos), 2)
        filas = [f for f in candidatos if f["category"] == categoria]
        check.assertEqual([f["category"] for f in filas], [categoria])
        check.assertEqual(set(filas[0]["tags"]), set(categoria.split("/")))
    check.assertEqual(await leer(category=BASE.replace("v1", "v3")), [])
    print("Categorías exactas verificadas:", len(CASOS), "y versión ausente sin resultados")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, patch.dict(os.environ, {"HOME": tmp}):
        asyncio.run(comprobar(Path(tmp)))
