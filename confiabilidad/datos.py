"""Simulador de compromisos independientes de terminaciones en m². Solo desarrollo."""
from datetime import date, timedelta
from math import ceil
from random import Random

SEMILLA = 1701
DIMENSIONES = ("plazo", "costo", "productividad", "abastecimiento")
INICIO = date(2027, 1, 1)


def inicio(obra):
    return INICIO + timedelta(days=10 * obra)


def etiquetas(p, r):
    return {
        "plazo": int(r["aceptacion"] <= p["meta"]),
        "costo": int(r["costo_final_clp"] <= p["presupuesto_clp"]),
        "productividad": int(r["rendimiento_real"] >= p["rendimiento_meta"]),
        "abastecimiento": int(r["disponible"] <= p["necesidad"]),
    }


def particion(obra, meta):
    # En el simulador el incumplimiento se conoce al vencer el plazo.
    for limite, grupo in [(36, "entrenamiento"), (48, "calibracion")]:
        if obra < limite:
            return grupo if meta < inicio(limite) else "excluida"
    return "prueba"


def simular(semilla=SEMILLA):
    rng = Random(semilla)
    for obra in range(60):
        efecto = rng.uniform(0.88, 1.12)
        for dia in range(30):
            emision = inicio(obra) + timedelta(days=dia)
            preparacion = rng.randint(1, 4)
            necesidad = emision + timedelta(days=preparacion)
            jornadas = rng.randint(7, 28)
            meta = necesidad + timedelta(days=jornadas)
            equipo = rng.choice([6, 8, 12])
            confirmados = equipo - rng.choice([0, 0, 1, 2])
            historico = round(rng.uniform(0.11, 0.35), 4)
            cantidad = round(jornadas * equipo * 8 * historico / rng.uniform(0.8, 1.55))
            objetivo = round(rng.uniform(0.88, 1.14) * historico, 4)
            confirmado = rng.random() < 0.77
            bloqueo = rng.random() < 0.25
            presupuesto = round((cantidad / objetivo * 6500 + cantidad * 11000
                                 + jornadas * 75000) * rng.uniform(0.95, 1.1))
            clave = f"SYN-{obra+1:03}-{dia+1:02}"
            p = dict(promesa_id=clave, obra_id=f"SYN-{obra+1:03}", emision=emision,
                     necesidad=necesidad, meta=meta, cantidad_m2=cantidad,
                     equipo_plan=equipo, equipo_confirmado=confirmados,
                     rendimiento_previo=historico, rendimiento_meta=objetivo,
                     pedido_confirmado=int(confirmado), bloqueo=int(bloqueo),
                     presupuesto_clp=presupuesto)

            # Solo después de capturar la promesa se simulan los hechos de cierre.
            demora = rng.choice([-1, 0, 0, 0, 0, 1, 3] if confirmado else [-1, 0, 1, 2, 4, 6])
            disponible = necesidad + timedelta(days=demora)
            espera = max(0, demora, rng.randint(1, 6) if bloqueo else 0)
            tasa = historico * efecto * rng.lognormvariate(0, 0.18)
            hh = ceil(cantidad / tasa)
            duracion = ceil(hh / (8 * confirmados))
            revision = rng.choice([0, 0, 0, 1, 2])
            dias = espera + duracion + revision
            costo = round(hh * 6500 + cantidad * 11000 * rng.uniform(0.96, 1.15)
                          + dias * 75000)
            r = dict(promesa_id=clave, disponible=disponible, hh_productivas=hh,
                     rendimiento_real=round(cantidad / hh, 4), costo_final_clp=costo,
                     aceptacion=necesidad + timedelta(days=dias))
            yield p, r, particion(obra, meta)
