"""Línea base de las plantillas ficticias CChC. Solo valores almacenados."""
import base64
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
import io
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib

from obras import cadena, exigir, validar


def xml(datos):
    exigir(len(datos) <= 5_000_000 and b'<!' not in datos and b'\0' not in datos,
           "XML demasiado grande o con declaraciones no admitidas.")
    return ET.fromstring(datos)


def hoja(datos, nombre):
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        rutas = z.namelist()
        exigir(len(set(rutas)) == len(rutas) <= 100 and
               sum(x.file_size for x in z.infolist()) <= 10_000_000 and
               not any("vba" in x.lower() or "externallinks/" in x.lower() for x in rutas),
               "Revisa tamaño, macros y vínculos del XLSX.")
        libro = xml(z.read("xl/workbook.xml"))
        exigir(not any(p.get("date1904") in ("1","true") for p in libro.findall("{*}workbookPr")),
               "Usa el calendario Excel 1900.")
        hojas = [h for h in libro.findall(".//{*}sheet") if h.get("name") == nombre]
        exigir(len(hojas) == 1, "Se requiere la hoja "+nombre+".")
        rid = hojas[0].get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        relaciones = xml(z.read("xl/_rels/workbook.xml.rels"))
        ruta = next(r.get("Target") for r in relaciones if r.get("Id") == rid)
        ruta = ruta[1:] if ruta.startswith("/") else "xl/"+ruta
        exigir(ruta.startswith("xl/worksheets/"), "Hoja inválida.")

        def texto(c):
            return "".join(t.text or "" for t in c.findall(".//{*}t"))

        ss = [texto(s) for s in xml(z.read("xl/sharedStrings.xml"))] if "xl/sharedStrings.xml" in rutas else []
        filas = {}
        for fila in xml(z.read(ruta)).findall("{*}sheetData/{*}row"):
            n = int(fila.get("r"))
            exigir(1 <= n <= 2000 and n not in filas, "Fila duplicada o fuera de rango.")
            filas[n] = r = {}
            for c in fila.findall("{*}c"):
                col = c.get("r","").rstrip("0123456789")
                if len(col) != 1 or col > "O":
                    continue
                v = c.findtext("{*}v","")
                if c.get("t") == "inlineStr":
                    v = texto(c)
                elif c.get("t") == "s":
                    v = ss[int(v)]
                exigir(len(v) <= 500 and c.get("t") != "e", f"Revisa {nombre} {col}{n}.")
                if v:
                    r[col] = v.strip()
        return filas


def valor(v):
    d = Decimal(v)
    exigir(d.is_finite() and abs(d.as_tuple().exponent)<=40 and 0 <= d <= 10**12, "Importe o cantidad fuera de rango.")
    return d


def presupuesto(datos):
    filas = hoja(datos, "Presupuesto")
    nombre, lugar = filas[2]["A"].split(" – ",1)
    items = {}
    totales = {}
    for n,r in filas.items():
        k = r.get("A","")
        if re.fullmatch(r"\d+\.\d+",k):
            exigir(k not in items, "Ítem duplicado "+k)
            cantidad, precio, uf, pesos = (valor(r[c]) for c in "DEFG")
            exigir(cantidad > 0 and abs(cantidad*precio-uf) < Decimal("0.0001"),
                   f"Cantidad por precio no concilia en fila {n}.")
            items[k] = dict(item=k, nombre=cadena(r["B"],1,250), unidad=cadena(r["C"],1,12),
                            cantidad=r["D"], precio=r["E"], uf=uf, pesos=pesos)
        elif r.get("B") in ("COSTO DIRECTO","Gastos generales","Utilidades","TOTAL NETO","IVA","TOTAL PRESUPUESTO (IVA incluido)"):
            exigir(r["B"] not in totales, "Total duplicado.")
            totales[r["B"]] = (valor(r["F"]),valor(r["G"]))
    exigir(items and len(items)<=1000, "Revisa el itemizado del presupuesto.")
    for i,col in enumerate(("uf","pesos")):
        directo, gg, utilidad, neto, iva, bruto = (totales[k][i] for k in (
            "COSTO DIRECTO","Gastos generales","Utilidades","TOTAL NETO","IVA","TOTAL PRESUPUESTO (IVA incluido)"))
        tolerancia = Decimal("0.0001") if not i else 1
        exigir(directo > 0 and abs(sum(p[col] for p in items.values())-directo) < tolerancia and
               abs(directo+gg+utilidad-neto) < tolerancia and abs(neto+iva-bruto) < tolerancia,
               "No concilian las partidas o totales en "+col+". Recalcula y guarda el XLSX.")
    for p in items.values():
        p.update(uf=float(p["uf"]),pesos=round(p["pesos"]))
    return dict(nombre=nombre, ubicacion=lugar, items=list(items.values()), directo=round(directo),
                uf=float(totales["COSTO DIRECTO"][0]), generales=round(gg), contrato=round(neto), bruto=round(bruto))


