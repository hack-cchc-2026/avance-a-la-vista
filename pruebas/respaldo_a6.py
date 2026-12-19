"""Exportar solo la aplicación nativa y los datos de ensayo de un commit."""
import argparse
import hashlib
import io
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def incluir(ruta):
    p = Path(ruta)
    if any(x.startswith(".") for x in p.parts):
        return False
    if ruta in ("confiabilidad/inferencia.py","mvp/iniciar.bat","docs/ENSAYO_A6.md"):
        return True
    if p.parent.as_posix()=="mvp":
        return p.suffix==".py" and not p.name.startswith("test_")
    if ruta.startswith("mvp/web/"):
        return p.suffix in {".html",".js",".css",".woff",".svg",".txt"}
    if ruta.startswith(("mvp/demo/","pruebas/cortes-semanales/")):
        return p.suffix in {".csv",".xlsx"}
    return ruta.startswith("mvp/demo-documental/") and p.suffix==".txt"


def crear(destino):
    sha = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    # git archive fija la versión de despliegue aun al extraer sin Git.
    datos = subprocess.check_output(["git","archive","--format=zip",sha,"mvp","confiabilidad/inferencia.py","docs/ENSAYO_A6.md",
                                    "pruebas/cortes-semanales"],cwd=ROOT)
    with zipfile.ZipFile(io.BytesIO(datos)) as fuente:
        nombres = sorted(n for n in fuente.namelist() if incluir(n))
        if sha.encode() not in fuente.read("mvp/despliegue.py"):
            raise ValueError("Falta la regla export-subst en .gitattributes")
        if len([n for n in nombres if n.startswith("mvp/demo/")])!=29:
            raise ValueError("Revisar los archivos de la demo antes de distribuir")
        with zipfile.ZipFile(destino,"x",compression=zipfile.ZIP_DEFLATED) as z:
            def escribir(nombre,contenido):
                info = zipfile.ZipInfo("OdinIA/"+nombre,fuente.getinfo("mvp/iniciar.py").date_time)
                info.create_system = 3
                z.writestr(info,contenido,compress_type=zipfile.ZIP_DEFLATED)
            for n in nombres:
                escribir(n,fuente.read(n))
            escribir("LEEME.txt",f"""OdinIA · Respaldo local · {sha}

Extrae todo en una carpeta nueva con permisos de escritura. Necesitas Python 3.10+
con SQLite y un navegador. No necesitas Git, Node, internet ni claves de IA.

Desde la carpeta OdinIA ejecuta
    python3 mvp/iniciar.py --puerto 8776
En Windows usa
    py -3 mvp/iniciar.py --puerto 8776

Abre http://127.0.0.1:8776/ y crea una cuenta propia. Pulsa Cargar datos demo.
En Chat usa Reglas locales. El guion está en docs/ENSAYO_A6.md.
Para salir pulsa Ctrl+C en la terminal. Las bases quedan en mvp/.
Para empezar desde cero extrae el ZIP en otra carpeta. No redistribuyas la carpeta usada.
""")
    return sha,hashlib.sha256(destino.read_bytes()).hexdigest()


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("zip",type=Path)
    args = parser.parse_args()
    print(*crear(args.zip))
