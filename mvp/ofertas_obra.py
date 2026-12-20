"""Cotizaciones locales por obra, revisión de ficha y partida.

Cada oferta sustituye el costo pendiente total y la duración total en días
corridos. Se mantienen venta, gastos generales y costo real. No se presume
una tarifa por demora. La proyección queda con la oferta, fuera del programa,
las decisiones, las tareas y el contexto del agente.
"""
from datetime import date
import json
from unicodedata import normalize

import intervencion
import tendencias
from obras import cadena, exigir, numero, validar


def preparar(con):
    con.executescript("""
        CREATE TABLE IF NOT EXISTS ofertas_obra(
            id INTEGER PRIMARY KEY, obra INTEGER NOT NULL, revision INTEGER NOT NULL,
            partida TEXT NOT NULL, nombre TEXT NOT NULL, pendiente INTEGER NOT NULL,
            dias INTEGER NOT NULL, fin TEXT NOT NULL, entrega TEXT NOT NULL,
            atraso INTEGER NOT NULL, costo INTEGER NOT NULL, utilidad INTEGER NOT NULL,
            autor TEXT NOT NULL, fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            retirada_por TEXT, retirada TEXT);
        CREATE UNIQUE INDEX IF NOT EXISTS ofertas_vigentes
            ON ofertas_obra(obra, revision, partida, nombre) WHERE retirada IS NULL;
    """)


def _revision_ficha(con, oid):
    # Archivar y restaurar no cambian el plan. Una nueva ficha sí admite
    # otro alcance o saldo y conserva las ofertas anteriores solo como historial.
    return con.execute("""SELECT MAX(revision) FROM cambios
        WHERE obra=? AND accion='guardar'""", (oid,)).fetchone()[0]


def partidas_por_obra(con):
    filas = con.execute("""SELECT DISTINCT o.obra, o.partida FROM ofertas_obra o
        JOIN (SELECT obra, MAX(revision) AS revision FROM cambios
              WHERE accion='guardar' GROUP BY obra) ficha USING (obra, revision)
        WHERE o.retirada IS NULL ORDER BY o.obra, o.partida""")
    resultado = {}
    for oid, codigo in filas:
        resultado.setdefault(oid, []).append(codigo)
    return resultado


def _vigentes(con, clave):
    return con.execute("""SELECT id, nombre, pendiente, dias, fin, entrega, atraso,
        costo, utilidad, autor, fecha FROM ofertas_obra
        WHERE obra=? AND revision=? AND partida=? AND retirada IS NULL ORDER BY id""",
        clave).fetchall()


def _comprobar_corte(obra, escenario, fecha):
    # Un desfase negativo puede adelantar una sucesora incluso si la partida
    # ofertada todavía termina después del corte. Solo revisamos fechas movidas.
    for antes, nueva in zip(obra["partidas"], escenario["partidas"], strict=True):
        if nueva["inicio"] < antes["inicio"] and not nueva["avance"]:
            exigir(nueva["inicio"] > fecha,
                   f'{nueva["codigo"]} seguía sin avance al corte del {fecha}. Revisa la duración.')
        if nueva["fin"] < antes["fin"] and nueva["avance"] < nueva["cantidad"]:
            exigir(nueva["fin"] > fecha,
                   f'{nueva["codigo"]} aún tenía trabajo pendiente al {fecha}. Revisa la duración.')
        if nueva["inicio"] > antes["inicio"] and nueva["avance"]:
            exigir(nueva["inicio"] <= fecha,
                   f'{nueva["codigo"]} ya tenía avance al {fecha}. Revisa la duración.')
        if nueva["fin"] > antes["fin"] and nueva["avance"] == nueva["cantidad"]:
            exigir(nueva["fin"] <= fecha,
                   f'{nueva["codigo"]} ya había terminado al {fecha}. Revisa la duración.')


