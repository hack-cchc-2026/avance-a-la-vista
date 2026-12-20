"""Origen de la obra, independiente de la ficha editable y del texto de sus actas."""

import hashlib
import json

from obras import exigir


def huella_serie(fichas):
    """Identifica un conjunto heredado por sus cuatro programas, sin nombres ni campos derivados."""
    serie = []
    # Los cambios ya se guardaron normalizados. La migración no debe recalcular
    # un programa histórico con reglas que podrían haber cambiado.
    for obra in fichas:
        serie.append({
            **{k: obra.get(k) for k in ("inicio", "termino", "contrato", "generales")},
            "partidas": [
                {k: p[k] for k in ("codigo", "unidad", "cantidad", "precio", "avance", "real",
                                    "pendiente", "dias", "pre", "desfase") if k in p}
                for p in obra.get("partidas", [])
            ],
        })
    datos = json.dumps(serie, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(datos).hexdigest()


# Solo se usan al migrar instalaciones sin declaración de procedencia. Ver docs/E250-16.md.
_SERIES_V1 = frozenset({
    "a1a188f84345663655e8260c94fca2350926f0406b50f8b452699f17db2e1c1e",
    "a03de4b1700805901a196d8c67efcee373857d3a3575fcb35276a3848cff8db9",
    "d282b70549073a3603530e2b1efcefb864d9aeabb389b877f53fffa1c2d611d4",
    "76ab4242ec606f6f5ad160261fe160d8415bd46af2199043c4dfcc4253474bd0",
    "c5c22200f48abb50a705a16bb95a5ea75066616df8b18a7800502c91ea0a2a3f",
})


def _anterior(con, oid, ficha):
    if oid == 0:
        return "demo"
    if con.execute("SELECT 1 FROM ensayos_semana WHERE obra=?", (oid,)).fetchone():
        return "semanal"
    if "cchc" in ficha:
        return "cchc"
    anteriores = con.execute(
        "SELECT revision, contenido FROM cambios WHERE obra=? AND accion='guardar' ORDER BY revision LIMIT 4",
        (oid,),
    ).fetchall()
    if [r[0] for r in anteriores] == [1, 2, 3, 4]:
        if huella_serie(json.loads(r[1]) for r in anteriores) in _SERIES_V1:
            return "serie_v1"
    return "ficha"


def preparar(con):
    with con:
        con.execute("BEGIN IMMEDIATE")
        con.execute("""CREATE TABLE IF NOT EXISTS procedencia_obra(
            obra INTEGER PRIMARY KEY REFERENCES proyectos(id),
            origen TEXT NOT NULL CHECK(origen IN ('ficha','sintetica','demo','semanal','cchc','serie_v1')))""")
        anteriores = con.execute("""SELECT id, contenido FROM proyectos p
            WHERE NOT EXISTS(SELECT 1 FROM procedencia_obra WHERE obra=p.id)""").fetchall()
        for oid, ficha in anteriores:
            registrar(con, oid, _anterior(con, oid, json.loads(ficha)))


def registrar(con, oid, origen):
    con.execute("INSERT INTO procedencia_obra VALUES(?,?)", (oid, origen))


def declaracion(b):
    """Una ficha reimportada conserva la marca que entregó la cartera."""
    obra = b.get("obra")
    campos = [b]
    if isinstance(obra, dict):
        campos.append(obra)
    valores = [datos["sintetico"] for datos in campos if "sintetico" in datos]
    if not valores:
        return None
    exigir(all(type(v) is bool and v is valores[0] for v in valores),
           "Indica un único origen de obra con un valor booleano.")
    return valores[0]


def sintetico(con, oid):
    if oid == 0:
        return True
    fila = con.execute("SELECT origen FROM procedencia_obra WHERE obra=?", (oid,)).fetchone()
    # Sin una obra registrada tampoco hay historial que evaluar.
    if not fila:
        exigir(not con.execute("SELECT 1 FROM proyectos WHERE id=?", (oid,)).fetchone(),
               "Falta confirmar el origen de la obra.")
        return False
    return fila[0] != "ficha"
