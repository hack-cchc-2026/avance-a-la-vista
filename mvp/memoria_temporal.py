"""Dos relojes de la obra. El corte es civil y el conocimiento se ordena por evento."""

import json
from datetime import date, datetime

import evidencia_obra
import paginacion_grail as paginas
from obras import cadena, exigir, numero


def instante(fecha):
    return fecha.replace(" ", "T") + "Z"


def limite_emision(con, obra):
    # La escritura de la promesa mantiene BEGIN IMMEDIATE. El id desempata altas en el mismo segundo.
    evento, fecha = con.execute(
        "SELECT COALESCE(MAX(id),0), CURRENT_TIMESTAMP FROM memoria_obra WHERE obra=?", (obra,)
    ).fetchone()
    return {"hasta_evento": evento, "conocido_en": instante(fecha)}


def anteriores(registros, fecha_hecho=None, hasta_evento=None, conocido_hasta=None):
    """Filtrar primero, luego resolver sustituciones y diferencias. Nunca al revés."""
    return [
        r
        for r in registros
        if (hasta_evento is None or r["id"] <= hasta_evento)
        and (conocido_hasta is None or instante(r["fecha"]) <= conocido_hasta)
        and (not fecha_hecho or (r["datos"].get("corte") or "") <= fecha_hecho)
    ]


def reconstruir(registros, *, fecha_hecho=None, conocido_hasta=None, hasta_evento=None, al_emitir=None):
    """Proyecta solo hechos estructurados. El llamador fija obra, partida y permisos."""
    if al_emitir is not None:
        exigir(
            all(x is None for x in (fecha_hecho, conocido_hasta, hasta_evento)),
            "Elige emisión o filtros de fecha.",
        )
        pid = numero(al_emitir, 1)
        p = next((r for r in registros if r["tipo"] == "promesa" and r["id"] == pid), None)
        exigir(p, "Promesa ajena a esta partida.")
        hasta_evento = p["datos"].get("conocimiento", {}).get("hasta_evento")
        if hasta_evento is None:
            hasta_evento = pid - 1
        fecha_hecho = p["datos"].get("corte")
    elif hasta_evento is not None:
        numero(hasta_evento, 1)
        exigir(any(r["id"] == hasta_evento for r in registros), "Evento ajeno a esta partida.")
    if fecha_hecho is not None:
        fecha = date.fromisoformat(cadena(fecha_hecho, 10, 10))
        exigir(fecha.isoformat() == fecha_hecho, "Usa una fecha de corte ISO.")
    if conocido_hasta is not None:
        utc = datetime.strptime(cadena(conocido_hasta, 20, 20), "%Y-%m-%dT%H:%M:%SZ")
        exigir(utc.strftime("%Y-%m-%dT%H:%M:%SZ") == conocido_hasta, "Indica el instante UTC del registro.")
    vistos = anteriores(registros, fecha_hecho, hasta_evento, conocido_hasta)
    actas = evidencia_obra.vigentes(vistos)
    cambios = [
        {
            "evento": r["id"],
            "tipo": r["tipo"],
            "anterior": r["datos"]["sustituye"],
            "conocido_en": instante(r["fecha"]),
            "corte": r["datos"]["corte"],
        }
        for r in vistos
        if r["tipo"] in ("acta", "anulacion") and r["datos"].get("sustituye")
    ]
    disputas = [
        {
            "fuentes": [c["dato"]["anterior"], c["actual"]],
            "campo": c["dato"]["campo"],
            "corte": c["corte"],
            "estado": c["estado"],
        }
        for c in evidencia_obra.activos(vistos)
    ]
    return {
        "fecha_hecho": fecha_hecho,
        "conocido_hasta": conocido_hasta,
        "hasta_evento": hasta_evento,
        "al_emitir": al_emitir,
        "cambios": cambios,
        "contradicciones": disputas,
        "actas": [
            {
                "evento": r["id"],
                "fuente": f"memoria_obra:{r['id']}",
                "version": r["revision"],
                "corte": r["datos"]["corte"],
                "conocido_en": instante(r["fecha"]),
                "hechos": r["datos"]["hechos"],
            }
            for r in actas
        ],
    }


def consultar_grail(sid, obra, revision, partida, registros, *, limite=8, desde=0, **filtros):
    """Reabrir las fuentes seleccionadas por el servidor en la proyección verificada."""
    import consulta_grail

    exigir(any(v is not None for v in filtros.values()), "Indica un corte, una emisión o un instante.")
    numero(limite, 1, 8)
    paginas.validar(desde)
    vista = reconstruir(registros, **filtros)
    por_fuente = {a["fuente"]: a for a in vista.pop("actas")}
    if not por_fuente:
        return {"estado": "sin_resultados", "partida": partida, "evidencias": [], "vigencia": "historica"}
    lectura = consulta_grail.buscar_obra(
        sid=sid,
        obra=obra,
        revision=revision,
        entidad=partida,
        desde=desde,
        limite=limite,
        actas_historicas={a["evento"] for a in por_fuente.values()},
    )
    # Los valores se incluyen únicamente si GRAIL ha verificado la coincidencia
    # del texto completo y el origen del evento. La cola local no sirve de evidencia.
    en_disputa = {f for c in vista["contradicciones"] for f in c["fuentes"]}
    presupuesto = 18000
    evidencias = []
    for e in lectura["evidencias"]:
        acta = por_fuente[e["fuente"]]
        item = dict(
            acta,
            partida=partida,
            observacion=e["observacion"],
            vigencia="historica",
            contradiccion=acta["evento"] in en_disputa,
        )
        presupuesto -= len(json.dumps(item, ensure_ascii=False))
        if presupuesto < 0:
            lectura.update(parcial=True, truncamiento="caracteres")
            break
        evidencias.append(item)
    claves = {a["evento"] for a in evidencias}
    conflictos = [c for c in vista["contradicciones"] if set(c["fuentes"]) <= claves]
    if len(conflictos) > 12:
        lectura.update(parcial=True, contradicciones_truncadas=True)
    return dict(
        paginas.ajustar(lectura, evidencias, desde),
        partida=partida,
        vigencia="historica",
        fecha_hecho=vista["fecha_hecho"],
        al_emitir=vista["al_emitir"],
        hasta_evento=vista["hasta_evento"],
        conocido_hasta=vista["conocido_hasta"],
        contradicciones=conflictos[:12],
    )
