"""Política de recuperación del turno. Solo se exponen códigos y causas controladas."""

import time
from dataclasses import dataclass, field

import gateway
import resguardo
import supervisor_grail
from afirmaciones import normalizar

ESPERA = 0.1  # Una sola espera corta por turno. No bloquear esperando al proyector.
CAUSAS = {
    "sin_resultados": "Los filtros no devolvieron coincidencias.",
    "sin_hechos": "El acta carece de hechos verificables. Busca otra fuente autorizada o pide la medición.",
    "filtrado": "La lectura está limitada por permisos o privacidad. Respeta el alcance autorizado.",
    "truncamiento": "Una evidencia supera el límite de caracteres. Acota la búsqueda.",
    "memoria_desactivada": "Memoria documental desactivada. Usa otra fuente autorizada sin recomendar esperar.",
    "sincronizacion": "La memoria aún no confirma la revisión solicitada.",
    "sin_cotizacion": "Falta cotización de refuerzo para esta dotación.",
    "sin_conciliar": "Falta conciliar los materiales de la simulación.",
    "no_disponible": "La fuente no está disponible para verificar esta consulta.",
    "transitorio": "La lectura se interrumpió o excedió su tiempo.",
    "filtros_invalidos": "Los filtros no cumplen el contrato de consulta.",
    "plan_invalido": "Falta precisar el alcance antes de consultar la obra.",
    "herramienta_rechazada": "Revisa los parámetros de la herramienta o pide el dato que falta.",
    "cita_invalida": "Falta verificar la correspondencia entre el dato y su fuente.",
    "duplicada": "Esta consulta ya se ejecutó en el turno.",
    "sin_supuesto": "La dotación carece de condiciones auditadas.",
    "limite_proveedor": "El proveedor limitó las consultas.",
    "proveedor": "El proveedor no completó la solicitud.",
}
# Una fuente alternativa solo es pertinente si figura en la misma meta auditada.
ACCIONES = {
    "sin_resultados": "reformular",
    "sin_hechos": "reformular",
    "truncamiento": "reformular",
    "filtros_invalidos": "corregir_filtros",
    "plan_invalido": "aclarar",
    "herramienta_rechazada": "corregir_filtros",
    "cita_invalida": "revisar_citas",
    "duplicada": "reformular",
    "sin_supuesto": "aclarar",
    "sin_cotizacion": "parcial",
    "sin_conciliar": "parcial",
    "limite_proveedor": "detener",
    "proveedor": "detener",
}


class FiltroInvalido(ValueError):
    """Rechazo de los filtros por la función de lectura, distinto del control de acceso."""


def proveedor(exc):
    return "limite_proveedor" if isinstance(exc, gateway.LimiteProveedor) else "proveedor"


def sincronizando(datos):
    return datos.get("estado") == "pendiente" or bool(datos.get("pendientes") or datos.get("escribiendo"))


def clasificar(nombre, datos):
    """Clasificar el sobre de la herramienta, sin interpretar consultas ni documentos."""
    estado = normalizar(datos.get("estado", ""))
    if datos.get("filtrado") and nombre in ("buscar_grail", "reconstruir_actas"):
        return "filtrado"
    if estado in {"no_disponible", "inconsistente", "desactualizada", "sin memoria verificada disponible"}:
        return "no_disponible"
    if (nombre in ("consultar_avance_corte", "consultar_parte_personal")
            and estado == "pendiente" and supervisor_grail.habilitado is False):
        return "memoria_desactivada"
    if nombre in ("buscar_grail", "reconstruir_actas", "conciliar_cambios", "conciliar_retrabajo", "comparar_despachos", "conciliar_estado_pago", "conciliar_inventario"):
        if datos.get("filtrado"):
            return "no_disponible"
        if sincronizando(datos):
            if supervisor_grail.habilitado is False and not datos.get("escribiendo"):
                return "memoria_desactivada"
            return "sincronizacion"
        if estado == "parcial" and not datos.get("truncamiento"):
            return "no_disponible"
        if estado == "sin_resultados" or datos.get("evidencias") == []:
            if datos.get("truncamiento"):
                return "truncamiento"
            if datos.get("sin_hechos"):
                return "sin_hechos"
            return "sin_resultados"
    if nombre == "simular_dotacion":
        if datos.get("alza_aplicada") is False:
            return "sin_conciliar"
        if datos.get("tiene_cotizacion", datos.get("cotizacion_disponible")) is False:
            return "sin_cotizacion"
    if set(datos) == {"falta"} or estado == "partida ausente en el cierre" or datos.get("total") == 0:
        return "sin_resultados"
    return None


def corregible(nombre, args, herramienta, metas):
    # Fuentes de cartera y argumentos de ámbito quedan fuera del mecanismo de corrección.
    return (
        (nombre == "buscar_grail" or any(nombre in m["herramientas"] for m in metas))
        and isinstance(args, dict)
        and args.keys() <= herramienta.parametros.keys()
        and (
            "fuente" not in herramienta.parametros
            or args.get("fuente") in herramienta.parametros["fuente"]["enum"]
        )
    )


