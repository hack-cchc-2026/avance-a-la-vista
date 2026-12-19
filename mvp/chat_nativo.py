"""Adaptador del chat asistido de la demo al ciclo común de OdinIA."""
from contextlib import closing
from decimal import Decimal, ROUND_HALF_UP
import json
import sqlite3

import agente_chat
import comparacion
import consulta_grail
import controller
from harness import Herramienta, investigar
import memoria
import memoria_chat
import motor


def escenario(panel, personas, alza_materiales=0, alcance="obra"):
    """Datos de simulación, sin seleccionar una alternativa ni redactar una conclusión."""
    c = panel["calculo"]
    oferta = next((x for x in c["escenarios"] if x["personas"] == personas), None)
    if oferta:
        datos = {k: oferta[k] for k in ("entrega","atraso","extension","utilidad","refuerzo","costo","disponible")}
        datos.update(neto=oferta["utilidad"]-c["utilidad"], refuerzo_adicional=oferta["refuerzo"]-c["refuerzo"])
    else:
        datos = comparacion.plazo_sin_oferta(panel, personas)
        datos.update(neto=None, utilidad=None, falta="Cotización de movilización y prima del refuerzo")
    datos.update(personas=personas, base_personas=c["personas"], objetivo=c["objetivo"],
                 ahorro_extension=c["extension"]-datos["extension"], partida="P165",
                 alza_materiales_pct=alza_materiales, alcance=alcance, moneda="CLP",
                 vigencia=panel["estado"]["reloj"], supuestos="Sin variación de suministro ni productividad")
    if alza_materiales:
        ids = ["P165"] if alcance == "P165" else list(motor.costos)
        if any(panel["estado"]["cambios"].get(k, {}).keys() & {"etc","avance"} for k in ids):
            datos.update(alza_aplicada=False, motivo="Materiales por conciliar tras rectificación")
        else:
            base = sum(int(motor.costos[k]["materiales_clp"]) for k in ids)
            extra = int((base*Decimal(str(alza_materiales))/100).quantize(Decimal(1),rounding=ROUND_HALF_UP))
            datos.update(alza_aplicada=True, materiales_pendientes=base, sobrecosto=extra)
            if oferta:
                datos.update(utilidad_con_alza=oferta["utilidad"]-extra, costo_con_alza=oferta["costo"]+extra)
    return datos


def capacidades(db, panel, recuerdos):
    c, estado = panel["calculo"], panel["estado"]
    def cierre():
        return {k:c[k] for k in ("obra","corte","objetivo","entrega","atraso","criticas","costo","utilidad",
                                  "extension","personas","promesa","margen")} | {
            "moneda":"CLP", "version":panel["version"],
            "condiciones_pendientes":[v for k,v in panel["condiciones"].items() if k not in estado["checks"]]}
    def grail(**filtros):
        return consulta_grail.buscar(db, ensayo=estado["ronda"], version=panel["version"], **filtros)
    catalogo = {
        "cierre": Herramienta("Cierre vigente de obra, contrato, costos, plazo y restricciones pendientes.",
                             {}, (), cierre, "C01"),
        "buscar_grail": Herramienta("Evidencia histórica verificada del ensayo. Filtra por entidad exacta, "
            "categoría o ID de observación. Sin filtros devuelve antecedentes recientes.",
            dict(entidad=dict(type="string",maxLength=120), categoria=dict(type="string",maxLength=240),
                 observacion=dict(type="string",maxLength=120), limite=dict(type="integer",minimum=1,maximum=8)),
            (), grail, "GRAIL"),
        "simular_dotacion": Herramienta("Simula una cuadrilla en P165, la partida con ofertas en esta demo. "
            "Repite para cada alternativa. El alza porcentual se aplica a materiales pendientes de la obra "
            "salvo que se especifique P165. Una simulación no confirma disponibilidad ni suministro.",
            dict(personas=dict(type="integer", minimum=6, maximum=12, enum=[6,8,10,12]),
                 alza_materiales=dict(type="number",minimum=0,maximum=1000),
                 alcance=dict(type="string",enum=["obra","P165"])),
            ("personas",), lambda **args: escenario(panel, **args), "S05")
    }
    def gemelo(codigo, partida):
        if not any(f["id"] == partida for f in c["partidas"]):
            return dict(estado="Partida ausente en el cierre")
        return agente_chat.consultar(codigo, panel, recuerdos, partida, estado["personas"])
    for codigo, rol in agente_chat.ROLES.items():
        catalogo["consultar_"+rol] = Herramienta(agente_chat.CATALOGO[codigo],
            dict(partida=dict(type="string",maxLength=32)), ("partida",),
            lambda partida, k=codigo: gemelo(k, partida), codigo)
    return catalogo


def ejecutar(db, panel_fn, b, usuario, autorizar):
    pregunta = b.get("pregunta")
    if not isinstance(pregunta,str) or not 1 <= len(pregunta.strip()) <= 800 or b.get("documento"):
        raise ValueError("Revisa la pregunta.")
    with closing(sqlite3.connect(db)) as con:
        con.execute("BEGIN")
        panel = panel_fn(con)
        recuerdos = memoria.consultar(con)
    version, ensayo = panel["version"], panel["estado"]["ronda"]
    if type(b.get("version")) is not int or version != b["version"]:
        raise controller.Conflicto
    def vigente():
        autorizar()
        with closing(sqlite3.connect(db)) as con:
            if con.execute("SELECT MAX(version) FROM eventos").fetchone()[0] != version:
                raise controller.Conflicto
    vigente()
    ambito = dict(usuario=usuario, obra=0, ensayo=ensayo, version=version, hilo=b.get("hilo"))
    historial = memoria_chat.leer(db, **ambito)
    yield dict(tipo="cierre", ms=0, version=version, ensayo=ensayo)
    for e in investigar(pregunta, historial, capacidades(db,panel,recuerdos), vigente):
        if e["tipo"] == "resultado":
            vigente()
            e.update(version=version, ensayo=ensayo)
            supuestos, referencias = [], []
            for paso in e["pasos"]:
                sol = paso["solicitud"]
                referencias.append(sol["referencia"]+" "+sol["herramienta"])
                if sol["herramienta"] == "simular_dotacion":
                    supuestos.append(json.dumps(sol["argumentos"],ensure_ascii=False))
                for obs in paso["datos"].get("GRAIL",{}).get("evidencias",[]):
                    referencias.append(obs["id"])
            e["guardado"] = memoria_chat.guardar(db, **ambito, pregunta=pregunta, respuesta=e["texto"],
                                                supuestos=supuestos, referencias=referencias)
        yield e


def transmitir(db, panel_fn, b, usuario, autorizar):
    try:
        for e in ejecutar(db, panel_fn, b, usuario, autorizar):
            yield (json.dumps(e,ensure_ascii=False)+"\n").encode()
        return
    except controller.Conflicto:
        error = dict(tipo="error",codigo=409,error="Cambió la versión del cierre.")
    except ValueError as exc:
        error = dict(tipo="error",codigo=422,error=str(exc)[:250])
    except Exception:
        error = dict(tipo="error",codigo=500,error="Se interrumpió la investigación. Revisa la sesión y la memoria.")
    yield (json.dumps(error)+"\n").encode()
