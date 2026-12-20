"""Trazas opcionales del operador. Nunca se adjuntan a los mensajes ni al chat."""

import json
import logging
import os
import re
import sqlite3
import stat
import time
from contextlib import closing
from contextvars import ContextVar
from functools import wraps
from pathlib import Path

_ACTIVA = ContextVar("traza_grail", default=None)
MAX_TURNOS = 120
MAX_EDAD = 24 * 3600
MAX_CANDIDATOS = 20
_MODOS = {"local", "cascade", "document", "global"}
_ESTADOS = {
    "verificada",
    "sin_resultados",
    "pendiente",
    "parcial",
    "no_disponible",
    "inconsistente",
    "desactualizada",
}


def _milisegundos(inicio):
    return round(1000 * (time.perf_counter() - inicio), 2)


def _almacen(directorio, registro=None):
    raiz = Path(directorio)
    if not raiz.is_absolute() or raiz.resolve() != raiz or os.name != "posix":
        raise PermissionError("Se requiere un directorio privado absoluto.")
    info = raiz.stat()
    if info.st_uid != os.geteuid() or not stat.S_ISDIR(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o700:
        raise PermissionError("El registro exige directorio propio con permisos 0700.")
    ruta = raiz / "calidad.sqlite3"
    descriptor = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(descriptor)
        if (
            info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600
            or not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
        ):
            raise PermissionError("El archivo de trazas debe ser privado.")
    finally:
        os.close(descriptor)
    with closing(sqlite3.connect(ruta, timeout=0.1)) as db, db:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("CREATE TABLE IF NOT EXISTS trazas(id INTEGER PRIMARY KEY, fecha INTEGER, datos TEXT)")
        ahora = int(time.time())
        db.execute("DELETE FROM trazas WHERE fecha <= ?", (ahora - MAX_EDAD,))
        if registro is not None:
            db.execute("INSERT INTO trazas(fecha,datos) VALUES (?,?)", (ahora, json.dumps(registro)))
        db.execute(
            "DELETE FROM trazas WHERE id NOT IN (SELECT id FROM trazas ORDER BY id DESC LIMIT ?)",
            (MAX_TURNOS,),
        )
        if registro is None:
            return [
                dict(fecha=fecha, **json.loads(datos))
                for fecha, datos in db.execute("SELECT fecha,datos FROM trazas ORDER BY id DESC")
            ]


class _Turno:
    def __init__(self):
        self.inicio = time.perf_counter()
        self.consultas = []
        self.alias = {}
        self.correcciones = 0
        self.proveedor_ms = []
        self.presupuestos = []
        self.relecturas = 0
        self.consulta_ms = 0
        self.verificaciones = 0
        self.fase = "planificacion"
        self.incidencias = {}

    def etiqueta(self, tipo, valor):
        # El mapa se destruye al finalizar. No permite correlacionar usuarios o turnos.
        clave = (tipo, str(valor))
        return self.alias.setdefault(clave, f"{tipo}{len(self.alias) + 1}")

    def fuente(self, candidato):
        return {
            "fuente": self.etiqueta("F", candidato.get("fuente")),
            "fragmento": self.etiqueta(
                "B",
                # F4 puede repetirse en varias actas. El ranking usa observación#F4.
                candidato.get("recuperar_con")
                or candidato.get("fragmento")
                or candidato.get("id")
                or candidato.get("observacion"),
            ),
        }

    def evento(self, evento):
        tipo = evento["tipo"]
        if tipo == "bloqueo":
            codigo = evento["datos"]["codigo"]
            if codigo in {"plan_invalido", "herramienta_rechazada", "cita_invalida", "filtros_invalidos"}:
                self.incidencias[codigo] = self.incidencias.get(codigo, 0) + 1
        if tipo == "herramienta" and evento.get("codigo") == "GRAIL" and self.consultas:
            self.consultas[-1]["referencia"] = evento["referencia"]
        if tipo == "relectura":
            self.relecturas += 1
        if tipo == "plan":
            self.fase = "recuperacion" if "buscar_grail" in evento["herramientas"] else "ejecucion"
        if tipo == "consulta":
            self.consulta_ms = evento["ms"]
            self.fase = "generacion" if evento["ronda"] else "planificacion"
        if tipo == "proveedor":
            self.proveedor_ms.append(evento["ms"] - self.consulta_ms)
            self.consulta_ms = evento["ms"]
        if tipo == "verificacion":
            self.fase = "validacion"
            self.verificaciones += 1
        if tipo == "correccion":
            self.correcciones += 1

    def finalizar(self, resultado):
        estado = "error"
        citas = []
        objetivos = []
        if resultado:
            objetivos = resultado.get("suficiencia", [])
            if resultado.get("aclaracion"):
                estado = "aclaracion"
            elif resultado.get("parcial"):
                estado = "parcial"
            elif any(o["estado"] == "solo_cita" for o in objetivos):
                estado = "sin_verificar"
            else:
                estado = "validada"
            citas = [r for r in resultado["referencias"] if re.fullmatch(r"E[0-9]+", r)]
            for consulta in self.consultas:
                ref = consulta.get("referencia")
                consulta["citada"] = ref in citas
                for paso in resultado["pasos"]:
                    if paso["solicitud"]["referencia"] == ref:
                        consulta["filas_vinculadas"] = sorted(
                            {
                                int(m[1]) + 1
                                for h in paso.get("hechos", [])
                                if (m := re.match(r"^/evidencias/(\d+)/", h.get("ruta", "")))
                            }
                        )
        recuperacion = (resultado or {}).get("recuperacion", {})
        return {
            "presupuestos": self.presupuestos,
            "incidencias": self.incidencias,
            "relecturas": self.relecturas,
            "recuperacion": {
                k: recuperacion[k]
                for k in (
                    "intentos",
                    "reintentos",
                    "recuperaciones",
                    "duplicadas_evitadas",
                    "espera_ms",
                    "duracion_ms",
                    "bloqueos",
                )
                if type(recuperacion.get(k)) is int and 0 <= recuperacion[k] < 2**31
            },
            "ms": _milisegundos(self.inicio),
            "estado": estado,
            "citas": citas,
            "objetivos": len(objetivos),
            "confirmados": sum(o["estado"] == "confirmada" for o in objetivos),
            "fase_error": None if resultado else self.fase,
            "verificaciones": self.verificaciones,
            "correcciones": self.correcciones,
            "proveedor_ms": self.proveedor_ms,
            "consultas": self.consultas,
        }


def presupuesto(medidas, uso):
    """Las estimaciones internas y los tokens medidos por la API se registran por separado."""
    turno = _ACTIVA.get()
    if turno is None:
        return
    ficha = {
        k: medidas[k]
        for k in ("entrada", "antes", "ventana", "reserva", "abreviadas", "pares_omitidos")
        if type(medidas.get(k)) is int and 0 <= medidas[k] < 2**31
    }
    if medidas.get("fase") in ("plan", "auditoria", "investigacion", "respuesta"):
        ficha["fase"] = medidas["fase"]
    if isinstance(uso, dict):
        for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
            if type(uso.get(k)) is int and 0 <= uso[k] < 2**31:
                ficha[k] = uso[k]
    turno.presupuestos.append(ficha)


def registrar(investigar):
    """Aislar cada generador incluso cuando se alternen turnos en el mismo hilo."""

    @wraps(investigar)
    def flujo(*args, **kwargs):
        directorio = os.getenv("ODINIA_TRAZAS")
        eventos = investigar(*args, **kwargs)
        if not directorio:
            yield from eventos
            return
        traza = _Turno()
        resultado = None
        try:
            while True:
                token = _ACTIVA.set(traza)
                try:
                    evento = next(eventos, None)
                finally:
                    _ACTIVA.reset(token)
                if evento is None or evento["tipo"] == "resultado":
                    resultado = evento
                    break
                traza.evento(evento)
                yield evento
        finally:
            eventos.close()
            try:
                _almacen(directorio, traza.finalizar(resultado))
            except (OSError, sqlite3.Error, ValueError, RuntimeError):
                logging.getLogger(__name__).warning("Registro de calidad local no disponible.")
        if resultado is not None:
            yield resultado

    return flujo


def consulta(buscar):
    @wraps(buscar)
    def lectura(**filtros):
        turno = _ACTIVA.get()
        if turno is None:
            return buscar(**filtros)
        inicio = time.perf_counter()
        parametros = {
            k: turno.etiqueta("P", filtros[k])
            for k in ("observacion", "fuente", "categoria", "entidad")
            if k in filtros
        }
        modo = filtros.get("modo", "cascade")
        limite = filtros.get("limite", 8)
        registro = {
            "consulta": turno.etiqueta("Q", filtros["consulta"]) if "consulta" in filtros else None,
            "modo": modo if modo in _MODOS else None,
            "limite": limite if type(limite) is int and 1 <= limite <= 8 else None,
            "filtros": parametros,
            "estado": "error",
            "candidatos": [],
            "seleccion": [],
        }
        turno.consultas.append(registro)
        try:
            datos = buscar(**filtros)
            estado = datos.get("estado")
            registro["estado"] = estado if estado in _ESTADOS else "otro"
            registro["seleccion"] = [turno.fuente(e) for e in datos.get("evidencias", [])]
            return datos
        finally:
            if registro["estado"] in {"error", "desactualizada", "no_disponible"}:
                registro["candidatos"].clear()
                registro.pop("total_candidatos", None)
                registro.pop("linea_base", None)
            registro["ms"] = _milisegundos(inicio)

    return lectura


def ranking(orden, listas):
    """Las posiciones se refieren a la fusión antes del recorte y deduplicación por documento."""
    turno = _ACTIVA.get()
    if turno is None or not turno.consultas:
        return
    actual = turno.consultas[-1]
    actual["total_candidatos"] = len(orden)
    for posicion, candidato in enumerate(orden[:MAX_CANDIDATOS], 1):
        procedencia = candidato["procedencia"]
        rangos = procedencia["rangos"]
        canales = {
            k: {"posicion": n, "puntaje": round(listas[k][n - 1]["puntaje"], 8)} for k, n in rangos.items()
        }
        actual["candidatos"].append(
            dict(
                **turno.fuente(candidato),
                posicion=posicion,
                canales=canales,
                rrf=procedencia["rrf"],
                logit=procedencia.get("logit"),
            )
        )


def linea_base(candidatos):
    """El puntaje de los originales de la demo es léxico. Mantenerlo separado de RRF."""
    turno = _ACTIVA.get()
    if turno is None or not turno.consultas:
        return
    turno.consultas[-1]["linea_base"] = {
        "total": len(candidatos),
        "candidatos": [
            {**turno.fuente(fila), "posicion": i, "puntaje": puntos}
            for i, (puntos, fila) in enumerate(candidatos[:MAX_CANDIDATOS], 1)
        ],
    }


if __name__ == "__main__":
    if not os.getenv("ODINIA_TRAZAS"):
        raise SystemExit("Indica el directorio privado de trazas en ODINIA_TRAZAS.")
    print(json.dumps(_almacen(os.environ["ODINIA_TRAZAS"]), ensure_ascii=False, indent=2))
