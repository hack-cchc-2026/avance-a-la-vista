"""Límites del canal de datos. El servidor conserva permisos y revisión aparte del contenido."""

import re
import unicodedata
from dataclasses import replace
from functools import wraps

# Defensa adicional a la proyección de campos permitidos. Nunca copiar el valor al diagnóstico.
_NOMBRES = (
    r"(?:api[ _-]?key|authorization|proxy-authorization|bearer|cookie|set-cookie|password|"
    r"contrase[ñn]a|secret|token|access[_-]?token|refresh[_-]?token|session_id|sid|"
    r"openai_api_key|deepseek_key|reasoning(?:_content)?|chain_of_thought|thinking|texto_adjunto|contenido_adjunto|base64)"
)
_CAMPO = re.compile(_NOMBRES, re.IGNORECASE)
_RESERVADO = re.compile(
    r"[?&](?:code|key|token)=|\b(?:bearer|basic)\s+\S|\bsk-[\w-]{8,}|\bgh[pousr]_[\w-]{10,}|"
    r"\beyJ[\w-]+\.[\w-]+\.[\w-]+|-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"\b" + _NOMBRES + r"""\b["']?\s*[:=]|"""
    r"(?:https?|javascript|file|data|vbscript)\s*:(?://|[^\s])|"
    r"<\s*/?\s*(?:script|style|img|iframe|svg|object|form|a|link|think|thinking|analysis|reasoning|adjunto)\b|"
    r"\]\s*\(\s*//|[\u202a-\u202e\u2066-\u2069\x00]",
    re.IGNORECASE,
)


def contiene_credencial(dato, clave):
    """Comprobar el cuerpo JSON y el JSON anidado de argumentos y extracciones."""
    if not clave:
        return False
    if isinstance(dato, str):
        normal = re.sub(r"\\u([a-fA-F0-9]{4})", lambda m: chr(int(m[1], 16)), dato)
        return clave in dato or clave in normal
    if isinstance(dato, dict):
        return any(contiene_credencial(k, clave) or contiene_credencial(v, clave) for k, v in dato.items())
    if isinstance(dato, list):
        return any(contiene_credencial(v, clave) for v in dato)
    return False


def reservado(dato):
    if isinstance(dato, str):
        return bool(_RESERVADO.search(unicodedata.normalize("NFKC", dato)))
    if isinstance(dato, dict):
        return any(_CAMPO.fullmatch(str(k)) or reservado(k) or reservado(v) for k, v in dato.items())
    if isinstance(dato, (tuple, list)):
        return any(map(reservado, dato))
    return False


class ContenidoReservado(ValueError):
    """Una restricción de privacidad nunca es un filtro que el modelo pueda corregir."""


class FueraDePlan(PermissionError):
    """Solicitud no ejecutada por ampliar el plan tras leer texto de la obra."""


def exigir_publico(dato):
    if reservado(dato):
        raise ContenidoReservado("Se omitió contenido privado o activo. Revisa el texto y sus referencias.")


def fragmentos(doc):
    """Retener los localizadores originales incluso cuando se excluyan filas intermedias."""
    return {
        ref: {"origen": fila["origen"], "texto": fila["texto"]}
        for ref, fila in doc["fragmentos"].items()
        if not reservado(fila)
    }


def grail(datos):
    """Proyección explícita. Mantener los localizadores y la vigencia de cada fragmento."""
    if not isinstance(datos, dict) or "evidencias" not in datos:
        return datos
    filas = []
    for fila in datos["evidencias"]:
        # Un dato sensible nunca se enmascara dentro de un número o una conclusión.
        # Descartar la fila completa para no cambiar el significado de la evidencia.
        if reservado(fila):
            continue
        visible = {k: v for k, v in fila.items() if k in _CAMPOS_GRAIL}
        if not visible:
            continue
        visible["confianza"] = "antecedente documental"
        filas.append(visible)
    resultado = {k: v for k, v in datos.items() if k in _METADATOS_GRAIL}
    resultado["evidencias"] = filas
    if "fragmentos" in resultado:
        resultado["fragmentos"] = len(filas)
    if len(filas) != len(datos["evidencias"]):
        resultado.update(estado="parcial" if filas else "no_disponible", parcial=True, filtrado=True)
    return resultado


_METADATOS_GRAIL = frozenset(
    "estado clave pendientes parcial filtrado vigencia version_consultada ultima_version_verificada advertencia "
    "escribiendo linea_base modo extractor embedding semantica examinados sustituidos fragmentos "
    "truncamiento siguiente sin_hechos".split()
)
_CAMPOS_GRAIL = frozenset(
    "id categoria observacion version fuente tipo contenido truncado unidad relaciones obra partida "
    "folio fecha_registro vigencia ubicacion recuperar_con inicio vecinos total_unidades filas entidades "
    "procedencia recuperacion posicion puntaje canales fragmento contexto personas corte orden estado "
    "evento conocido_en hechos fecha_hecho contraste_con conciliacion coincidencias comunidades diferencias contradiccion".split()
)


def reutilizable(turno):
    """El texto sin contraste no pasa a futuras consultas como antecedente validado."""
    return (
        not turno.get("compartir_texto")
        and not turno.get("parcial")
        and not turno.get("aclaracion")
        and all(m["estado"] == "confirmada" for m in turno.get("suficiencia", []))
    )


def _identificar_hechos(resultado):
    """Fijar la procedencia en el servidor antes de retirar las páginas de la traza."""
    for paso in resultado.get("pasos", []):
        doc = paso["datos"].get("DOC", {})
        grail = paso["datos"].get("GRAIL", {})
        for hecho in paso.get("hechos", []):
            ruta = hecho.get("ruta", "")
            if doc:
                origen = doc.get("origen", "adjunto temporal")
                if m := re.match(r"^/fragmentos/(F\d+)/", ruta):
                    fila = doc["fragmentos"].get(m[1])
                    if fila:
                        origen = f"{m[1]} · {fila['origen']}"
                hecho.update(origen=origen, confianza=doc.get("confianza", "declaración sin contrastar"))
            elif grail and (m := re.match(r"^/evidencias/(\d+)/", ruta)):
                filas = grail.get("evidencias", [])
                i = int(m[1])
                if i < len(filas):
                    fila = filas[i]
                    origen = fila.get("fuente") or fila.get("id") or paso["solicitud"]["referencia"]
                    hecho.update(origen=origen, confianza="antecedente documental")
                    if fila.get("vigencia"):
                        hecho["vigencia"] = fila["vigencia"]


def _permisos(metas):
    plan = {}
    for meta in metas:
        for nombre in meta["herramientas"]:
            plan.setdefault(nombre, set()).add(meta.get("partida"))
    return plan


def partidas_de_actas(datos):
    return {e["partida"] for e in datos.get("evidencias", [])
            if e.get("fragmento") and e.get("tipo") == "acta"}


def catalogo_actas(tools, metas):
    """Anunciar al modelo el mismo límite de lectura que se impone al ejecutar."""
    plan = _permisos(metas)
    autorizadas = []
    for tool in tools:
        funcion = tool["function"]
        partidas = plan.get(funcion["name"])
        if not partidas:
            continue
        parametros = funcion["parameters"]
        propiedades = parametros["properties"]
        clave = next((k for k in ("partida", "entidad") if k in propiedades), None)
        if clave and None not in partidas:
            campo = propiedades[clave]
            permitidas = sorted(partidas.intersection(campo.get("enum", partidas)))
            if not permitidas:
                continue
            propiedades = {**propiedades, clave: dict(campo, enum=permitidas)}
            requeridas = sorted(set(parametros["required"]) | {clave})
            parametros = dict(parametros, properties=propiedades, required=requeridas)
        autorizadas.append(dict(tool, function=dict(funcion, parameters=parametros)))
    return autorizadas


def aislar(investigar):
    """La lectura del documento no concede herramientas adicionales al plan auditado."""

    @wraps(investigar)
    def flujo(pregunta, historial, catalogo, vigente, **opciones):
        exigir_publico(pregunta)
        exigir_publico(historial)
        leido = restringir = False
        plan = {}
        partidas_leidas = set()

        def proteger(nombre, herramienta):
            def ejecutar(**args):
                nonlocal leido
                exigir_publico(args)
                if restringir and nombre != "leer_adjunto":
                    permitidas = plan.get(nombre)
                    if nombre == "buscar_grail" and "entidad" not in args and len(partidas_leidas) == 1:
                        args["entidad"] = next(iter(partidas_leidas))
                    if not permitidas or (
                        None not in permitidas
                        and ("partida" in herramienta.parametros or "entidad" in herramienta.parametros)
                        and args.get("partida", args.get("entidad")) not in permitidas
                    ):
                        if "leer_adjunto" not in catalogo:
                            raise FueraDePlan("La operación excede el plan revisado antes de leer el acta.")
                        raise PermissionError(
                            "Operación ajena al alcance previsto antes de leer el documento."
                        )
                datos = herramienta.ejecutar(**args)
                if herramienta.codigo == "DOC":
                    leido = True
                if herramienta.codigo == "GRAIL":
                    partidas_leidas.update(partidas_de_actas(datos))
                    leido = leido or bool(partidas_leidas)
                exigir_publico(datos)
                return datos

            return replace(herramienta, ejecutar=ejecutar)

        # Una copia por turno. Ni el proveedor ni los documentos construyen este catálogo.
        autorizadas = {k: proteger(k, h) for k, h in catalogo.items()}
        for e in investigar(pregunta, historial, autorizadas, vigente, **opciones):
            if e["tipo"] == "objetivos":
                plan = _permisos(e["metas"])
            if e["tipo"] == "consulta" and leido:
                # Todas las llamadas del lote inicial se decidieron antes de conocer el adjunto.
                restringir = True
            if e["tipo"] == "resultado":
                _identificar_hechos(e)
            exigir_publico(e)
            yield e

    return flujo


def citas_publicas(resultado):
    """Retirar páginas de lectura de la traza. Publicar solo fragmentos citados y localizables."""
    citas = {}
    partidas = {
        p["solicitud"]["argumentos"]["partida"]
        for p in resultado["pasos"]
        if p["solicitud"]["referencia"] in resultado["referencias"]
        and "partida" in p["solicitud"]["argumentos"]
    }
    for paso in resultado["pasos"]:
        doc = paso["datos"].get("DOC")
        if not doc:
            continue
        filas = doc.pop("fragmentos", {})
        if paso["solicitud"]["referencia"] not in resultado["referencias"]:
            continue
        # Los pasos guardan la ruta exacta de cada cantidad o estado contrastado.
        refs = {m[1] for h in paso.get("hechos", []) if (m := re.match(r"^/fragmentos/(F\d+)/", h["ruta"]))}
        refs.update(re.findall(r"\bF\d+\b", resultado["texto"]))
        if doc["tipo"] == "planilla":
            # La proyección solo contiene cambios tipados, sin nombre de archivo ni descripción libre.
            refs.update(filas)
        if not refs:
            # Para una única mención cualitativa, conservar la fuente solo si es inequívoca.
            candidatas = [
                k for k, f in filas.items() if partidas.intersection(re.findall(r"\bP\d{3}\b", f["texto"]))
            ]
            if len(candidatas) == 1:
                refs.add(candidatas[0])
        for ref, f in filas.items():
            if ref in refs:
                citas[ref] = {"id": ref, "origen": f["origen"], "texto": f["texto"]}
    return list(citas.values())