def _registrar(con, clave, b, autor, obra, minimo, corte):
    import gestion

    nombre = normalize("NFC", cadena(b.get("nombre"), 1, 80))
    dias = numero(b.get("dias"), minimo, 3650)
    pendiente = numero(b.get("pendiente"))
    vigentes = _vigentes(con, clave)
    for previa in vigentes:
        if previa["nombre"].casefold() == nombre.casefold():
            # Un reintento tras perder la respuesta no duplica la oferta.
            gestion.permitir((previa["autor"], previa["dias"], previa["pendiente"]) ==
                             (autor, dias, pendiente), "Ya existe una oferta con esa referencia.", 409)
            return
    exigir(len(vigentes) < 20, "Retira una oferta antes de añadir otra. El máximo es 20 por partida.")
    codigo = clave[2]
    escenario = validar(dict(obra, partidas=[
        dict(p, pendiente=pendiente, dias=dias) if p["codigo"] == codigo else p
        for p in obra["partidas"]
    ]))
    if corte:
        _comprobar_corte(obra, escenario, corte["fecha"])
    fin = next(p["fin"] for p in escenario["partidas"] if p["codigo"] == codigo)
    con.execute("""INSERT INTO ofertas_obra
        (obra, revision, partida, nombre, pendiente, dias, fin, entrega, atraso, costo, utilidad, autor)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", (*clave, nombre, pendiente, dias, fin, escenario["entrega"],
                                            escenario["atraso"], escenario["costo"], escenario["utilidad"], autor))


def operar(con, b, u):
    import gestion

    gestion.permitir(numero(b.get("cuenta"), 1) == u["id"], "Cambió la cuenta.", 403)
    oid = numero(b.get("id"), 1)
    gestion.permitir(gestion.acceso(u, oid))
    rev = numero(b.get("revision"), 1)
    proyecto = con.execute("SELECT contenido, archivada FROM proyectos WHERE id=? AND revision=?",
                           (oid, rev)).fetchone()
    gestion.permitir(proyecto, "La obra cambió. Actualiza el resumen.", 409)
    obra = json.loads(proyecto["contenido"])
    codigo = cadena(b.get("partida"), 1, 20)
    partida = next((p for p in obra["partidas"] if p["codigo"] == codigo), None)
    exigir(partida, "Selecciona una partida de esta obra.")
    clave = (oid, _revision_ficha(con, oid), codigo)

    minimo = 1
    corte = tendencias.ultimo(con, oid)
    if corte:
        # Con saldo por ejecutar debe quedar al menos un día después del corte.
        transcurridos = (date.fromisoformat(corte["fecha"]) - date.fromisoformat(partida["inicio"])).days + 1
        minimo += max(0, transcurridos)
    semanal = con.execute("SELECT 1 FROM ensayos_semana WHERE obra=?", (oid,)).fetchone()
    editable = (u["rol"] in ("administrador", "editor") and not proyecto["archivada"]
                and not semanal and partida["avance"] < partida["cantidad"] and minimo <= 3650)
    accion = b.get("accion")
    exigir(accion in ("ver", "registrar", "retirar"), "Acción de oferta inválida.")
    if accion != "ver":
        gestion.permitir(editable, "Esta partida no admite cambios de ofertas.")
        if accion == "registrar":
            _registrar(con, clave, b, u["usuario"], obra, minimo, corte)
        else:
            oferta = numero(b.get("oferta"), 1)
            cambio = con.execute("""UPDATE ofertas_obra SET retirada_por=?, retirada=CURRENT_TIMESTAMP
                WHERE obra=? AND revision=? AND partida=? AND id=? AND retirada IS NULL""",
                (u["usuario"], *clave, oferta))
            gestion.permitir(cambio.rowcount, "La oferta ya no está disponible. Actualiza la comparación.", 409)

    ofertas = []
    for fila in _vigentes(con, clave):
        cambio = intervencion.variacion(obra, dict(fila, contrato=obra["contrato"]))
        ofertas.append(dict(fila, cambio={k: cambio[k] for k in ("dias", "costo", "utilidad")}))
    return dict(id=oid, revision=rev, partida=codigo, editable=editable, minimo_dias=minimo, ofertas=ofertas)
