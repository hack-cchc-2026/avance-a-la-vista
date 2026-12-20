"""E250. Ejecución serial, con un único escritor y un asiento por intento."""

import json
import math
import sqlite3
import statistics
import time
from contextlib import closing, contextmanager
from functools import partial
from itertools import groupby
from unittest.mock import patch

import escenario
import gateway
import harness


class Pausa(Exception):
    """El operador puede continuar el lote con el mismo manifiesto."""


@contextmanager
def abrir(carpeta, manifiesto, reanudar):
    carpeta.mkdir(mode=0o700, parents=True, exist_ok=True)
    # El cierre del proceso libera el candado incluso si la última llamada quedó en vuelo.
    with closing(sqlite3.connect(carpeta / "escritor.sqlite3", timeout=0)) as candado:
        try:
            candado.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            raise Pausa("Ya hay un ejecutor en este lote.") from None
        with closing(sqlite3.connect(carpeta / "serie.sqlite3", isolation_level=None)) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS serie(datos TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS intentos(
                    id TEXT, fase INTEGER, intento INTEGER, inicio TEXT DEFAULT CURRENT_TIMESTAMP,
                    estado TEXT DEFAULT 'en_curso', causa TEXT, llamadas INTEGER DEFAULT 0,
                    ms INTEGER, espera_ms INTEGER DEFAULT 0, comprobaciones TEXT DEFAULT '[]',
                    PRIMARY KEY(id, fase, intento));
            """)
            actual = db.execute("SELECT datos FROM serie").fetchone()
            if not actual and not reanudar:
                db.execute("INSERT INTO serie VALUES(?)", (json.dumps(manifiesto),))
            elif not actual or json.loads(actual[0]) != manifiesto:
                raise Pausa("La versión, el perfil, los casos o las fuentes del lote no coinciden.")
            elif not reanudar:
                raise Pausa("El lote ya existe. Usa --reanudar o elige otro directorio.")
            db.execute(
                "UPDATE intentos SET estado='pendiente', causa='interrumpido' WHERE estado='en_curso'"
            )
            yield db


def informe(carpeta):
    ruta = (carpeta / "serie.sqlite3").resolve()
    with closing(sqlite3.connect(ruta.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        manifiesto = json.loads(db.execute("SELECT datos FROM serie").fetchone()[0])
        filas = [dict(f) for f in db.execute("SELECT * FROM intentos ORDER BY rowid")]
    for f in filas:
        f["comprobaciones"] = json.loads(f["comprobaciones"])
    ultimos = {(f["id"], f["fase"]): f for f in filas}
    resueltos = [f for f in ultimos.values() if f["estado"] not in ("en_curso", "pendiente")]
    tiempos = sorted(f["ms"] for f in resueltos if f["llamadas"] and f["ms"] is not None)
    pendiente = manifiesto["cantidad"] - len(resueltos)
    proveedor = "sin_comprobar"
    for fila in filas:
        if fila["comprobaciones"]:
            proveedor = fila["comprobaciones"][-1]
        if fila["estado"] == "pendiente" and fila["causa"] != "presupuesto":
            proveedor = fila["causa"]
        elif fila["llamadas"] and fila["estado"] not in ("pendiente", "en_curso"):
            proveedor = "respondio"
    return dict(
        **manifiesto,
        pendientes=pendiente,
        ultimo_estado_proveedor=proveedor,
        intentos=filas,
        llamadas=sum(f["llamadas"] for f in filas),
        espera_ms=sum(f["espera_ms"] for f in filas),
        mediana_ms=statistics.median(tiempos) if tiempos else None,
        p95_ms=tiempos[math.ceil(0.95 * len(tiempos)) - 1] if tiempos else None,
    )


def causa(exc):
    if isinstance(exc, gateway.LimiteProveedor):
        return "limite_proveedor"
    if isinstance(exc, gateway.InterrupcionProveedor):
        return "caida"
    if isinstance(exc, gateway.RechazoProveedor):
        return "rechazo_proveedor"
    return "respuesta_invalida"


class Serie:
    al_recuperar = None

    def __init__(self, db, perfil, clave, max_llamadas, notificar=print):
        self.db = db
        self.perfil, self.clave = perfil, clave
        self.restantes = max_llamadas
        self.notificar = notificar
        self.enviar = gateway._enviar
        self.rechazos = 0
        self.comprobar = True
        self.pausa = 0

    def pendientes(self, casos):
        for c in casos:
            fila = self.db.execute(
                "SELECT intento,estado FROM intentos WHERE id=? AND fase=? ORDER BY intento DESC LIMIT 1",
                (c.id, c.fase),
            ).fetchone()
            if not fila or fila[1] == "pendiente":
                yield c, fila[0] + 1 if fila else 1

    def ejecutar(self, casos, datos):
        pendientes = list(self.pendientes(casos))
        with (
            patch.object(gateway, "_perfil", return_value=(self.perfil, self.clave)),
            patch.object(gateway, "opciones", return_value=[{"id": "deepseek"}]),
        ):
            for k, grupo in groupby(pendientes, key=lambda par: (par[0].obra, par[0].fase)):
                if not self.restantes:
                    raise Pausa("Presupuesto alcanzado.")
                with escenario.preparar(datos[k]) as consultar:
                    for caso, numero in grupo:
                        if not self.restantes:
                            raise Pausa("Presupuesto alcanzado.")
                        turno = partial(consultar, partida=caso.partida) if caso.partida else consultar
                        self.intento(caso, numero, turno)

    def actualizar(self, asignacion, *valores):
        self.db.execute(
            f"UPDATE intentos SET {asignacion} WHERE id=? AND fase=? AND intento=?",
            (*valores, *self.actual),
        )

    def avisar(self, estado):
        codigo, fase, intento = self.actual
        self.notificar(f"{codigo} · fase {fase} · intento {intento} · {estado}")

    def esperar(self, segundos):
        if segundos:
            self.avisar(f"espera de {segundos} s")
            inicio = time.monotonic()
            time.sleep(segundos)
            self.actualizar("espera_ms=espera_ms+?", round(1000 * (time.monotonic() - inicio)))

    def catalogo(self):
        # GET de salud, como máximo dos lecturas. Un 4xx permanente detiene inmediatamente.
        estados = []
        for intento in range(2):
            try:
                modelos = gateway.modelos(self.perfil, self.clave)
                if self.perfil["modelo"] not in modelos:
                    raise gateway.RechazoProveedor("Modelo no anunciado.")
                self.comprobar = False
                estado = "disponible"
            except gateway.NoDisponible as exc:
                estado = causa(exc)
            estados.append(estado)
            self.actualizar("comprobaciones=?", json.dumps(estados))
            self.avisar("catálogo " + estado)
            if not self.comprobar:
                return
            if self.rechazos or intento or estado not in ("caida", "limite_proveedor"):
                self.actualizar("estado='pendiente', causa=?", estado)
                raise Pausa("Catálogo inaccesible. Se suspendieron los envíos.")
            self.esperar(5)

    def solicitar(self, *args):
        # Se reserva el cupo ANTES de cada POST. Nunca se reenvía un POST automáticamente.
        if self.fallo:
            raise gateway.NoDisponible("Envíos detenidos en este intento.")
        if not self.restantes:
            self.fallo = "presupuesto"
            raise gateway.LimiteProveedor("Fin del presupuesto de ensayo.")
        self.restantes -= 1
        self.actualizar("llamadas=llamadas+1")
        try:
            respuesta = self.enviar(*args)
        except (ValueError, TypeError, AttributeError, RecursionError):
            self.fallo = "respuesta_invalida"
            raise gateway.NoDisponible("Respuesta del proveedor ilegible.") from None
        except gateway.NoDisponible as exc:
            self.fallo = causa(exc)
            self.rechazos += 1
            raise
        self.rechazos = 0
        return respuesta

    def intento(self, caso, numero, consultar):
        self.actual = caso.id, caso.fase, numero
        self.db.execute("INSERT INTO intentos(id,fase,intento) VALUES(?,?,?)", self.actual)
        self.esperar(self.pausa)
        if self.comprobar:
            self.catalogo()
        self.avisar("consultando al proveedor")
        self.fallo = None
        inicio = time.monotonic()
        with patch.object(gateway, "_enviar", self.solicitar):
            estado, motivo = medir(consultar, caso.pregunta, self.al_recuperar)
        ms = round(1000 * (time.monotonic() - inicio))
        if estado == "pendiente" and not self.fallo:
            self.fallo = motivo
        if self.fallo:
            estado, motivo = "pendiente", self.fallo
        self.finalizar(estado, motivo, ms)
        self.avisar(f"{estado} · {motivo or 'sin bloqueo'} · {ms} ms")
        if self.rechazos >= 2 or self.fallo in ("presupuesto", "rechazo_proveedor", "respuesta_invalida"):
            raise Pausa("Envíos suspendidos. Revisa el proveedor y el presupuesto.")
        self.comprobar = bool(self.fallo)
        self.pausa = 5 if self.fallo else 1

    def finalizar(self, estado, motivo, ms):
        self.actualizar("estado=?, causa=?, ms=?", estado, motivo, ms)


def medir(consultar, pregunta, al_recuperar=None):
    """Conservar solo la fase y el código del rechazo. Nunca el contenido de la excepción."""
    investigar = harness.investigar
    fase = "plan_invalido"

    def observar(*args, **kwargs):
        nonlocal fase
        for evento in investigar(*args, **kwargs):
            if al_recuperar and evento["tipo"] == "herramienta":
                al_recuperar(evento["codigo"], evento["datos"])
            if evento["tipo"] in ("objetivos", "plan", "herramienta"):
                fase = "herramienta_rechazada"
            elif evento["tipo"] == "verificacion":
                fase = "cita_invalida"
            yield evento

    with patch.object(harness, "investigar", observar):
        try:
            resultado = consultar(pregunta)
        except gateway.NoDisponible as exc:
            return "pendiente", causa(exc)
        except PermissionError:
            # El aislamiento tras una lectura documental puede rechazar una acción del modelo.
            # No repetir ni cambiar el alcance. El siguiente caso tiene un contexto independiente.
            return "error", "fuera_de_alcance"
        except ValueError:
            return "error", fase
    motivo = resultado.get("parcial")
    if motivo:
        return "parcial", motivo
    return ("aclaracion" if resultado["aclaracion"] else "final"), None
