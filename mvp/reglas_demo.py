"""Datos sintéticos y reglas de dotación, abastecimiento y respaldo de DEMO-01.

Solo se carga al consultar el cierre de ejemplo. Las obras propias conservan
su propio calendario, costos y ofertas, aunque coincidan los códigos.
"""
from graphlib import TopologicalSorter
from math import ceil

import frente_demo
from base import Datos, fecha, DIA


db = Datos()
CUT = db.corte
OBRA = db.obra["obra_id"]
NOMBRES = {r["codigo"]: dict(tipo=r["tipo"], nombre=r["nombre"], en_frase=r["en_frase"])
           for r in db.leer("soporte/nombres")}
META = db.meta
HITO = db.rc["RC-03"]["aplica_a"]
PARTIDA = frente_demo.PARTIDA
FRENTE_FIJO = db.rc["RC-06"]["aplica_a"]
TURNO = db.dotacion(PARTIDA)[2]
DIAS_CONTROL = (frente_demo.CONTROL - CUT).days
PERSONAS_INICIALES = frente_demo.INICIAL
RESPALDOS = 4

BASE_COST = db.costos(PARTIDA)[0]
VENTA = sum(int(v["total_contrato_neto_clp"]) for v in db.partidas.values())
PRES = int(db.obra["costo_con_gg_clp"])
DIA_COST = sum(int(r["costo_incremental_dia_clp"]) for r in db.leer("soporte/tarifas_extension"))
GG = BASE_COST["gg_devengado_clp"] + BASE_COST["gg_pendiente_clp"]
costos = {r["partida_id"]: r for r in db.leer("costos_por_terminar") if r["fecha"] == str(CUT)}
prev_date = max(f for f in db.dias if f < str(CUT))
prev_cost = {r["partida_id"]: int(r["ac_directo_clp"]) for r in db.leer("costos_por_terminar")
             if r["fecha"] == prev_date}
base = {}
for p, r in sorted(db.partidas.items()):
    cp, pr = costos[p], db.prog[p]
    base[p] = dict(
        id=p, nombre=r["actividad"], zona=r["sector_id"], unidad=r["unidad"],
        total=int(r["cantidad"]), plan=int(db.plan[p, str(CUT)]["cantidad_plan_acumulada"]),
        avance=db.validado(p), previo=db.validado(p, prev_date), pu=int(r["precio_directo_clp"]),
        ac=int(cp["ac_directo_clp"]), etc=int(cp["etc_clp"]), dias=None,
        inicio=pr["inicio"], fin=pr["fin"], equipo=pr["equipo_id"],
        evidencia=db.av.get((p, str(CUT)), {}).get("evidencia_id", ""), cierre=cp["cierre_id"],
    )
assert sum(r["ac"] + r["etc"] for r in base.values()) + GG == BASE_COST["eac_base_con_gg_clp"]

EXTRA = {v["aplica_a"]: int(v["valor"]) for v in db.rc.values() if v["unidad"] == "día corrido"}
PRED = {p: [] for p in [*base, *EXTRA]}
SUCC = {p: [] for p in PRED}
for rel in db.leer("soporte/dependencias_cpm"):
    u, v = rel["predecesora_id"], rel["sucesora_id"]
    assert rel["relacion"] == "fin_inicio" and int(rel["desfase_dias"]) == 0
    PRED[v].append(u)
    SUCC[u].append(v)
ORDEN = tuple(TopologicalSorter(PRED).static_order())
TERMINADAS = {
    p: min(fecha(r["fin"]), min(fecha(f) for (part, f), a in db.av.items()
                                if part == p and f <= str(CUT)
                                and int(a["cantidad_validada_acumulada"]) == r["total"]))
    for p, r in base.items() if r["total"] == r["avance"]
}
HH = sum(float(r["horas_total"]) for r in db.leer("horas_partida")
         if r["estado"] == "aprobada" and r["partida_id"] == PARTIDA and r["fecha"] <= str(CUT))
