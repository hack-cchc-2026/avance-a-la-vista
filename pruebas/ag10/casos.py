"""Corpus sintético independiente de la demo. Los identificadores son estables."""
from collections import defaultdict


def preparar():
    corpus, grupos = {}, defaultdict(list)
    for i, (p, actividad, insumo) in enumerate([
        ("P165", "tabiques", "placa"), ("P040", "cimientos", "hormigón"),
        ("P123", "moldajes", "madera"), ("P007", "techumbre", "zinc"),
        ("P091", "pavimentos", "baldosa")
    ]):
        def agregar(n, campo, valor, unidad="", semana=2, **extra):
            evento = 10*i+n
            datos = dict(partida=p, actividad=actividad, corte=f"2030-04-{7*semana:02d}",
                         semana=semana, indicador=campo, valor=valor, unidad=unidad, **extra)
            corpus[evento] = dict(obra=1, revision=semana, datos=datos)
            return evento

        oc = f"OC-{770+i}"
        antes = agregar(1, "dotación", 6+i, "personas", 1)
        antiguo = agregar(2, "dotación", 19+i, "personas")
        hoy = agregar(3, "dotación", 12+i, "personas", sustituye=antiguo, estado="rectificada")
        pedido = agregar(4, "pedido", 98+i, "m²" if i in (0,3,4) else "m³",
                         material=insumo, orden=oc, estado="despachado")
        disponible = agregar(5, "disponibilidad", 31+i, corpus[pedido]["datos"]["unidad"],
                             material=insumo, orden=oc, estado="recibido")
        rend = agregar(6, "productividad", 21+i, "m²/jornada")
        meta = agregar(7, "rendimiento prometido", 26+i, "m²/jornada")
        costo = agregar(8, "costo real", 1700000+i*31700, "CLP")
        presupuesto = agregar(9, "presupuesto", 1800000+i*48900, "CLP")
        decision = agregar(10, "decisión de compra", ["pendiente", "aprobada", "rechazada",
                            "propuesta", "en revisión"][i], orden=oc)
        # Un código compartido y un valor incompatible en otra obra.
        corpus[101+i] = dict(obra=2, revision=2, datos=dict(corpus[hoy]["datos"], valor=81+i))
        del corpus[101+i]["datos"]["sustituye"]

        def caso(categoria, pregunta, *ids, historial="", obra=1, permisos=(1,), ausencia=""):
            hechos = [dict(fuente=n, **corpus[n]["datos"]) for n in ids]
            grupos[categoria].append(dict(categoria=categoria, pregunta=pregunta, historial=historial,
                obra=obra, revision=2, permisos=list(permisos), obligatorias=list(ids),
                hechos=hechos, abstener=ausencia))

        caso("códigos", f"¿Qué dotación rectificada registra {p[0]}-{p[1:]}?", 101+i, obra=2, permisos=(2,))
        caso("códigos", f"¿Cuál es el presupuesto de p {p[1:]}?", presupuesto)
        caso("informal", ["¿Cuánta gente vino a tabiques esta semana?",
            "¿Con cuántos andamos en cimientos ahora?", "¿Cuántos llegaron a la pega de moldajes?",
            "¿Qué equipo se presentó en techumbre al último corte?",
            "¿Cuántos cabros fueron a pavimentos en la segunda semana?"][i], hoy)
        caso("informal", f"¿Cuánta plata llevamos gastada en {actividad}?", costo)
        caso("semanas", f"Compara personal de {p} entre la primera y segunda semana.", antes, hoy)
        caso("semanas", f"¿Cuántas personas tenía {actividad} al 2030-04-07?", antes)
        caso("rectificaciones", f"¿Qué cifra quedó vigente tras corregir personal de {p}?", hoy)
        caso("rectificaciones", f"¿Qué dotación reemplazó a {19+i} personas en {actividad}?", hoy)
        caso("abastecimiento", f"¿Cuánto se despachó y cuánto se recibió en {oc} para {p}?", pedido, disponible)
        caso("abastecimiento", f"¿Qué cantidad de {insumo} está disponible según {oc}?", disponible)
        caso("productividad", f"Contrasta productividad y rendimiento prometido de {p}.", rend, meta)
        caso("productividad", f"¿Qué productividad tuvo {actividad} por jornada?", rend)
        caso("costos", f"¿Cuál es el costo real de {p} frente al presupuesto?", costo, presupuesto)
        caso("costos", f"¿Cuál es el costo real de {actividad} en CLP?", costo)
        caso("decisiones", f"¿Qué estado tiene la decisión de compra {oc}?", decision)
        caso("decisiones", f"¿Está aprobada la compra de {p}? Cita su estado exacto.", decision)
        caso("seguimientos", "¿Y su presupuesto?", presupuesto, historial=f"Consulté el costo real de {p}.")
        caso("seguimientos", "¿Cuántas personas hay ahora?", hoy, historial=f"Hablamos de {actividad}, {p}.")
        caso("ausencia", f"¿Se recibió la OC-{970+i} en {p}?", ausencia="orden inexistente")
        caso("ausencia", f"¿Qué dotación tiene {p} en la segunda obra?", obra=2, ausencia="sin permiso")

    casos = []
    for categoria, filas in grupos.items():
        for j, c in enumerate(filas):
            c["id"] = f"{categoria}-{j+1:02d}"
            c["excluidas"] = sorted(set(corpus) - set(c["obligatorias"]))
            casos.append(c)
    return corpus, casos
