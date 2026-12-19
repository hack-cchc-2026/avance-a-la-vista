"""Lectura local de adjuntos. Las actas nunca producen escrituras de obra."""
import base64
import re
from io import BytesIO
import subprocess
from xml.etree import ElementTree
from zipfile import ZipFile, BadZipFile

from formatos import exigir


def parrafos(datos):
    try:
        with ZipFile(BytesIO(datos)) as z:
            infos = z.infolist()
            exigir(len(infos) <= 300 and len(set(z.namelist())) == len(infos)
                   and sum(i.file_size for i in infos) <= 12_000_000,
                   "DOCX demasiado grande o con entradas duplicadas.")
            exigir(not any("vba" in i.filename.lower() for i in infos), "Exporta sin macros.")
            xml = z.read("word/document.xml")
            exigir(b"<!" not in xml and b"\0" not in xml, "XML especial no admitido.")
            raiz = ElementTree.fromstring(xml)
            return ["".join(n.text or "" for n in p.findall(".//{*}t"))
                    for p in raiz.findall(".//{*}p")]
    except (BadZipFile, KeyError, RuntimeError, ElementTree.ParseError, OSError) as exc:
        raise ValueError("No se pudo leer el DOCX. Exporta el texto en UTF-8.") from exc


def extraer(archivo):
    exigir(isinstance(archivo, dict) and isinstance(archivo.get("nombre"), str)
           and isinstance(archivo.get("base64"), str), "Adjunto inválido.")
    ext = archivo["nombre"].lower().split(".")[-1]
    datos = base64.b64decode(archivo["base64"], validate=True)
    exigir(0 < len(datos) <= 2_000_000, "Máximo 2 MB por documento.")
    if ext == "pdf":
        exigir(datos.startswith(b"%PDF-"), "PDF inválido.")
        try:
            proceso = subprocess.run(["pdftotext", "-enc", "UTF-8", "-f", "1", "-l", "31", "-", "-"],
                                     input=datos, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     timeout=8, env={})
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError("No se pudo ejecutar pdftotext. Prueba TXT o DOCX.") from exc
        exigir(proceso.returncode == 0, "PDF ilegible o protegido.")
        paginas = proceso.stdout.decode("utf-8").split("\f")
        if paginas and not paginas[-1].strip():
            paginas.pop()
        exigir(len(paginas) <= 30, "Usa un PDF de hasta 30 páginas.")
        bloques = [(f"página {i}", linea) for i, pag in enumerate(paginas, 1) for linea in pag.splitlines()]
    elif ext == "docx":
        bloques = [(f"párrafo {i}", p) for i, p in enumerate(parrafos(datos), 1)]
    else:
        exigir(ext == "txt" and b"\0" not in datos, "Usa PDF, DOCX o TXT en UTF-8.")
        bloques = [(f"línea {i}", l) for i, l in enumerate(datos.decode("utf-8-sig").splitlines(), 1)]
    citas = {}
    total = 0
    for lugar, bloque in bloques:
        texto = " ".join(bloque.split())
        total += len(texto)
        exigir(total <= 12000, "El documento supera 12.000 caracteres. Adjunta un extracto.")
        for i in range(0, len(texto), 500):
            citas[f"F{len(citas)+1}"] = dict(origen=lugar, texto=texto[i:i+500])
        exigir(len(citas) <= 200, "Máximo 200 fragmentos. Adjunta un extracto.")
    exigir(citas, "Sin texto legible. Aplica OCR antes de subir un documento escaneado.")
    return dict(tipo="texto", fragmentos=citas)


def preparar(panel, adjunto):
    estado, detalle = adjunto
    if estado is None:
        return panel, detalle
    # La comparación y las herramientas operan sobre una copia de la misma versión.
    import investigacion
    import motor
    calculo = motor.calcular(estado)
    caso = investigacion.evaluar(estado, calculo, panel["promesas"], panel["version"])
    candidato = dict(panel, estado=estado, calculo=calculo, investigacion=caso)
    d = detalle["impacto"]
    filas = {}
    archivos = {}
    etiquetas = dict(avance="Avance", ac_clp="Costo real", etc_clp="Costo pendiente",
                     dias_restantes="Días restantes")

    def valor(v):
        return "automático" if v is None else str(v)

    for i, fila in enumerate(detalle["filas"], 1):
        cambios = ", ".join(f"{etiquetas[x['campo']]} {valor(x['antes'])} → {valor(x['despues'])}"
                            for x in fila["cambios"])
        archivo = archivos.setdefault(fila["archivo"], len(archivos)+1)
        filas[f"F{i}"] = dict(origen=f"planilla {archivo}, fila {fila['fila']}",
                              texto=f"{fila['id']} · {cambios}")
    return candidato, dict(tipo="planilla", fragmentos=filas, entrega_antes=d["antes"]["entrega"],
                           entrega=d["despues"]["entrega"], cambio_dias=d["dias"],
                           variacion_clp=d["utilidad"], criticas=", ".join(calculo["criticas"]))


def validar(plan, doc):
    citas = plan.get("citas")
    exigir(isinstance(citas, list) and 1 <= len(citas) <= 5 and
           all(isinstance(k, str) and k in doc["fragmentos"] for k in citas),
           "Se necesitan referencias al documento.")
    referencias = [dict(id=k, **doc["fragmentos"][k]) for k in dict.fromkeys(citas)]
    # Evitar que cantidades en palabras eludan el control de dígitos del chat.
    palabras = r"\b(?:cero|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci\w+|veint\w+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|mil|millones?)\b"
    citadas = set(re.findall(palabras, " ".join(r["texto"] for r in referencias).lower()))
    mencionadas = set(re.findall(palabras, str(plan.get("texto", "")).lower()))
    exigir(mencionadas <= citadas, "Hay cantidades escritas en letras sin respaldo documental.")
    return referencias