APU = float(db.jornadas(PARTIDA)) * TURNO
# El balance físico es del corte original. Una rectificación exige conciliar nuevamente.
PLACA = next(r for r in db.leer("inventario") if r["recurso_id"] == frente_demo.MATERIAL)
PLACA_CONS = next(r for r in db.leer("conciliaciones") if r["recurso_id"] == PLACA["recurso_id"])
PLACA_APU = next(r for r in db.leer("apu_detalle") if r["recurso_id"] == PLACA["recurso_id"])
FALTA = round(float(PLACA_APU["cantidad_teorica"]) - float(PLACA_CONS["consumo_confirmado"])
              - float(PLACA_CONS["saldo_terreno"]) - float(PLACA["disponible"]), 3)


def inicial():
    return dict(cambios={}, personas=PERSONAS_INICIALES, horas=APU, checks={},
                decision=None, reloj="inicio", ronda=1)


def plazos(filas, personas, horas):
    """Inicio mínimo y días de cada actividad a partir del corte rectificable."""
    tiempos = {p: (CUT + DIA, dias) for p, dias in EXTRA.items()}
    for p, fila in filas.items():
        inicio = fecha(fila["inicio"])
        saldo = fila["total"] - fila["avance"]
        if not saldo:
            tiempos[p] = (inicio, (TERMINADAS.get(p, CUT) - inicio).days + 1)
            continue
        dias = fila["dias"]
        if dias is None:
            if p == PARTIDA:
                dias = ceil(saldo * horas / (personas * TURNO))
            elif p == FRENTE_FIJO:
                dias = ceil(saldo * float(db.jornadas(p)) / db.dotacion(p)[1])
            else:
                dias = (fecha(fila["fin"]) - inicio).days + 1
                if fila["avance"]:
                    dias = ceil(saldo * dias / fila["total"])
        tiempos[p] = (max(CUT + DIA, inicio), dias)
    return tiempos


def dotacion(oferta):
    return int(oferta["personas_base"]) + 2 * int(oferta["pares_adicionales"])


def refuerzo(oferta, dias):
    if not dias:
        return 0
    prima = int(oferta["pares_adicionales"]) * int(oferta["prima_par_dia_clp"])
    return int(oferta["movilizacion_clp"]) + prima * dias


def seleccionar(opciones, personas):
    """Mostrar la dotación solicitada y recomendar la de menor costo dentro del cupo."""
    escenarios = []
    seleccionada = None
    for opcion, info in opciones:
        opcion["disponible"] = opcion["personas"] <= personas
        escenarios.append(opcion)
        if opcion["personas"] == personas:
            seleccionada, programa = opcion, info
    if seleccionada is None:
        raise ValueError("No existe oferta para la dotación indicada.")
    mejor = min((s for s in escenarios if s["disponible"]),
                key=lambda row: (row["extra"], row["atraso"], row["personas"]))
    return escenarios, seleccionada, programa, mejor["id"]


def control(fila, personas, horas):
    jornadas = DIAS_CONTROL * personas
    meta = min(fila["total"], fila["avance"] + jornadas)
    previsto = min(fila["total"], round(fila["avance"] + jornadas * TURNO / horas, 2))
    return meta, previsto


def respaldo(estado, fila, atraso):
    avance = fila["avance"]
    observado = round(HH / avance, 5) if avance else None
    horas = DIAS_CONTROL * TURNO * estado["personas"]
    revision = min(fila["total"], round(avance + horas / observado, 2)) if observado else None
    if atraso:
        promesa = "Contradicha"
    elif len(estado["checks"]) == RESPALDOS and estado["reloj"] != "vencida":
        promesa = "Respaldada"
    else:
        promesa = "Condicionada"
    return dict(hh=HH, obs=observado, revision=revision, placa=FALTA, promesa=promesa)
