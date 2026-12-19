"""Evidencia por ensayo. Solo se proyectan afirmaciones acotadas, nunca el texto libre."""
from datetime import date
import hashlib
import json
import re
import unicodedata

from formatos import exigir

CAMPOS = {"avance": "Avance aceptado", "personal": "Dotación confirmada",
          "placa": "Reposición de placa", "dias_restantes": "Días restantes",
          "ac_clp": "Costo real", "etc_clp": "Costo pendiente"}
PATRONES = {
    "personal": r"(?:dotacion confirmada|personal confirmado|terreno confirma|se confirman)\s*[:=]?\s*(\d+)\s*(?:personas|trabajadores)(?: confirmad[ao]s)?",
    "avance": r"avance (?:aceptado|validado)\s*[:=]?\s*(\d+)\s*([a-z]+[23]?)",
    "dias_restantes": r"dias restantes\s*[:=]?\s*(\d+)",
    "ac_clp": r"costo real\s*[:=]?\s*\$?(\d+)\s*clp",
    "etc_clp": r"costo pendiente\s*[:=]?\s*\$?(\d+)\s*clp",
    "placa": r"reposicion de placa\s*[:=]?\s*(?:esta )?(confirmada|no confirmada|sin confirmar|pendiente)",
}


def preparar(con):
    con.execute("""CREATE TABLE IF NOT EXISTS archivo (
        version INTEGER PRIMARY KEY REFERENCES eventos(version), ensayo INTEGER NOT NULL,
        huella TEXT NOT NULL, original TEXT NOT NULL)""")
    con.execute("CREATE INDEX IF NOT EXISTS archivo_ensayo ON archivo(ensayo, version)")


def normalizar(texto):
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower())
                   if not unicodedata.combining(c))


def extraer(fragmentos, corte):
    import motor
    hechos = []
    for ref, fila in fragmentos.items():
        texto = normalizar(fila["texto"])
        ids = set(re.findall(r"\bp\d{3}\b", texto))
        if len(ids) != 1 or "?" in texto:
            continue
        partida = ids.pop().upper()
        if partida not in motor.base:
            continue
        fechas = set(re.findall(r"\b\d{4}-\d\d-\d\d\b", texto))
        if fechas and fechas != {corte}:
            continue
        for frase in re.split(r"[;]|[.]\s+", texto):
            frase = re.sub(r"^\s*(?:\d{4}-\d\d-\d\d\s*)?(?:p\d{3}\s*)?[:·,|\-]*\s*", "", frase)
            frase = re.sub(r"^(?:bodega )?(no confirma|confirma) (?:la )?reposicion de placa[.]?$",
                           lambda m: "reposicion de placa " + ("no confirmada" if m[1].startswith("no") else "confirmada"), frase)
            frase = re.sub(r"^(?:dotacion confirmada|personal confirmado)\s*[:=]?\s*(\d+)[.]?$",
                           r"dotacion confirmada \1 personas", frase)
            for campo, patron in PATRONES.items():
                m = re.fullmatch(patron, frase.strip().rstrip("."))
                if not m:
                    continue
                if campo == "avance" and m[2] != normalizar(motor.base[partida]["unidad"]):
                    continue
                if campo == "placa":
                    valor = "confirmada" if m[1] == "confirmada" else "sin confirmar"
                else:
                    if len(m[1]) > 12:
                        continue
                    valor = int(m[1])
                hechos.append(dict(partida=partida, campo=campo, valor=valor, ref=ref))
    return hechos


def documento(doc, corte):
    exigir(isinstance(corte, str) and date.fromisoformat(corte).isoformat() == corte,
           "Indica una fecha de referencia válida.")
    return dict(tipo="acta", corte=corte, hechos=extraer(doc["fragmentos"], corte))


def planilla(filas):
    import motor
    hechos, fragmentos = [], {}
    for i, fila in enumerate(filas, 1):
        ref = f"F{i}"
        fragmentos[ref] = dict(origen=f"{fila['archivo']} · fila {fila['fila']}",
                               texto=fila["respaldo"])
        for cambio in fila["cambios"]:
            if cambio["despues"] is not None:
                hechos.append(dict(partida=fila["id"], campo=cambio["campo"],
                                   valor=cambio["despues"], ref=ref))
    return dict(tipo="planilla", corte=str(motor.CUT), hechos=hechos), fragmentos


def huella(corte, fragmentos):
    contenido = [corte, [x["texto"] for x in fragmentos.values()]]
    return hashlib.sha256(json.dumps(contenido).encode()).hexdigest()


def guardar(con, version, ensayo, corte, fragmentos, nombre="Planilla confirmada"):
    con.execute("INSERT INTO archivo VALUES (?,?,?,?)",
                (version, ensayo, huella(corte, fragmentos), json.dumps(dict(nombre=nombre,fragmentos=fragmentos))))


def listar(con, ensayo, originales=False):
    import motor
    columnas = "a.original" if originales else "NULL"
    filas = con.execute(f"""SELECT a.version, m.resumen, m.observacion, m.categoria, {columnas}
        FROM archivo a JOIN memoria m USING(version)
        WHERE a.ensayo=? AND m.ensayo=? ORDER BY a.version DESC""", (ensayo, ensayo))
    docs = []
    for v, detalle, obs, cat, original in filas:
        doc = json.loads(detalle)["documento"]
        item = dict(doc, version=v, verificado=bool(obs and cat ==
                    f"{motor.OBRA}/ensayo-{ensayo}/{motor.CUT}/v{v}"))
        if originales:
            item.update(json.loads(original))
        docs.append(item)
    return docs


def contrastar(doc, previos):
    """Compara el mismo alcance, fecha, unidad contractual y magnitud."""
    encontrados = []
    for anterior in previos:
        if anterior["corte"] != doc["corte"]:
            continue
        por_clave = {}
        for h in anterior["hechos"]:
            por_clave.setdefault((h["partida"], h["campo"]), {})[h["valor"]] = h
        for hecho in doc["hechos"]:
            valores = por_clave.get((hecho["partida"], hecho["campo"]), {})
            for otro in valores.values():
                if otro["valor"] == hecho["valor"]:
                    continue
                encontrados.append(dict(partida=hecho["partida"], campo=hecho["campo"],
                    anterior=anterior["version"], ref_anterior=otro["ref"], antes=otro["valor"],
                    ref=hecho["ref"], despues=hecho["valor"]))
    return encontrados


def resumen(docs, partida):
    lineas = []
    for doc in docs:
        if not doc["verificado"]:
            continue
        for h in doc["hechos"]:
            if h["partida"] == partida:
                lineas.append(f"v{doc['version']} {h['ref']} · {doc['corte']} · "
                              f"{CAMPOS[h['campo']]} = {h['valor']}")
    return lineas[:12]

def diferencias(docs, partida):
    disponibles = {d["version"] for d in docs if d["verificado"]}
    return [f"{d['corte']} · {CAMPOS[x['campo']]} · v{x['anterior']} {x['ref_anterior']} "
            f"= {x['antes']} frente a v{d['version']} {x['ref']} = {x['despues']}"
            for d in docs if d["verificado"] for x in d["contrastes"] if x["partida"]==partida and x["anterior"] in disponibles][:8]
