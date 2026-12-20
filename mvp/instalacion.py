"""Arranque sin importar el motor hasta disponer de la línea base de la demo."""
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
    "datos/asistencia.csv": "91720bcd6644d17ab3e2dc8109e066764aca9442cbf4852fba3c0e56a8c403da",
    "datos/avance.example.csv": "0ec9385b2287adad55b608bcf866b5f2013a4ac101881cc3b6a0c3811833d248",
    "datos/cierres_directos.example.csv": "ce9b72da6a33958d7a89ee1ac5f9cc4febd40c56eaa1dae4378bad288d687773",
    "datos/conciliaciones.example.csv": "bd89c89ff9bc277ecb868ad7d1f4671f0cfe95981e1ec10f16706961986a7579",
    "datos/costos_por_terminar.csv": "bc4c7656525ba3f73fc97beb4ed7ff2ed908f9c2fbcb98d6d8b1cf0199fde5ca",
    "datos/cuadrillas.example.csv": "5a6f5f38bc70506d1bacfa08edd1aaf9eb1158ddfd29382436e216d19c44ae2a",
    "datos/evidencias.example.csv": "79c438783b5871de2deda8b1ca6305e07aa0abc72780a4b28ad19b377da232d9",
    "datos/gastos_generales_reales.csv": "47f1fbed4917c5824c7c32884d79a8f110d1fc51b281640cd26e356e0c8b8fcc",
    "datos/horas_partida.csv": "5cdb25321e267995e66894cadb48e41c7cdb5346267469aebea618998c34cda5",
    "datos/inventario.example.csv": "94af3c21139cb98d9db20a86eba65127aec99ef3761495254b40ab2327f95d2c",
    "datos/obras.example.csv": "0bb25ffe9e85aa3e4a8f8a3e2d7408186e65032e3f8ac64735aadb1e642af032",
    "datos/oc_detalle.example.csv": "c07bfa21cfbcb792f7af54c96d5f1d4d03801a68442398ef19a67dfcc14b9278",
    "datos/partidas.example.csv": "9ec223533b399e358144630d42689e6295d46f46477edaca2f5ea1426ce88b8b",
    "datos/plan_cortes.example.csv": "b055cf54e584f9581892e98ff8553e8c27bc0023437e28dd567b78bf662fe72f",
    "datos/presupuesto_financiero.example.csv": "afc32cc656aa8fdbd737c797b125498994cff0d17b43dd5b12bba0a73ca0ed85",
    "datos/programa.example.csv": "cf6444fa86f11869a0f86cfd77e4971a97864eee93d9e688ec5e7fa3db9d8f59",
    "datos/soporte/dependencias_cpm.csv": "ad97c1d41640fc421801c58d5c40721d2afe684945210727d1cd1d135f7614be",
    "datos/soporte/ofertas_refuerzo.csv": "73c9cbbeafcdf1727c8691ec0a02e939ba5ba7772c7cc2646e39b299ac5c78fb",
    "datos/soporte/supuestos_ruta.csv": "281d82f4621e82584a1e13acdd44ac11e93acf8250e108b2e26ba982ab1f7583",
    "datos/soporte/tarifas_extension.csv": "2585ff2e38ab2e1cc31af7f37337a4798bdf62cf059a82ec53c45d6a1cb302fb",
    "datos/turno_eventos.example.csv": "b744f75113c0fc2e163c97205be580350b9c0a2d390ab562aefe1f667b69ce7a",
    "ejemplos/01_avance.csv": "179a246e6a568a745202e0a103dccea0317451b791b42a01b246192d8c1e2367",
    "ejemplos/02_costo.xlsx": "41efa495ab56b505ccb798051885619985c8cba4cbb87bac091c34d644f29554",
    "ejemplos/03_plazo.csv": "8ef1bd66b6d406f2577f20268822da9985390d7dfcb29010453b38eb1cfd4993",
    "ejemplos/04_ruta.xlsx": "b12d6902fd07169730a42118ece519bb785a04f8dea4439a3674d77abbbb1da9",
    "ejemplos/05_cierre.xlsx": "87d5ad43cb14a2fa1bac64fa5a1a09822215d6798ffa97dd492f6a08e02205ba",
    "ejemplos/06_recuperar.xlsx": "19e9d180347399abcc6bec3f04a8cca8fffed8a31f3ddea9e9a37005c5cc0fa3",
    "ejemplos/99_errores.csv": "f77cf3ec015f7e2836f41569eda700456a4006d508be1de0b7451f67f2edd5f7",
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


def ficha(cambios=None):
    db = os.environ.get("OBRA_DB", str(ROOT/"ensayos.sqlite3"))
    with closing(sqlite3.connect(db)) as con, con:
        if cambios is not None:
            con.execute("BEGIN IMMEDIATE")
        con.execute("""CREATE TABLE IF NOT EXISTS ficha_obra (
            id INTEGER PRIMARY KEY, nombre TEXT, ubicacion TEXT, responsable TEXT, revision INTEGER)""")
        registro = con.execute("SELECT nombre,ubicacion,responsable,revision FROM ficha_obra WHERE id=1").fetchone()
        campos = ("nombre","ubicacion","responsable")
        actual = dict(zip((*campos,"revision"),registro or ("Centro de servicios · simulación 01","","",0)))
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
