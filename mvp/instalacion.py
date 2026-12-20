"""Arranque sin importar el motor hasta disponer de la línea base de la demo."""
import csv
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import threading
from contextlib import closing
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
MAX = 6_000_000

BLOQUEO = threading.RLock()
_servicio = None
_al_abrir = None

# Huellas de las tablas y ejemplos sintéticos versionados.
ARCHIVOS = {
    "datos/apu_detalle.example.csv": "3073e8427b316cee127b39aad36d5fe4b915d6d3d8afb747a3520cc004e8e133",
    "datos/asistencia.csv": "95d37aa306d8cf4a9adf4925cf612098d6f3e6efbc92153c3afc850a5d200603",
    "datos/avance.example.csv": "b662a7517c0fee67bef85924a79a0b2fff73516f1af285861ebd5af01a7698e7",
    "datos/cierres_directos.example.csv": "9a1786aac0e65cb9df253ceca5cf3d64b276381ba3d85fd37e7ab9b4504c2684",
    "datos/conciliaciones.example.csv": "52b4afac6b9d482d2ae0971350d908eb8dbe3421f898f063f4b91d0415c05371",
    "datos/costos_por_terminar.csv": "4518bea8e84ca126905d354b24dffbe3c6de9d281f676cfd5fee4dd4501d69e8",
    "datos/cuadrillas.example.csv": "5a6f5f38bc70506d1bacfa08edd1aaf9eb1158ddfd29382436e216d19c44ae2a",
    "datos/evidencias.example.csv": "58d14b0d6b7c012c84a9466614dea22d0550fbce36c66d1339a469416963a835",
    "datos/gastos_generales_reales.csv": "c5a9b56c9546654c1385ab16978113a529f932ecaad30a94180f5b6f05704a55",
    "datos/horas_partida.csv": "bfd2bdca4ef8660466db16e5865ee19a5d8af0dd875c71c5b439d0fbc3b54be0",
    "datos/inventario.example.csv": "229dfd6b3f94ca906dfe596fa00a5ab5e1d2a35eacc88e7f36a5753d8a057ae4",
    "datos/obras.example.csv": "219520f0258035667929b247f0e542dd5a8c4f5337f627e484ca6d000a6780dd",
    "datos/oc_detalle.example.csv": "c07bfa21cfbcb792f7af54c96d5f1d4d03801a68442398ef19a67dfcc14b9278",
    "datos/partidas.example.csv": "6351084eb4cd1569854419ce8f1cd155254db2e992eae16dd0ecfe7ccd4cf09c",
    "datos/plan_cortes.example.csv": "53bd682e3814abd58b78f8c2eb5ef49a6f68691734cca6ad133c1e25cb6da03c",
    "datos/presupuesto_financiero.example.csv": "a27a8e60ef5bdb5cadc7d4df5e72b38648fe31117f7ebecfb74fb0154ae60455",
    "datos/programa.example.csv": "5847c0331023b8803e247a0ca8489aa9ccfd6e88f20aa5e89752504878c6608f",
    "datos/soporte/dependencias_cpm.csv": "ad97c1d41640fc421801c58d5c40721d2afe684945210727d1cd1d135f7614be",
    "datos/soporte/nombres.csv": "436416334783681f85b6569f6091c833b4f64941a9bca73a9d74f985c30dca52",
    "datos/soporte/ofertas_refuerzo.csv": "c254843aca0d71471b41207a54437714e318a3f44d7f0945a2ed9cc2f24325d3",
    "datos/soporte/supuestos_ruta.csv": "75ce0e1c0765f075b4b8b6048981abd13df0390c95a40eecfcf66b114d0f6b26",
    "datos/soporte/tarifas_extension.csv": "2585ff2e38ab2e1cc31af7f37337a4798bdf62cf059a82ec53c45d6a1cb302fb",
    "datos/turno_eventos.example.csv": "6c61cb93c661b8c5f9de2938870c9d906e2c5099dacb14a346f2ef0d4c7a180c",
    "ejemplos/01_avance.csv": "ba2416ea04194f3963e89fe9a3a78538d4307e94fbbbbeac18a4b1d8b6d6fbfe",
    "ejemplos/02_costo.xlsx": "fbaa9d7162ed01be9a81386dad4d9d1643b5a5a8872afcc5f8922e2420317ce8",
    "ejemplos/03_plazo.csv": "22b1d2dc61c25b4a020adbc3b55631c1673e63e6eb15047fc07c10ec1bda54bd",
    "ejemplos/04_ruta.xlsx": "e10a2d48a0b8d6a918c595f8a518e6a267bf7d9ec85d9d1fecfb3e2d9265dfbc",
    "ejemplos/05_cierre.xlsx": "0e9bb138e977ef8df3d6f7d1858d81ecdf8c5a7f073f29c3d7a7948e8250898f",
    "ejemplos/06_recuperar.xlsx": "6daad81191146b9c2c549999685c65990e2a30e5ca6bcfb5c3eddd0f9e64f74a",
    "ejemplos/99_errores.csv": "92f1eda478d911d0ae512af8ec9bc119afb5b0ec682fc2b3702acd1e3ae4bb8c",
}


