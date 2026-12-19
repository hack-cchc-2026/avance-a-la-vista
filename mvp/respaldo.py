"""Respaldo cifrado de una instalación de OdinIA y recuperación en una carpeta nueva."""
import argparse
import asyncio
from contextlib import closing
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from cryptography.fernet import Fernet, InvalidToken


BASE = "ensayos.sqlite3"
GESTION = BASE + ".gestion.sqlite3"


def exigir(condicion, mensaje):
    if not condicion:
        raise ValueError(mensaje)


def privado(ruta):
    exigir(not ruta.is_symlink() and ruta.stat().st_uid == os.getuid()
           and not ruta.stat().st_mode & 0o077,
           "Usa una clave 0600 y una carpeta de copias 0700 de tu cuenta, sin enlaces.")


def inicializar(clave):
    clave.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with os.fdopen(os.open(clave, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(Fernet.generate_key())


def abrir(ruta, modo="ro"):
    exigir(ruta.is_file() and not ruta.is_symlink(), "Falta la base SQLite o es un enlace.")
    return sqlite3.connect(ruta.absolute().as_uri() + "?mode=" + modo, uri=True, timeout=5)


def copiar_proyecto(origen, destino):
    # Los proyectores retiran la marca después de confirmar el ID en SQLite.
    # Mientras se mantiene BEGIN IMMEDIATE, una escritura nueva no puede terminar.
    marca = origen / ".escribiendo"
    exigir(not marca.exists(), "GRAIL está escribiendo. Reintenta cuando termine.")
    exigir(not origen.is_symlink() and (origen / "output/final_docs.parquet").is_file(),
           "Falta el proyecto GRAIL verificado. Revisa el proyector.")

    def filtrar(carpeta, nombres):
        if Path(carpeta) == origen:
            return set(nombres) - {"meta.json", "mapping.json", "_history.jsonl", "output", "memories"}
        extension = ".parquet" if Path(carpeta).is_relative_to(origen / "output") else ".md"
        return {n for n in nombres if not (Path(carpeta) / n).is_dir() and not n.endswith(extension)}

    shutil.copytree(origen, destino, symlinks=True, ignore=filtrar)
    exigir(not marca.exists(), "GRAIL cambió durante la copia. Reintenta.")
    for ruta in destino.rglob("*"):
        exigir(not ruta.is_symlink(), "El proyecto GRAIL contiene enlaces.")


def copiar_base(origen, con, temporal, nombre, tabla):
    with closing(abrir(origen)) as fuente, closing(sqlite3.connect(temporal / nombre)) as copia:
        fuente.backup(copia)
        # Consolidar cualquier cambio posterior en el archivo principal.
        copia.execute("PRAGMA journal_mode=DELETE")
    if nombre == BASE and not con.execute("SELECT 1 FROM sqlite_master WHERE name='memoria'").fetchone():
        # Puede existir únicamente la ficha de obra antes de cargar la demo.
        return
    raiz = origen.parent / ".grail" / origen.name
    exigir(not raiz.parent.is_symlink() and not raiz.is_symlink(), "Ruta GRAIL inválida.")
    for (proyecto,) in con.execute(f"SELECT DISTINCT proyecto FROM {tabla} WHERE observacion IS NOT NULL"):
        exigir(re.fullmatch("[a-f0-9]{32}", proyecto), "Identificador GRAIL inválido.")
        copiar_proyecto(raiz / proyecto, temporal / ".grail" / nombre / proyecto)


def instantanea(base, temporal):
    cartera = Path(str(base) + ".gestion.sqlite3")
    # Primero la cartera, como al activar DEMO-01 en gestion.py. Los dos bloqueos
    # de escritura se liberan antes de verificar la memoria y cifrar.
    with closing(abrir(cartera, "rw")) as gestion:
        gestion.execute("BEGIN IMMEDIATE")
        activa = gestion.execute("SELECT 1 FROM proyectos WHERE id=0").fetchone()
        exigir(not activa or base.is_file(), "Falta la base de la demo activada.")
        if base.exists():
            with closing(abrir(base, "rw")) as demo:
                demo.execute("BEGIN IMMEDIATE")
                copiar_base(base, demo, temporal, BASE, "memoria")
                copiar_base(cartera, gestion, temporal, GESTION, "memoria_obra")
        else:
            copiar_base(cartera, gestion, temporal, GESTION, "memoria_obra")

    with closing(abrir(temporal / GESTION, "rw")) as con:
        con.execute("PRAGMA secure_delete=ON")
        with con:
            con.execute("DELETE FROM sesiones")
            con.execute("DELETE FROM propuestas_acta")
        con.execute("VACUUM")


async def cotejar(raiz, referencias):
    proyectos = {}
    for proyecto, categoria, esperado in referencias:
        if proyecto not in proyectos:
            from grail import MemoryProject
            ruta = raiz / proyecto
            exigir(re.fullmatch("[a-f0-9]{32}", proyecto) and (ruta / "meta.json").is_file()
                   and (ruta / "output/final_docs.parquet").is_file(), "Proyecto GRAIL incompleto.")
            # El registro del SDK contiene rutas absolutas. No trasladar el del origen.
            proyectos[proyecto] = MemoryProject(ruta, embeddings=None, registry_home=raiz)
        lectura = await proyectos[proyecto].recall(category=categoria)
        exigir(lectura.ok and [o["id"] for o in lectura.data["observations"]
                               if o["category"] == categoria] == [esperado],
               "La referencia SQLite no coincide con la observación GRAIL.")


def conciliar(raiz):
    totales = {}
    for nombre in (GESTION, BASE):
        if nombre == BASE and not (raiz / BASE).exists():
            continue
        with closing(abrir(raiz / nombre)) as con:
            exigir(con.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
                   and not con.execute("PRAGMA foreign_key_check").fetchone(), "SQLite inconsistente.")
            if nombre == GESTION:
                totales["obras"] = con.execute("SELECT count(*) FROM proyectos WHERE id>0").fetchone()[0]
                for tipo in ("acta", "decision", "control"):
                    totales[tipo] = con.execute(
                        "SELECT count(*) FROM memoria_obra WHERE tipo=?", (tipo,)).fetchone()[0]
                exigir(not con.execute("""SELECT 1 FROM memoria_obra m LEFT JOIN proyectos p
                    ON m.obra=p.id WHERE p.id IS NULL""").fetchone(), "Evento sin obra.")
                refs = con.execute("""SELECT proyecto,'obra-'||obra||'/evento-'||id,observacion
                    FROM memoria_obra""").fetchall()
                exigir(not con.execute("SELECT 1 FROM sesiones").fetchone(), "Hay sesiones activas.")
                demo = con.execute("SELECT 1 FROM proyectos WHERE id=0").fetchone()
                exigir(not demo or (raiz / BASE).exists(), "Falta la demo.")
            elif con.execute("SELECT 1 FROM sqlite_master WHERE name='memoria'").fetchone():
                refs = con.execute("SELECT proyecto,categoria,observacion FROM memoria").fetchall()
                totales["eventos_demo"] = con.execute("SELECT count(*) FROM eventos").fetchone()[0]
                exigir(totales["eventos_demo"] == len(refs), "Faltan eventos en la memoria de demo.")
            else:
                exigir(not demo, "Falta la memoria de la demo.")
                continue
            confirmadas = [r for r in refs if r[2] is not None]
            asyncio.run(cotejar(raiz / ".grail" / nombre, confirmadas))
            etiqueta = "cartera" if nombre == GESTION else "demo"
            totales[etiqueta] = dict(verificadas=len(confirmadas), pendientes=len(refs)-len(confirmadas))
    return totales


def crear(base, directorio, clave, conservar=7):
    exigir(conservar >= 1, "Conserva al menos una copia.")
    exigir(base.is_absolute() and not base.is_symlink(), "Usa una ruta absoluta para la base.")
    directorio.mkdir(mode=0o700, parents=True, exist_ok=True)
    privado(directorio)
    privado(clave)
    exigir(not clave.resolve().is_relative_to(directorio.resolve())
           and not clave.resolve().is_relative_to(base.resolve().parent / ".grail"),
           "Guarda la clave fuera de las copias y de la memoria.")
    llave = clave.read_bytes()
    cifrado = Fernet(llave)
    # Series distintas por instalación y por clave. La rotación nunca borra otra serie.
    serie = hashlib.sha256(llave + os.fsencode(base.resolve())).hexdigest()[:16]
    patron = f"odinia-{serie}-"
    with tempfile.TemporaryDirectory() as tmp:
        datos = Path(tmp)
        instantanea(base, datos)
        informe = conciliar(datos)
        buffer = BytesIO()
        with ZipFile(buffer, "w", ZIP_DEFLATED) as z:
            z.writestr("inventario.json", json.dumps(dict(formato=1, totales=informe)))
            for archivo in datos.rglob("*"):
                if archivo.is_file() and archivo.name != "registry.json":
                    z.write(archivo, archivo.relative_to(datos))
    with tempfile.TemporaryDirectory(dir=directorio) as tmp:
        token = cifrado.encrypt(buffer.getvalue())
        salida = Path(tmp) / "copia"
        with salida.open("xb") as f:
            os.fchmod(f.fileno(), 0o600)
            f.write(token)
            f.flush()
            os.fsync(f.fileno())
        del token
        exigir(cifrado.decrypt(salida.read_bytes()) == buffer.getvalue(), "Falló la verificación.")
        sello = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        destino = directorio / (patron + sello + ".odin")
        os.link(salida, destino)
    archivos = sorted(p for p in directorio.iterdir() if p.is_file()
                      and not p.is_symlink() and re.fullmatch(patron + r"\d{8}T\d{12}Z\.odin", p.name))
    for antigua in archivos[:-conservar]:
        if antigua != destino:
            antigua.unlink(missing_ok=True)
    return destino, informe


def restaurar(copia, destino, clave):
    privado(clave)
    exigir(not destino.exists() and not destino.is_symlink(), "El destino debe ser nuevo.")
    try:
        contenido = Fernet(clave.read_bytes()).decrypt(copia.read_bytes())
    except InvalidToken:
        raise ValueError("La clave no corresponde o la copia fue alterada.") from None
    with tempfile.TemporaryDirectory(dir=destino.parent) as tmp:
        datos = Path(tmp) / "datos"
        datos.mkdir(mode=0o700)
        with ZipFile(BytesIO(contenido)) as z:
            inventario = json.loads(z.read("inventario.json"))
            exigir(inventario["formato"] == 1, "Formato de respaldo desconocido.")
            for nombre in z.namelist():
                if nombre == "inventario.json":
                    continue
                ruta = Path(nombre)
                exigir(not ruta.is_absolute() and ".." not in ruta.parts and
                       (nombre in (BASE, GESTION) or ruta.parts[0] == ".grail"), "Ruta inválida.")
                archivo = datos / ruta
                archivo.parent.mkdir(parents=True, exist_ok=True)
                with archivo.open("xb") as f:
                    os.fchmod(f.fileno(), 0o600)
                    f.write(z.read(nombre))
        informe = conciliar(datos)
        exigir(informe == inventario["totales"], "La conciliación no coincide con el inventario.")
        for registro in datos.glob(".grail/*/.grail/registry.json"):
            registro.unlink()  # El SDK lo regenerará con las rutas definitivas.
        datos.rename(destino)
    return destino / BASE, informe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    comandos = parser.add_subparsers(dest="accion", required=True)
    for accion in ("inicializar", "crear", "restaurar"):
        p = comandos.add_parser(accion)
        p.add_argument("--clave", type=Path, required=True)
        if accion == "crear":
            p.add_argument("--base", type=Path, default=os.getenv("OBRA_DB"), required=not os.getenv("OBRA_DB"))
            p.add_argument("--directorio", type=Path, required=True)
            p.add_argument("--conservar", type=int, default=7)
        elif accion == "restaurar":
            p.add_argument("--copia", type=Path, required=True)
            p.add_argument("--destino", type=Path, required=True)
    args = vars(parser.parse_args())
    accion = args.pop("accion")
    os.umask(0o077)
    try:
        if accion == "inicializar":
            inicializar(**args)
            print("Clave creada. Conserva otra copia segura por separado.")
        else:
            ruta, totales = (crear if accion == "crear" else restaurar)(**args)
            print(json.dumps(dict(ruta=str(ruta.resolve()), totales=totales), ensure_ascii=False))
    except (OSError, ValueError, sqlite3.Error, BadZipFile, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
