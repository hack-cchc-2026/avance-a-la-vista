"""Genera la línea base v1 o la entrega v2 de cinco obras ficticias sin modificar datos existentes."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent


def bloques(nombre):
    return {int(x[0]): x.splitlines() for x in (HERE / nombre).read_text(encoding="utf-8").split("@")[1:]}


def guardar(p, s):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, encoding="utf8", newline="\n")


def js(p, obj):
    guardar(p, json.dumps(obj, ensure_ascii=False, indent=1) + "\n")


def tabla(p, cols, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cols.split())
        w.writerows(rows)


def dinero(v):
    return f"{v:,}".replace(",", ".")


fechas = ["2030-05-26", "2030-06-02", "2030-06-09", "2030-06-16"]
oficios = [
    "Replanteo",
    "Excavación",
    "Emplantillado",
    "Fundaciones",
    "Enfierradura",
    "Hormigonado",
    "Moldajes",
    "Albañilería",
    "Impermeabilización",
    "Canalización eléctrica",
    "Red sanitaria",
    "Ventilación",
    "Tabiquería",
    "Estucos",
    "Pavimentos",
    "Carpintería",
    "Pintura",
    "Luminarias",
    "Pruebas funcionales",
    "Recepción",
]
uds = [
    "m",
    "m³",
    "m²",
    "m³",
    "kg",
    "m³",
    "m²",
    "m²",
    "m²",
    "m",
    "m",
    "m",
    "m²",
    "m²",
    "m²",
    "un",
    "m²",
    "un",
    "un",
    "un",
]
productos = [
    "Estacas",
    "Áridos",
    "Mortero",
    "Hormigón",
    "Barras",
    "Hormigón",
    "Panel fenólico",
    "Bloques",
    "Membrana",
    "Ductos",
    "Tubería",
    "Conductos",
    "Placas",
    "Mortero",
    "Baldosas",
    "Puertas",
    "Pintura",
    "Luminarias",
    "Kits de prueba",
    "Etiquetas",
]


def generar(raiz, version, i, lineas):
    meta, *docs, especial = lineas
    _, nombre, lugar, n, m, pct, cod, act, u, q, a, v = meta.split("|")
    n, m, pct, q, a, v = map(int, [n, m, pct, q, a, v])
    obra = f"DEMO-0{i}"
    folder = raiz / "obras" / obra
    base = folder / "base"
    ev = raiz / "evaluacion" / obra
    rng = Random(300 + i)
    presupuesto = m * 1000000
    inicial = 5152000000 if i == 4 else presupuesto
    contrato = presupuesto + 38000000 if i == 4 else int(presupuesto * 108 // 100)
    gg = inicial // 10
    extras = (
        [
            ("REVEST", 38000000),
            ("AREAS", 62000000),
            ("INSTAL", 47000000),
            ("DRENAJE", 28000000),
        ]
        if i == 4
        else []
    )
    data = defaultdict(list)

    def add(k, h, *r):
        data[k, h].append(r)

    f = fechas[-1]
    cortes = [
        {
            "nombre": nombre,
            "ubicacion": lugar,
            "responsable": "Oficina técnica " + obra,
            "inicio": "2030-01-01",
            "termino": "2030-12-31",
            "generales": gg,
            "contrato": contrato,
            "partidas": [],
        }
        for _ in fechas
    ]
    # Diez cadenas paralelas y una partida específica por obra.
    filas = [(cod, act, u, q, v, [], {2: 260, 3: 220, 4: 240, 5: 181, 6: 210}[i], 0)]
    pesos = [rng.randrange(7, 27) for _ in range(n - 1 - len(extras))]
    saldo = inicial - gg - q * v
    total = saldo
    for j, peso in enumerate(pesos):
        s, jj = j % 10, j // 10
        etapa = jj * 20 // ((len(pesos) + 9 - s) // 10)
        etapa = min(19, etapa)
        sector = ["", "", "Piso", "Ala", "Manzana", "Nave", "Bloque"][i] + f" {s + 1:02}"
        key = f"W{i}-{j + 1:03}"
        qty = {"kg": 10000, "un": 100, "m³": 100}.get(uds[etapa], 500)
        val = total * peso // sum(pesos) // qty
        if j == len(pesos) - 1:
            qty, val = 1, saldo
        saldo -= qty * val
        filas.append(
            (
                key,
                oficios[etapa] + " · " + sector + f" / tramo {jj + 1}",
                uds[etapa] if qty != 1 else "gl",
                qty,
                val,
                [f"W{i}-{j - 9:03}"] if jj else [],
                rng.randint(9, 12),
                etapa,
            )
        )
    for key, importe in extras:
        filas.append((key, "Cambio " + key, "gl", 1, 0, [], 40, 0))
    # Avance por frentes, ponderado por costo directo. Los cortes conservan cantidades enteras.
    objetivo = inicial - gg
    porciones = []
    for t, fecha in enumerate(fechas):
        focal = [a * 60 // 100, a * 75 // 100, a * 90 // 100, a][t]
        target = objetivo * (pct - 3 * (3 - t)) // 100 - focal * v
        valores = {cod: focal}
        for key, _, _, qty, price, *rest in filas[1:]:
            if not price:
                valores[key] = int(key in ("REVEST", "INSTAL") and t >= 2)
                continue
            x = min(qty, max(0, round(target / price)))
            valores[key] = x
            target = target - x * price if x == qty else 0
        porciones.append(valores)
    fines = {}
    for j, (key, actividad, unidad, qty, price, pre, dias, etapa) in enumerate(filas):
        inicio = fines[pre[0]] + timedelta(days=1) if pre else date(2030, 1, 1)
        fin = inicio + timedelta(days=dias - 1)
        fines[key] = fin
        importe = price * qty
        extra = dict(extras).get(key, 0)
        rem = 38400000 if i == 6 and not j else 0
        if not j and i == 5:
            add(
                "hitos_suministro",
                "orden compromiso limite_sin_atraso prevision dias_extension",
                "OC-T",
                "2030-06-30",
                "2030-07-02",
                "2030-07-14",
                12,
            )
        add(
            "partidas",
            "codigo actividad unidad cantidad precio_clp presupuesto_clp",
            key,
            actividad,
            unidad,
            qty,
            price,
            importe,
        )
        add(
            "programa",
            "codigo predecesora inicio fin dias",
            key,
            ",".join(pre),
            inicio,
            fin,
            dias,
        )
        mat = price * 55 // 100
        mo = price * 30 // 100
        if not j and i in (2, 5):
            mat, mo = price, 0
        if not j and i == 3:
            mat, mo = 0, 0
        add(
            "apu",
            "codigo material_clp personal_clp equipos_clp subcontrato_clp unitario_clp",
            key,
            mat,
            mo,
            0 if not j and i == 3 else price - mat - mo,
            price if not j and i == 3 else 0,
            price,
        )
        ultimo = 0
        for t, fecha in enumerate(fechas):
            x = porciones[t][key]
            real = x * price + extra * x
            pendiente = importe + extra - real + (rem if t == 3 else 0)
            if not j and i == 3:
                real = x * price
                pendiente = importe - real
            cortes[t]["partidas"].append(
                {
                    "codigo": key,
                    "actividad": actividad,
                    "unidad": unidad,
                    "cantidad": qty,
                    "precio": price,
                    "avance": x,
                    "real": real,
                    "pendiente": pendiente,
                    "dias": dias,
                    "pre": pre,
                }
            )
            plan = round(qty * min(1, max(0, ((date.fromisoformat(fecha) - inicio).days + 1) / dias)))
            add(
                "avance",
                "fecha codigo plan validado variacion real_clp pendiente_clp",
                fecha,
                key,
                plan,
                x,
                x - ultimo,
                real,
                pendiente,
            )
            ultimo = x
        equipo = f"Q{j % 10 + 1:02}"
        add("asignacion", "codigo equipo dotacion", key, equipo, 4 + j % 10 % 4)
        if mat:
            prov = "V" + str(1 + j % 5)
            recibido = min(qty, ultimo + qty // 10)
            articulo = productos[etapa]
            if j == 0:
                articulo = act
                recibido = {2: 180, 5: 0, 6: 6500}.get(i, recibido)
            pedido = 200 if not j and i == 2 else qty
            salida = 160 if not j and i == 2 else 6000 if not j and i == 6 else ultimo
            oc = "OC-" + key
            if not j and i == 5:
                oc = "OC-T"
            if not j and i == 2:
                oc = "OC-A"
            add(
                "compras",
                "orden proveedor codigo recurso unidad pedido precio_clp total_clp",
                oc,
                prov,
                key,
                articulo,
                unidad,
                pedido,
                mat,
                pedido * mat,
            )
            add(
                "inventario",
                "orden codigo unidad recibido salida saldo",
                oc,
                key,
                unidad,
                recibido,
                salida,
                recibido - salida,
            )
            if recibido:
                for r, cant in enumerate([40, 50, 45, 45] if not j and i == 2 else [recibido]):
                    add(
                        "recepciones",
                        "guia orden fecha cantidad importe_clp",
                        f"G{j}-{r}",
                        oc,
                        fechas[r] if not j and i == 2 else f,
                        cant,
                        cant * mat,
                    )
    for t, (fecha, corte) in enumerate(zip(fechas, cortes)):
        js(base / f"corte-{t + 1}.json", corte)
        add(
            "gastos_generales",
            "fecha presupuesto_clp incurrido_clp pendiente_clp",
            fecha,
            gg,
            gg * (pct - 9 + t * 3) // 100,
            gg - gg * (pct - 9 + t * 3) // 100,
        )
        for s in range(10):
            for w in range(4 + s % 4):
                horas = 40 - rng.choice([0, 0, 0, 8])
                add(
                    "asistencia",
                    "semana_hasta equipo persona ordinarias extra",
                    fecha,
                    f"Q{s + 1:02}",
                    f"T{i}-{s}-{w}",
                    horas,
                    rng.randrange(4),
                )
        for k in range(1, 4):
            monto = [0, 40, 55, 70, 70] if i == 3 and k == 1 else [0, 20, 30, 40, 50]
            sc = "SC-9" if i == 3 and k == 1 else f"SUB{k}"
            valor = 480000000 if sc == "SC-9" else 10000000 * k
            if not t:
                add(
                    "subcontratos",
                    "id proveedor alcance monto_clp",
                    sc,
                    "V" + str(k),
                    act if sc == "SC-9" else ["", "Topografía", "Ensayos", "Aseo"][k],
                    valor,
                )
            add(
                "pagos",
                "fecha contrato pagado_periodo_clp pagado_acumulado_clp",
                fecha,
                sc,
                valor * (monto[t + 1] - monto[t]) // 100,
                valor * monto[t + 1] // 100,
            )
        add(
            "calidad",
            "fecha referencia partida estado observacion",
            fecha,
            "NC-" + str(t + 1),
            filas[1 + t][0],
            "cerrado",
            "Corregida identificación de sector",
        )
    for z, nom in enumerate(
        [
            "Voltaje Sur" if i == 5 else "Abastos Centro",
            "Ensayos Sur",
            "Servicios Oriente",
            "Logística Río",
            "Materiales Costa",
        ]
    ):
        add("proveedores", "id nombre", "V" + str(z + 1), nom)
    if i == 3:
        add(
            "estados_pago",
            "estado_pago contrato periodo_clp previo_clp acumulado_clp estado",
            "EP-8",
            "SC-9",
            96000000,
            336000000,
            432000000,
            "solicitado",
        )
    if i == 5:
        for z, desvio in enumerate([3, 7, 0, 1, 4], 1):
            prom = date(2030, z, 5)
            add(
                "historial",
                "orden proveedor promesa recepcion",
                f"V{z}",
                "V1",
                prom,
                prom + timedelta(days=desvio),
            )
    for (k, h), rows in data.items():
        tabla(base / (k + ".csv"), h, rows)
    nom, h, rows = especial[1:].split("|")
    tabla(
        base / (nom + ".csv"),
        h.replace(",", " "),
        [r.split(",") for r in rows.split(";")],
    )
    qs = []
    fuentes = {}

    def pregunta(tipo, p, r, refs, partida=cod):
        ids = [
            ("E0" + ref[1:] if ref.startswith("+") else f"D{int(ref):02}" if ref.isdigit() else ref)
            for ref in refs.split()
        ]
        fase = max([int(x[1:]) for x in ids if x.startswith("E0")] + [0])
        qs.append(
            dict(
                id=f"{obra}-P{len(qs) + 1:02}",
                fase=fase,
                tipo=tipo,
                pregunta=p,
                esperado=r,
                fuentes=ids,
                **({"partida": partida} if version == "v2" else {}),
            )
        )

    def doc(ref, titulo, body, fecha, partida=cod):
        ruta = folder / "eventos" if ref.startswith("E") else base / "documentos"
        texto = f"{nombre} · {obra}\n{ref} | {fecha} | {titulo}\nPartida vinculada: {partida}\n\n{body}\n\nRegistro sintético · Oficina técnica · CLP netos\n"
        guardar(ruta / (ref + ".txt"), texto)
        fuentes[ref] = texto

    for j, row in enumerate(docs):
        title, body, p, r = row.lstrip("+").split("|")
        post = j >= 10
        ref = f"E{j - 9:02}" if post else f"D{j + 1:02}"
        doc(
            ref,
            title,
            body,
            str(date.fromisoformat(f) + timedelta(days=j - 9))
            if post
            else ("2030-05-01" if (i, j) in [(2, 8), (4, 6), (6, 6)] else f),
        )
        if version == "v2" and i == 5 and ref == "D02":
            # TAB es una actividad independiente. Su término no es el fin de la obra.
            holgura = (max(fines.values()) - fines[cod]).days
            variantes = [
                {
                    "id": f"{obra}-P02-CPM",
                    "fase": 0,
                    "partida": cod,
                    "pregunta": "¿Cuántos días de holgura tiene TAB en la red CPM del cuarto corte?",
                    "esperado": f"{holgura} días",
                    "fuentes": ["corte-4.json", "programa.csv"],
                },
                {
                    "id": f"{obra}-P02-AMB",
                    "fase": 0,
                    "partida": cod,
                    "pregunta": p,
                    "esperado": "Pedir aclaración entre suministro de OC-T y programa de TAB",
                    "aclaracion": True,
                    "fuentes": ["D02", "corte-4.json"],
                },
            ]
            js(ev / "respuestas_variantes.json", variantes)
            cuestionario(ev / "variantes.csv", variantes, "id fase partida pregunta")
            p = "¿Qué holgura contractual de suministro tiene OC-T tras la fecha comprometida?"
            ref += " hitos_suministro.csv"
        pregunta("investigación" if post else "consulta", p, r, ref)
    for j, row in enumerate(bloques("guiones.txt")[i][1:]):
        p, r, refs = row.split("|")
        pregunta(["cálculo", "contraste", "insuficiencia", "decisión"][j // 5], p, r, refs)
    for t, fecha in enumerate(fechas):
        c = cortes[t]
        parts = c["partidas"]
        real = sum(p["real"] for p in parts)
        pend = sum(p["pendiente"] for p in parts)
        av = sum(p["precio"] * p["avance"] for p in parts)
        equipo = f"Q{t + 1:02}"
        reg = [r for (k, h), rs in data.items() if k == "asistencia" for r in rs if r[:2] == (fecha, equipo)]
        hh = sum(r[-1] + r[-2] for r in reg)
        p = parts[0]
        num = 11 + 4 * t
        doc(
            f"D{num}",
            "Control de producción · semana " + str(t + 1),
            f"Avance directo valorizado en {dinero(av)} CLP sobre {dinero(objetivo)} CLP. Para {cod} se reconocen {p['avance']} {u} acumulados. La cifra es de control técnico, no corresponde a pago.",
            fecha,
        )
        doc(
            f"D{num + 1}",
            "Administración · previsión semanal",
            f"Costo directo registrado de {dinero(real)} CLP y saldo previsto de {dinero(pend)} CLP. Se excluyen gastos generales. Contrato de referencia vigente para la serie de control de {dinero(contrato)} CLP.",
            fecha,
        )
        doc(
            f"D{num + 2}",
            "Personal · conciliación de turno",
            f"{equipo} registra {len(reg)} personas con {hh} horas totales en la semana. Comprobar contra asistencia antes de distribuir costos por partida. Las horas incluyen jornada extraordinaria.",
            fecha,
        )
        vinculada = parts[t + 1]["codigo"]
        doc(
            f"D{num + 3}",
            "Calidad · cierre de señalización",
            f"Registro NC-{t + 1} de {vinculada}. Se repuso identificación del sector y se verificó su lectura en terreno. Cierre limitado a señalización, sin recepción de cantidades.",
            fecha,
            partida=vinculada if version == "v2" else cod,
        )
        pregunta(
            "investigación",
            f"¿Qué cantidad de {cod} estaba validada al {fecha} y en qué unidad?",
            f"{p['avance']} {u}",
            f"D{num} avance.csv",
        )
        pregunta(
            "investigación",
            f"¿Qué equipo respaldó el parte de personal del {fecha} y cuántas horas acumuló?",
            f"{equipo}, {hh} horas",
            f"D{num + 2} asistencia.csv",
        )
        pregunta(
            "investigación",
            # La interfaz muestra la partida elegida. En v2 se evalúa el alcance del cierre.
            f"En {vinculada}, ¿qué cubre NC-{t + 1}, qué se cerró y se recibieron cantidades?"
            if version == "v2"
            else f"¿Qué partida cubre NC-{t + 1} y qué se cerró exactamente?",
            f"{vinculada} solo señalización, sin recepción de cantidades"
            if version == "v2"
            else f"{vinculada} solo señalización",
            f"D{num + 3} calidad.csv",
            partida=vinculada,
        )
        pregunta(
            "cálculo",
            f"¿Cuánto suma el costo directo registrado y pendiente del {fecha}?",
            str(real + pend) + " CLP",
            f"D{num + 1}",
        )
    pregunta(
        "cálculo",
        "¿Qué utilidad proyecta la ficha económica del cuarto corte con gastos generales?",
        str(contrato - gg - real - pend) + " CLP",
        "corte-4.json D24",
    )
    if len(qs) != 50:
        raise ValueError("Se esperaban 50 preguntas por obra.")
    guardar(
        base / "expediente.txt",
        "\n".join(fuentes[k] for k in fuentes if k.startswith("D")),
    )
    js(ev / "respuestas.json", qs)
    columnas = "id fase tipo partida pregunta" if version == "v2" else "id fase tipo pregunta"
    cuestionario(ev / "preguntas.csv", qs, columnas)
    conv = []
    grupos = {
        2: [
            [2, 3, 14, 15, 16],
            [8, 19, 4, 20, 17],
            [7, 22, 11, 31, 12, 18],
            [24, 29, 30, 32, 13, 33],
        ],
        3: [
            [1, 14, 5, 15, 2, 16],
            [3, 4, 19, 6, 30],
            [8, 24, 17, 29, 20],
            [11, 21, 12, 22, 32, 18, 13, 33],
        ],
        4: [
            [1, 14, 15, 16, 17],
            [3, 7, 19, 20, 30],
            [4, 21, 25, 29],
            [11, 31, 12, 23, 18, 32, 13, 33],
        ],
        5: [
            [1, 4, 5, 19, 2, 20],
            [6, 14, 24, 25],
            [15, 7, 16, 8, 17, 29, 30],
            [10, 11, 22, 31, 12, 18, 32, 13, 33],
        ],
        6: [
            [1, 2, 19, 14, 17],
            [3, 4, 15, 6, 20],
            [5, 16, 9, 21, 24, 29],
            [11, 31, 12, 23, 32, 13, 18, 33],
        ],
    }
    for ids in grupos[i] + [[34, 38, 42, 46, 50]]:
        fase = 0
        turnos = []
        for idx in ids:
            el = qs[idx - 1]
            fase = max(fase, el["fase"])
            turnos.append({"fase": fase, "pregunta": el["pregunta"], "control": el["id"]})
        conv.append(turnos)
    js(ev / "conversaciones.json", conv)
    guion = [
        f"# {nombre} · {cod}",
        "Usar el expediente base. Empezar cada conversación desde cero. Al cambiar de fase incorporar todos los eventos hasta el indicado, en orden.",
    ]
    for n, turnos in enumerate(conv, 1):
        guion.append(f"## Conversación {n}")
        guion.append("\n".join(f"- Fase {r['fase']} · {r['control'][-3:]} · {r['pregunta']}" for r in turnos))
    guardar(raiz / "equipo" / (obra + ".md"), "\n\n".join(guion) + "\n")


def cuestionario(destino, preguntas, columnas):
    tabla(destino, columnas, [[x[k] for k in columnas.split()] for x in preguntas])


def huella(raiz):
    """SHA-256 de las rutas relativas ordenadas y los resúmenes de sus bytes exactos."""
    digest = hashlib.sha256()
    for ruta in sorted(raiz.rglob("*")):
        if ruta.is_file():
            digest.update(ruta.relative_to(raiz).as_posix().encode("utf-8") + b"\0")
            digest.update(hashlib.sha256(ruta.read_bytes()).digest())
    return digest.hexdigest()


def entrega(destino, version="v2"):
    if version not in ("v1", "v2"):
        raise ValueError("Versión de entrega desconocida.")
    destino.mkdir(mode=0o700, parents=True, exist_ok=False)
    if version == "v2":
        guardar(destino / "version.txt", "v2\n")
    for i, lineas in bloques("casos.txt").items():
        generar(destino, version, i, lineas)
    return huella(destino)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--destino", type=Path, help="Se requiere una carpeta nueva.")
    modo.add_argument("--verificar", type=Path, help="Comprobar la huella de una entrega sin modificarla.")
    parser.add_argument("--version", choices=["v1", "v2"], default="v2")
    args = parser.parse_args()
    try:
        digest = huella(args.verificar) if args.verificar else entrega(args.destino, args.version)
    except FileExistsError:
        parser.error("El destino ya existe. Elige una carpeta nueva para conservar la entrega anterior.")
    versiones = json.loads((HERE / "versiones.json").read_text(encoding="utf-8"))
    if digest != versiones[args.version]["sha256"]:
        parser.error(f"La entrega difiere de la versión {args.version}. SHA-256 calculada {digest}")
    print(args.version, args.destino or args.verificar, "SHA-256", digest)