def programa(datos):
    if datos.startswith(b"PK"):
        filas = hoja(datos,"Programa")
        nombre = filas[2]["A"].split(" – ")[0]
        tareas = []
        for n,r in filas.items():
            if n < 8 or not any(r.get(c) for c in "DFGO"):
                continue
            exigir(r.get("A","").isdigit(), f"Falta ID en fila {n}.")
            fechas = [date(1899,12,30)+timedelta(days=int(r[c])) for c in "FG"]
            tareas.append((r["A"],r["B"],r["C"],r.get("E",""),*fechas,r.get("O","0"),r["D"]))
        return nombre,tareas
    doc = xml(datos)
    minutos = int(doc.findtext("{*}MinutesPerDay"))
    exigir(minutos > 0, "Revisa el calendario XML.")
    tareas = []
    for t in doc.findall("{*}Tasks/{*}Task"):
        def leer(k):
            return t.findtext("{*}"+k,"")
        enlaces = []
        for p in t.findall("{*}PredecessorLink"):
            exigir(p.findtext("{*}Type")=="1","Solo se admiten vínculos fin-comienzo.")
            dias, resto = divmod(int(p.findtext("{*}LinkLag","0")),minutos*10)
            exigir(not resto, "Se requieren desfases de días completos.")
            enlaces.append(p.findtext("{*}PredecessorUID")+"FC"+(f"{dias:+}" if dias else ""))
        fechas = [date.fromisoformat(leer(c)[:10]) for c in ("Start","Finish")]
        dur = re.fullmatch(r"PT(\d+)H0M0S",leer("Duration"))
        exigir(dur and int(dur[1])*60 % minutos == 0, "Duración MS Project inválida.")
        tareas.append((leer("UID"),leer("WBS"),leer("Name"),", ".join(enlaces),*fechas,
                       leer("Cost"),str(int(dur[1])*60//minutos)))
    return doc.findtext("{*}Name"),tareas


def preparar(b):
    try:
        exigir(isinstance(b.get("programa"), (str,bytes)) and isinstance(b.get("presupuesto"), (str,bytes)), "Selecciona ambos archivos.")
        base = presupuesto(base64.b64decode(b["presupuesto"],validate=True))
        nombre, tareas = programa(base64.b64decode(b["programa"],validate=True))
        exigir(nombre==base["nombre"], "El presupuesto y el programa pertenecen a obras distintas.")
        fines = {t[0]:t[5] for t in tareas}
        exigir(0 < len(fines)==len(tareas)<=1000, "Programa vacío, duplicado o demasiado grande.")
        inicio = min(t[4] for t in tareas)
        total = sum(valor(t[6]) for t in tareas)
        exigir(total>0, "Faltan costos del programa en UF.")
        base.update(programa=float(total), tareas=[], inicio=str(inicio), termino=str(max(fines.values())))
        partidas = []
        acumulado = asignado = 0
        for k, edt, actividad, enlaces, desde, hasta, costo, dur in tareas:
            exigir(k.isdigit() and desde<=hasta and dur.isdigit(), "Revisa ID y fechas de "+k)
            pre = []
            for dep in enlaces.split(",") if enlaces else []:
                m = re.fullmatch(r"(\d+)FC([+-]\d+)?",dep.strip())
                exigir(m and m[1] in fines, "Predecesora inválida en actividad "+k)
                pre.append(m[1])
            # Redondear los acumulados mantiene el total hasta el último peso.
            acumulado += valor(costo)
            nuevo = round(acumulado*base["directo"]/total)
            monto = nuevo-asignado
            asignado = nuevo
            desfase = (desde-max((fines[x] for x in pre),default=inicio-timedelta(days=1))).days-1
            partidas.append(dict(codigo=k, actividad=actividad, unidad="gl" if int(dur) else "hito",
                                 cantidad=1, precio=monto, avance=0, real=0, pendiente=monto,
                                 dias=(hasta-desde).days+1, pre=pre, desfase=desfase))
            base["tareas"].append(dict(id=k,edt=edt,actividad=actividad,pre=enlaces,inicio=str(desde),
                                       fin=str(hasta),dias=dur,uf=float(costo),pesos=monto))
        obra = validar(dict(base,partidas=partidas))
        return base,obra
    except (TypeError,AttributeError,LookupError,StopIteration,InvalidOperation,OverflowError,ET.ParseError,
            zipfile.BadZipFile,RuntimeError,zlib.error,EOFError) as e:
        raise ValueError("Revisa los archivos CChC y guarda las fórmulas recalculadas en Excel.") from e
