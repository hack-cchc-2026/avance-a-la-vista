"""Seguimiento efímero de búsquedas sin avance dentro de una revisión autorizada."""
import re
from collections import Counter

from afirmaciones import normalizar


def clave(args):
    # Conservar números, negaciones, códigos y orden. Una página, categoría,
    # modo, fuente de cartera o referencia de ampliación cambia la lectura.
    filtros = dict(args)
    filtros.setdefault("modo", "cascade")
    filtros.setdefault("desde", 0)
    filtros.pop("limite", None)
    if "consulta" in filtros:
        filtros["consulta"] = tuple(re.findall(r"\w+|(?<=\d)[.,](?=\d)|[-+/<>=]", normalizar(filtros["consulta"])))
    if "entidad" in filtros:
        filtros["entidad"] = filtros["entidad"].strip().upper()
    return tuple(sorted(filtros.items()))


class Busquedas:
    """Una instancia por turno. El catálogo fija obra y revisión, o exige alias."""

    def __init__(self):
        self.vacias = set()
        self.fallos = Counter()
        self.repeticiones = Counter()

    def equivalente(self, args):
        return clave(args) in self.vacias

    def repetida(self, args, metas):
        # Una primera repetición aún permite corregir filtros. Si el proveedor
        # insiste con la misma lectura vacía, no gastar el resto de rondas.
        if self.equivalente(args):
            self.repeticiones[clave(args)] += 1
            if self.repeticiones[clave(args)] == 2:
                self._registrar(args, metas, True)

    def observar(self, args, datos, metas):
        if datos.get("pendientes") or datos.get("parcial") or datos.get("filtrado"):
            return
        if datos.get("estado") not in ("sin_resultados", "verificada"):
            return
        vacia = datos.get("evidencias") == []
        if vacia:
            self.vacias.add(clave(args))
        self._registrar(args, metas, vacia)

    def _registrar(self, args, metas, vacia):
        # No atribuir una búsqueda ambigua a otra obra o a varias metas.
        if "fuente" in args or "observacion" in args or "pagina" in args or args.get("desde", 0) > 0:
            return
        entidad = args.get("entidad", "").strip().upper()
        candidatas = [m for m in metas if "buscar_grail" in m["herramientas"]
                      and (not entidad or not m.get("partida") or m["partida"].upper() == entidad)]
        if len(candidatas) == 1:
            objetivo = candidatas[0]["id"]
            self.fallos[objetivo] = self.fallos[objetivo] + 1 if vacia else 0

    def alternativas(self, metas, balance, tools):
        """Cambiar de fuente solo si todas las metas pendientes agotaron la búsqueda."""
        pendientes = [(m, b) for m, b in zip(metas, balance)
                      if b["estado"] not in ("recuperada", "confirmada")]
        if not pendientes or not all(b["estado"] == "sin_resultados" and self.fallos[m["id"]] >= 2
                                     for m, b in pendientes):
            return None
        otras = {h for m, _ in pendientes for h in m["herramientas"] if h != "buscar_grail"}
        return [t for t in tools if t["function"]["name"] in otras]
