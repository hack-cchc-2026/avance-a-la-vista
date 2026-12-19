"""Escritura y lectura de comprobación compartidas entre proyectos."""
async def registrar(proyecto, datos):
    escrito = await proyecto.add_observation(**datos)
    if not escrito.ok:
        raise RuntimeError(escrito.error)
    lectura = await proyecto.recall(category=datos["category"])
    if not lectura.ok:
        raise RuntimeError(lectura.error)
    filas = [f for f in lectura.data["observations"] if f["category"] == datos["category"]]
    if len(filas) != 1 or filas[0]["id"] != escrito.data["observation_id"]:
        raise RuntimeError("No se pudo verificar la observación de esta versión")
    return filas[0]["id"]
