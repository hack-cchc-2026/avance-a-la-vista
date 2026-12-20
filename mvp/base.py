"""Adaptadores de referencia para el juego sintético DEMO-01. Sin acceso a pruebas/."""
import frente_demo
import csv
from pathlib import Path
from decimal import Decimal as D, ROUND_HALF_UP
from datetime import date, datetime, timedelta
from math import ceil
from graphlib import TopologicalSorter


from instalacion import raiz

BASE = raiz() / "datos"
DIA = timedelta(days=1)

fecha = date.fromisoformat

class Incidencia(Exception):
    def __init__(self, codigo, mensaje, reintentar=False):
        super().__init__(mensaje)
        self.codigo, self.reintentar = codigo, reintentar

def exigir(ok, detalle):
    if not ok:
        raise Incidencia("DATOS_INCOMPLETOS", detalle, True)

def indice(filas, *campos):
    def clave(r):
        return tuple(r[c] for c in campos) if len(campos)>1 else r[campos[0]]
    res = {clave(r):r for r in filas}
    exigir(len(res)==len(filas), "Clave repetida en la fuente.")
    return res

class Datos:
    def __init__(self, ruta=BASE):
        self.ruta = Path(ruta)
        self.tablas = {}
        self.obra = self.leer("obras")[0]
        self.corte = fecha(self.obra["corte"])
        self.meta = fecha(self.obra["termino_plan"])
        self.partidas = indice(self.leer("partidas"),"partida_id")
        self.prog = indice(self.leer("programa"),"partida_id")
        self.av = indice(self.leer("avance"),"partida_id","fecha")
        self.ev = indice(self.leer("evidencias"),"evidencia_id")
        self.plan = indice(self.leer("plan_cortes"),"partida_id","fecha")
        self.rc = indice(self.leer("soporte/supuestos_ruta"),"codigo")
        self.ofertas = self.leer("soporte/ofertas_refuerzo")
        self.dias = sorted({f for _,f in self.plan})
        exigir(len(self.partidas)==200 and len(self.dias)==9 and len(self.plan)==1800,
               "Se esperan 200 partidas y nueve fechas de plan.")
        exigir(all(p["obra_id"]==self.obra["obra_id"] for p in self.partidas.values()), "Obra incompatible.")

    def leer(self, nombre):
        if nombre not in self.tablas:
            p = self.ruta/(nombre+".example.csv")
            if not p.exists():
                p = self.ruta/(nombre+".csv")
            with p.open(encoding="utf-8-sig",newline="") as f:
                self.tablas[nombre] = list(csv.DictReader(f))
        return self.tablas[nombre]

    def validado(self,p,f=None):
        f = f or self.obra["corte"]
        r = self.av.get((p,f))
        if r is None:
            exigir(self.prog[p]["inicio"]>f and int(self.plan[p,f]["cantidad_plan_acumulada"])==0,
                   f"Falta la medición de {p} al {f}.")
            return 0
        e = self.ev[r["evidencia_id"]]
        v = int(r["cantidad_validada_acumulada"])
        exigir(e["estado"]=="validada" and e["partida_id"]==p and e["fecha"]==f and
               e["unidad"]==self.partidas[p]["unidad"] and D(e["cantidad_reportada"])==v
               and 0<=v<=int(self.partidas[p]["cantidad"]), f"Revisar el respaldo de {p} al {f}.")
        return v

    def saldo(self,p):
        return int(self.partidas[p]["cantidad"])-self.validado(p)

    def costos(self,p):
        c = self.obra["corte"]
        lineas = [r for r in self.leer("presupuesto_financiero")
                  if r["presupuesto_id"]==self.obra["presupuesto_id"] and r["estado"]=="aprobada"]
        presupuesto = indice(lineas,"partida_id")
        exigir(set(presupuesto)==set(self.partidas) and len({r["version"] for r in lineas})==1,
               "El presupuesto aprobado debe ser único y completo.")
        cierres = indice(self.leer("cierres_directos"),"partida_id","fecha")
        etcs = indice(self.leer("costos_por_terminar"),"cierre_id")
        campos = "materiales_clp mano_obra_cargada_clp equipos_clp subcontratos_clp herramientas_otros_clp".split()
        def cierre(pv,ev,ac,etc):
            return dict(pv_clp=pv,ev_clp=ev,ac_clp=ac,etc_clp=etc,eac_directo_clp=ac+etc,
                        sv_clp=ev-pv,cv_clp=ev-ac)
        serie = []
        for f in self.dias:
            pv=ev=ac=etc=0
            for k,linea in self.partidas.items():
                pu = int(linea["precio_directo_clp"])
                exigir(int(presupuesto[k]["total_directo_clp"])==pu*int(linea["cantidad"]),
                       "El precio unitario difiere del presupuesto.")
                plan = int(self.plan[k,f]["cantidad_plan_acumulada"])*pu
                pv += plan
                if f>c:
                    continue
                ganado = self.validado(k,f)*pu
                r = cierres.get((k,f))
                exigir(r and r["estado"]=="conciliado",f"Cierre sin conciliar para {k} al {f}.")
                real = sum(int(r[x]) for x in campos)
                resto = int(r["etc_clp"])
                a = etcs[r["fuente"]]
                exigir((a["fecha"],a["partida_id"],int(a["etc_clp"]),int(a["ac_directo_clp"]))==
                       (f,k,resto,real),"El detalle de costos difiere del cierre.")
                ev += ganado
                ac += real
                etc += resto
                if f==c and k==p:
                    foco=cierre(plan,ganado,real,resto)
            serie.append(dict(fecha=f,pv_clp=pv,ev_clp=ev if f<=c else None,ac_clp=ac if f<=c else None))
            if f==c:
                obra=cierre(pv,ev,ac,etc)
        gg=self.leer("gastos_generales_reales")
        real=sum(int(r["real_clp"]) for r in gg if r["estado"]=="devengado" and r["fecha_corte"]<=c)
        saldo=sum(int(r["proyeccion_base_clp"]) for r in gg if r["estado"]=="proyectado" and r["fecha_corte"]>c)
        def razon(den):
            return round(obra["ev_clp"]/obra[den],6) if obra[den] else None
        return dict(partidas_conciliadas=len(self.partidas),obra=obra,partida=foco,spi=razon("pv_clp"),
                    cpi=razon("ac_clp"),gg_devengado_clp=real,gg_pendiente_clp=saldo,
                    eac_base_con_gg_clp=obra["eac_directo_clp"]+real+saldo,curva_s=serie), [
            "cierres_directos.example.csv#fecha<="+c,"costos_por_terminar.csv#"+cierres[p,c]["fuente"],
            "gastos_generales_reales.csv#DEMO-01","presupuesto_financiero.example.csv#BUD01",
            "plan_cortes.example.csv#DEMO-01","avance.example.csv#fecha<="+c,"evidencias.example.csv#validada"]

    def jornadas(self,p):
        return sum(D(r["coeficiente"]) for r in self.leer("apu_detalle")
                   if r["partida_id"]==p and r["tipo"]=="mano_obra" and r["unidad"]=="jornada")

    def dotacion(self,p):
        equipo=self.prog[p]["equipo_id"]
        q=indice(self.leer("cuadrillas"),"equipo_id")[equipo]
        base=int(q["dotacion"])+int(self.rc["RC-04"]["valor"]) if p==frente_demo.PARTIDA else int(self.rc["RC-06"]["valor"])
        return equipo,base,int(q["horas_turno"])