@dataclass
class Recuperacion:
    intentos: int = 0
    reintentos: int = 0
    duplicadas: int = 0
    espera_ms: int = 0
    bloqueos: int = 0
    afectados: set = field(default_factory=set)
    rechazada: str = ""

    def registrar(self, codigo, nombre, metas, catalogo, reintento=False):
        self.bloqueos += 1
        if codigo == "herramienta_rechazada":
            self.rechazada = nombre
        self.duplicadas += int(codigo == "duplicada")
        afectadas = [m for m in metas if nombre in m["herramientas"]]
        if codigo == "sin_cotizacion":
            afectadas = [m for m in afectadas if necesita_cotizacion(m)]
        self.afectados.update(m["id"] for m in afectadas)
        alternativas = sorted(
            {h for m in afectadas for h in m["herramientas"] if h != nombre and h in catalogo}
        )
        accion = ACCIONES.get(codigo, "otra_fuente" if alternativas else "parcial")
        causa = CAUSAS[codigo]
        if codigo == "herramienta_rechazada" and nombre == "reconstruir_actas":
            causa = ("Verifica la partida y pide la fecha de corte o el número de promesa si faltan. "
                     "Usa fecha_hecho en AAAA-MM-DD o al_emitir sin combinarlo con otros filtros.")
        return {
            "codigo": codigo,
            "causa": causa,
            "herramienta": nombre,
            "reintentable": reintento,
            "accion": "esperar_y_reintentar" if reintento else accion,
            "alternativas": alternativas,
            "objetivos": [m["id"] for m in afectadas],
        }

    def resumen(self, ms, balance):
        confirmados = {m["id"] for m in balance if m["estado"] == "confirmada"}
        return {
            "intentos": self.intentos,
            "reintentos": self.reintentos,
            "recuperaciones": len(self.afectados & confirmados),
            "duplicadas_evitadas": self.duplicadas,
            "espera_ms": self.espera_ms,
            "duracion_ms": ms,
            "bloqueos": self.bloqueos,
        }

    def ejecutar(self, nombre, herramienta, args, control, margen, metas, catalogo, evento):
        """Los reintentos consumen acciones. Las lecturas del mismo lote conservan su cupo."""
        while True:
            control()
            self.intentos += 1
            try:
                datos = herramienta.ejecutar(**args)
            except (TimeoutError, ConnectionError):
                datos, codigo = None, "transitorio"
            except FiltroInvalido:
                datos, codigo = None, "filtros_invalidos"
            except resguardo.ContenidoReservado:
                raise
            except ValueError:
                if not metas:
                    raise ValueError("La herramienta rechazó la consulta.") from None
                datos, codigo = None, "herramienta_rechazada"
            else:
                codigo = clasificar(nombre, datos) if isinstance(datos, dict) else None
                if nombre == self.rechazada:
                    self.rechazada = ""
            if codigo == "memoria_desactivada":
                # Conservar la vigencia y los antecedentes históricos del turno.
                datos = dict(datos, memoria_desactivada=True)
            restante = control()
            if not codigo:
                return datos, None
            if codigo == "sin_cotizacion" and not any(
                nombre in m["herramientas"] and necesita_cotizacion(m) for m in metas
            ):
                return datos, None
            repetir = (
                herramienta.reintento_seguro
                and codigo in ("transitorio", "sincronizacion")
                and not self.reintentos
                and margen > 0
                and restante > ESPERA
            )
            detalle = self.registrar(codigo, nombre, metas, catalogo, repetir)
            yield evento("bloqueo", datos=detalle)
            if not repetir:
                if codigo == "transitorio" and nombre == "buscar_grail":
                    datos = {"estado": "no_disponible", "evidencias": []}
                return datos, detalle
            restante = control()
            inicio = time.monotonic()
            time.sleep(min(ESPERA, restante))
            self.espera_ms += round(1000 * (time.monotonic() - inicio))
            control()
            self.reintentos += 1


def necesita_cotizacion(meta):
    return meta.get("indicador") in {"neto", "utilidad", "costo", "refuerzo", "refuerzo_adicional"}


def sin_alternativa(metas, balance, pasos, personas):
    """Evitar gastar el resto de las rondas buscando una cotización o fuente inaccesible."""
    if personas:
        simuladas = {
            p["solicitud"]["argumentos"].get("personas")
            for p in pasos
            if p["solicitud"]["herramienta"] == "simular_dotacion"
        }
        if set(personas) - simuladas:
            return False
    pendientes = [
        (m, b) for m, b in zip(metas, balance) if b["estado"] not in {"confirmada", "recuperada", "solo_cita"}
    ]
    return bool(pendientes) and all(
        b["estado"] in {"sin_cotizacion", "sin_conciliar", "no_disponible", "sincronizacion", "memoria_desactivada"}
        and len(m["herramientas"]) == 1
        for m, b in pendientes
    )
