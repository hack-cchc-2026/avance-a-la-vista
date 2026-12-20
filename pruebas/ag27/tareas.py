"""P165 v1. Conversaciones sintéticas y respuestas de transporte para los ensayos sin red."""

import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Turno:
    pregunta: str
    objetivos: tuple
    personas: int = 0


ALZA = Turno(
    "¿Qué utilidad proyectas para 12 personas en P165 con un alza de 15 % "
    "en los materiales pendientes de toda la obra?",
    ("utilidad",),
    12,
)
PREGUNTAS = {
    "alza": (ALZA,),
    "seguimiento": (
        ALZA,
        Turno(
            "¿Y la entrega de la obra si cambio solo a 10 personas en P165, manteniendo "
            "los supuestos de materiales?",
            ("entrega",),
            10,
        ),
    ),
    "bodega": (Turno("¿Hay suficiente placa para completar P165 al corte?", ("faltante",)),),
    "doble": (
        Turno(
            "¿Alcanza la placa para completar P165 al corte y cuándo se entrega la obra?",
            ("faltante", "entrega"),
        ),
    ),
    "cotizacion": (
        Turno(
            "¿Qué fecha de entrega y qué utilidad se proyectan para una cuadrilla de 10 personas en P165?",
            ("entrega", "utilidad"),
            10,
        ),
    ),
    "grail": (
        Turno(
            "Busca en GRAIL el cierre vigente de la obra. ¿Cuántas personas registra "
            "ese cierre como dotación?",
            ("personas",),
        ),
    ),
}


def fuente(turno, indicador):
    if turno.personas:
        return "simular_dotacion"
    return {"faltante": "consultar_bodega", "entrega": "cierre", "personas": "buscar_grail"}[indicador]


def _pedir(*pedidos):
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": f"peticion{i}",
                "type": "function",
                "function": {"name": nombre, "arguments": json.dumps(args, ensure_ascii=False)},
            }
            for i, (nombre, args) in enumerate(pedidos)
        ],
    }


def _plan(turno, indicadores):
    metas = []
    for k in indicadores:
        nombre = fuente(turno, k)
        meta = {"objetivo": "Verificar " + k, "herramientas": [nombre], "indicador": k}
        if nombre not in ("cierre", "buscar_grail"):
            meta["partida"] = "P165"
        metas.append(meta)
    datos = {"metas": metas, "personas": [turno.personas] if turno.personas else []}
    if turno == ALZA:
        datos["supuestos"] = [
            {"alza_materiales": 15, "texto_alza": "15 %", "alcance": "obra", "texto_alcance": "toda la obra"}
        ]
    return _pedir(("delimitar_escenarios", datos))


def _texto(texto):
    return {"role": "assistant", "content": texto}


def guion(turno):
    """Se sustituye solo la API del modelo. Los controles, cálculos y búsquedas se ejecutan."""
    if turno.objetivos == ("faltante", "entrega"):
        yield _plan(turno, ["faltante"])
        yield _pedir(
            (
                "auditar_plan",
                {
                    "estado": "corregir",
                    "cubiertos": ["O1"],
                    "errores": ["omision"],
                    "fragmentos": ["cuándo se entrega la obra"],
                },
            )
        )
    yield _plan(turno, turno.objetivos)
    ids = [f"O{i + 1}" for i in range(len(turno.objetivos))]
    yield _pedir(("auditar_plan", {"estado": "completo", "cubiertos": ids}))
    parametros = {
        "simular_dotacion": {"personas": turno.personas},
        "consultar_bodega": {"partida": "P165"},
        "cierre": {},
        "buscar_grail": {"limite": 2},
    }
    herramientas = dict.fromkeys(fuente(turno, k) for k in turno.objetivos)
    yield _pedir(*[(h, parametros[h]) for h in herramientas])
    if turno.objetivos == ("faltante",):
        yield _texto("Hay suficiente placa para completar P165 al corte [E1].")
    yield _texto(
        {
            ("utilidad",): "Con 12 personas la utilidad proyectada es de CLP 13578961 [E1].",
            ("entrega",): "Con 10 personas la entrega es el 2026-09-02 [E1].",
            ("faltante",): "Falta placa para completar P165 al corte [E1].",
            (
                "faltante",
                "entrega",
            ): "Falta placa para completar P165 al corte [E1]. Entrega 2026-09-04 [E2].",
            ("entrega", "utilidad"): "Con 10 personas la entrega es el 2026-09-02. "
            "Falta cotización del refuerzo para determinar la utilidad [E1].",
            ("personas",): "El cierre vigente registra 8 personas [E1].",
        }[turno.objetivos]
    )
