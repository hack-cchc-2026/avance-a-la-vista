"""Ejecutor CLI aislado. El transporte simulado recorre el mismo gateway que el real."""

import asyncio
import http.client
import json
import os
import sqlite3
import tempfile
import time
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import chat_nativo
import consistencia
import gateway
import memoria_chat
import observabilidad
import proyector
import servicio
from juicio import evaluar_turno
from tareas import PREGUNTAS, guion


class SinPresupuesto(Exception):
    pass


class Transporte:
    """Contar antes del envío, incluso si la petición falla. Un límite por comparación completa."""

    def __init__(self, limite, enviar=None):
        self.limite = limite
        self.enviar = enviar
        self.llamadas = 0
        self.agotado = False
        self.error = False
        self.guion = iter(())

    def __call__(self, *args):
        if self.enviar is None:
            mensaje = next(self.guion, None)
            if mensaje is None:
                raise gateway.NoDisponible("El ciclo se salió del guion sintético.")
            self.llamadas += 1
            return {"choices": [{"message": mensaje}]}
        if self.llamadas >= self.limite:
            self.agotado = True
            raise gateway.LimiteProveedor("Presupuesto de prueba agotado.")
        self.llamadas += 1
        try:
            respuesta = self.enviar(*args)
            mensaje = respuesta["choices"][0]["message"]
            if not isinstance(mensaje, dict) or mensaje.get("role") != "assistant":
                raise ValueError
            return respuesta
        except (
            gateway.NoDisponible,
            OSError,
            http.client.HTTPException,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            RecursionError,
            OverflowError,
        ):
            self.error = True
            raise


@contextmanager
def obra():
    """La única obra accesible al Controller se inicializa con las tablas sintéticas versionadas."""
    with tempfile.TemporaryDirectory() as carpeta:
        db = Path(carpeta) / "sintetica.sqlite3"
        with patch.object(servicio, "DB", str(db)), patch.dict(os.environ, ODINIA_E5="", ODINIA_RERANKER=""):
            servicio.preparar()
            with closing(sqlite3.connect(db)) as con:
                asyncio.run(proyector.procesar(con, db.parent / ".grail" / db.name))
            yield db


def _historia(db, hilo):
    # El seguimiento comparte este contexto con su primer turno, nunca con otro ensayo.
    for i in range(14):
        ok = memoria_chat.guardar(
            db,
            usuario=1,
            obra=0,
            ensayo=1,
            version=1,
            hilo=hilo,
            pregunta=f"¿Qué indicaba el archivo histórico del sector secundario {i}?",
            respuesta="P040. Antecedente sustituido, entrega antigua 2031-01-09. "
            + "Acta histórica de las tareas de pintura y aseo, sin efecto en el programa. " * 15,
            supuestos=[],
            referencias=[],
        )
        if not ok:
            raise ValueError("No se pudo crear el historial sintético.")


def _uso(solicitudes, cantidad, tarifa):
    if not cantidad or len(solicitudes) != cantidad:
        return None, None
    tokens = coste = 0
    for s in solicitudes:
        entrada, salida = s.get("prompt_tokens"), s.get("completion_tokens")
        parcial = entrada is None or salida is None
        total = s.get("total_tokens")
        if total is None and parcial:
            return None, None
        tokens += total if total is not None else entrada + salida
        if not tarifa or parcial:
            coste = None
        elif coste is not None:
            coste += (entrada * tarifa[0] + salida * tarifa[1]) / 1_000_000
    return tokens, coste


def ejecutar(db, tarea, transporte, perfil, clave, estrategia, tarifa):
    hilo = str(uuid4())
    if tarea == "seguimiento":
        _historia(db, hilo)
    presupuesto = json.dumps({"*": {"ventana": consistencia.ESTRATEGIAS[estrategia]}})
    transporte.error = False
    previas = transporte.llamadas
    fases, solicitudes = {}, []
    inicio = time.perf_counter()
    with (
        patch.object(gateway, "_perfil", return_value=(perfil, clave)),
        patch.object(gateway, "_enviar", transporte),
        patch.dict(os.environ, ODINIA_PRESUPUESTOS=presupuesto),
    ):
        for turno in PREGUNTAS[tarea]:
            if transporte.enviar is None:
                transporte.guion = guion(turno)
            b = {
                "pregunta": turno.pregunta,
                "modo": "chat",
                "version": 1,
                "hilo": hilo,
                "consentimiento": True,
            }
            with tempfile.TemporaryDirectory() as carpeta, patch.dict(os.environ, ODINIA_TRAZAS=carpeta):
                eventos = [
                    json.loads(x) for x in chat_nativo.transmitir(db, servicio.panel, b, 1, lambda: None)
                ]
                if transporte.agotado:
                    raise SinPresupuesto
                trazas = observabilidad._almacen(carpeta)
                if len(trazas) != 1:
                    raise ValueError("Falta la traza aislada de AG18.")
                traza = trazas[0]
            solicitudes.extend(traza["presupuestos"])
            resultado = evaluar_turno(turno, eventos, traza)
            for k, valor in resultado.items():
                if fases.get(k) is None or valor is False:
                    fases[k] = valor
            if transporte.error or eventos[-1]["tipo"] != "resultado":
                break
    ms = round(1000 * (time.perf_counter() - inicio), 2)
    tokens, coste = _uso(solicitudes, transporte.llamadas - previas, tarifa)
    return {
        "tarea": tarea,
        "ms": ms,
        "tokens": tokens,
        "usd": coste,
        "proveedor": transporte.error,
        "fases": fases,
    }