def raiz():
    return ROOT/"demo"


def preparar(al_abrir=None):
    global _al_abrir
    _al_abrir = al_abrir


def activar():
    global _servicio
    with BLOQUEO:
        if _servicio is None:
            for nombre, huella in ARCHIVOS.items():
                p = raiz()/nombre
                if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=huella:
                    raise ValueError("Falta o cambió un archivo de la demo. Revisa " + nombre)
            import servicio
            servicio.preparar()
            if _al_abrir:
                _al_abrir()
            _servicio = servicio


def respuesta(obj, codigo=200):
    return codigo, "application/json", json.dumps(obj).encode(), None


def nombre_obra():
    """El nombre inicial es un dato de la obra. La ficha guardada por el usuario tiene prioridad."""
    with (raiz()/"datos"/"obras.example.csv").open(encoding="utf-8-sig", newline="") as archivo:
        return next(csv.DictReader(archivo))["nombre"]


def ficha(cambios=None):
    db = os.environ.get("OBRA_DB", str(ROOT/"ensayos.sqlite3"))
    with closing(sqlite3.connect(db)) as con, con:
        if cambios is not None:
            con.execute("BEGIN IMMEDIATE")
        con.execute("""CREATE TABLE IF NOT EXISTS ficha_obra (
            id INTEGER PRIMARY KEY, nombre TEXT, ubicacion TEXT, responsable TEXT, revision INTEGER)""")
        registro = con.execute("SELECT nombre,ubicacion,responsable,revision FROM ficha_obra WHERE id=1").fetchone()
        campos = ("nombre","ubicacion","responsable")
        actual = dict(zip((*campos,"revision"),registro or (nombre_obra(),"","",0)))
        if cambios is None:
            return actual
        if not isinstance(cambios,dict) or set(cambios)!=set(actual):
            raise ValueError("Revisa los campos de la ficha.")
        if type(cambios["revision"]) is not int or cambios["revision"]!=actual["revision"]:
            raise ValueError("La ficha cambió en otra ventana. Recarga la página.")
        valores = []
        for campo in campos:
            v = cambios[campo]
            if not isinstance(v,str) or not v.isprintable() or len(v)>100:
                raise ValueError("Usa hasta 100 caracteres por campo.")
            valores.append(v.strip())
        if len(valores[0])<2:
            raise ValueError("Indica un nombre de al menos dos caracteres.")
        nueva = (*valores,actual["revision"]+1)
        con.execute("INSERT OR REPLACE INTO ficha_obra VALUES(1,?,?,?,?)",nueva)
        return dict(zip((*campos,"revision"),nueva))


def responder(method, target, body=b"", *, usuario=None, autorizar=lambda: None):
    ruta = urlsplit(target).path
    if ruta == "/api/ficha":
        try:
            if method == "GET":
                return respuesta(ficha())
            if method != "POST" or len(body)>4096 or not body:
                raise ValueError("Solicitud inválida.")
            cambios = json.loads(body)
            if not isinstance(cambios,dict):
                raise ValueError("Ficha inválida.")
            return respuesta(ficha(cambios))
        except ValueError as exc:
            return respuesta(dict(error=str(exc)),422)
    if _servicio is not None:
        return _servicio.responder(method, target, body, usuario=usuario, autorizar=autorizar)
    return respuesta(dict(error="Carga la demo desde Obras."),503)
