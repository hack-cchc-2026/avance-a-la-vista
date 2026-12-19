"""A5. Ejecutar con Python 3.12, Playwright y Chromium desde Git o una distribución local."""
import argparse
from contextlib import contextmanager
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ROLES = dict(terreno="personal", administracion="fabrica", direccion="facultad", bodega="material")


@contextmanager
def servidor(base):
    env = dict(os.environ, OBRA_DB=str(base/"a5.sqlite3"))
    for nombre in ("DEEPSEEK_KEY", "OPENAI_API_KEY", "ODINIA_COMMIT"):
        env.pop(nombre, None)
    with (base/"http.log").open("a") as log, subprocess.Popen([sys.executable, "iniciar.py", "--sin-navegador", "--puerto", "0"],
                          cwd=base/"mvp", env=env, stdout=subprocess.PIPE,
                          stderr=log, text=True) as proceso:
        try:
            for linea in proceso.stdout:
                puerto = re.match(r"OdinIA \| http://127\.0\.0\.1:([1-9]\d*)/", linea)
                if puerto:
                    break
            else:
                raise RuntimeError("No se pudo iniciar el servidor del ensayo.")
            yield "http://127.0.0.1:"+puerto[1]
        finally:
            proceso.terminate()


def ejecutar(base, browser, salida, responsable, sha):
    p = browser.new_page(viewport={"width":1366,"height":900},locale="es-CL")
    p.set_default_timeout(8000)
    errores = []
    p.on("pageerror",lambda e: errores.append(str(e)))
    corrida = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    filas = []

    def pedir(ruta,datos=None,codigo=200):
        r = p.request.get(url+ruta) if datos is None else p.request.post(url+ruta,data=datos)
        if r.status!=codigo:
            raise AssertionError((ruta,r.status,r.text()[:140]))
        return r.json()

    def estado():
        return pedir("/api/estado")

    def accion(nombre,**kw):
        return pedir("/api/accion",dict(accion=nombre,version=estado()["version"],**kw))

    def decision(identificador):
        x = estado()
        return dict(accion="aprobar",rol="jefatura",motivo="Ensayo de aceptación",
                    id_decision=identificador,propuesta_id=x["propuesta_id"],version=x["version"])

    def respuesta(rol,valor="si"):
        return accion("responder_gemelo",gemelo=rol,partida="P165",clave=ROLES[rol],
                      respuesta=valor,referencia="Constancia sintética de "+rol)

    def abrir(tab):
        p.goto(url+"/demo#"+tab)
        p.reload()
        p.locator("#content h1").first.wait_for()
        assert p.locator("#v").inner_text().endswith("v"+str(estado()["version"]))

    def registrar(n,nombre,resultado):
        x = estado()
        archivo = f"{n:02}.png"
        assert not errores,errores
        p.screenshot(path=salida/archivo,full_page=True,animations="disabled")
        filas.append(dict(prueba=n,nombre=nombre,resultado="Conforme",detalle=resultado,
                          corrida=corrida,commit=sha,verificador=responsable,ensayo=x["estado"]["ronda"],
                          version=x["version"],captura=archivo))
        (salida/"resultados.json").write_text(json.dumps(filas,indent=2,ensure_ascii=False)+"\n")
        print(n,nombre,resultado,flush=True)

    with servidor(base) as url:
        pedir("/api/gestion/registro",dict(usuario="verificador",nombre="Ensayo A5",clave=secrets.token_hex(16)))
        datos = base/"mvp/demo/datos"
        cierres = datos/"cierres_directos.example.csv"
        original = cierres.read_bytes()
        cierres.write_bytes(b"".join(original.splitlines(keepends=True)[:-1]))
        fallo = pedir("/api/gestion/demo",{},422)
        assert "cierres_directos" in fallo["error"] and not pedir("/api/gestion")["demo"]
        comprobacion = subprocess.run([sys.executable,"-c","""
from base import Datos, Incidencia
try:
    Datos().costos('P165')
except Incidencia as error:
    print(error.codigo, error)
"""],cwd=base/"mvp",text=True,capture_output=True,check=True)
        assert "DATOS_INCOMPLETOS Cierre sin conciliar" in comprobacion.stdout
        cierres.write_bytes(original)
        pedir("/api/gestion/demo",{})
        assert pedir("/api/version")["commit"]==sha
        x = estado()
        c = x["calculo"]
        ids = {i["id"] for i in c["partidas"]}
        assert len(ids)==len(c["partidas"])==200
        with cierres.open() as f:
            registros = list(csv.DictReader(f))
        fechas = {r["fecha"] for r in registros}
        assert len(fechas)==4 and len(registros)==800
        for dia in fechas:
            assert {r["partida_id"] for r in registros if r["estado"]=="conciliado" and r["fecha"]==dia}==ids
        assert c["cv"]==c["ev"]-c["ac"]==-30836084 and c["corte"]=="2030-04-15"
        abrir("resumen")
        registrar(1,"Conciliación","4 cierres de 200 partidas. CV −$30.836.084. Copia incompleta bloqueada al activar (422) y al conciliar (DATOS_INCOMPLETOS).")

        x = accion("dotacion",personas=12)
        c = x["calculo"]
        assert [c[k] for k in ("venta","presupuesto","costo","utilidad")]==[1717103572,1642444742,1672377146,44726426]
        assert (round(c["margen"],2),round(c["conservada"],1))==(2.60,59.9)
        abrir("resumen")
        texto = p.locator("#content").inner_text()
        for valor in ("1.717.103.572","1.642.444.742","1.672.377.146","44.726.426","2,60","59,9"):
            assert valor in texto,valor
        registrar(2,"Informe del dueño","A2 · venta $1.717.103.572, presupuesto $1.642.444.742, costo $1.672.377.146, utilidad $44.726.426, margen 2,60 %, índice 59,9.")

        c = accion("dotacion",personas=6)["calculo"]
        ruta = [r["id"] for r in c["ruta"]]
        p160 = next(i for i in c["partidas"] if i["id"]=="P160")
        assert "P165" in ruta and ruta[-1]=="RECEP" and "P160" not in ruta
        assert p160["holgura"]>0 and c["atraso"]==8 and c["entrega"]=="2030-09-08"
        abrir("escenarios")
        registrar(3,"Ruta crítica",f"P165 en la cadena de recepción, 8 días de atraso. P160 aporta 0 días y tiene {p160['holgura']} días de holgura.")

        x = accion("dotacion",personas=12)
        opciones = x["calculo"]["escenarios"]
        assert [(a["personas"],a["atraso"]) for a in opciones]==[(6,8),(8,4),(12,0)]
        assert opciones[2]["utilidad"]-opciones[1]["utilidad"]==800000
        abrir("escenarios")
        registrar(4,"Comparación","6, 8 y 12 personas proyectan 8, 4 y 0 días de atraso. Diferencia A2 frente a A1 de +$800.000.")

        accion("prometer",partida="P165",necesidad="2030-04-16",meta="2030-04-28",
               equipo_plan=12,equipo_confirmado=12,rendimiento_previo=0.12,presupuesto_clp=6500000,
               responsable="ADM-01",rol="Administración",evidencia="Acta simulada A5",
               pedido_confirmado=True,bloqueo=False)
        for rol in ROLES:
            x=respuesta(rol,"desconocido" if rol=="bodega" else "si")
        assert x["promesas"] and len(x["estado"]["reportes"])==4
        pedir("/api/accion",decision("sin-placa"),409)
        abrir("escenarios")
        p.locator("#rol").select_option("jefatura")
        p.locator("#motivo").fill("Falta respaldo de Bodega")
        assert "comprobante de recepción" in p.locator("#content").inner_text()
        assert p.locator('[data-action="aprobar"]').is_disabled()
        registrar(5,"Evidencia","Promesa y cuatro respuestas. Falta comprobante de Bodega. Aprobación bloqueada en pantalla y API (409).")

        respuesta("bodega")
        antigua = decision("antigua")
        x = accion("dotacion",personas=8)
        assert not x["calculo"]["escenarios"][2]["disponible"] and not x["estado"]["checks"]
        assert x["calculo"]["optima"]=="A1"
        pedir("/api/accion",antigua,409)
        abrir("escenarios")
        x = accion("dotacion",personas=12)
        assert x["propuesta_id"]!=antigua["propuesta_id"]
        for rol in ROLES:
            respuesta(rol)
        pedir("/api/accion",dict(decision("otra"),propuesta_id=antigua["propuesta_id"]),409)
        abrir("escenarios")
        registrar(6,"Cambio de dotación",f"12 → 8 excluye A2. ID {antigua['propuesta_id']} rechazado con 409. Al volver a 12 se emite {x['propuesta_id']}.")

        b = decision("permisos")
        visita = dict(nombre="Solo lectura",usuario="visita",rol="lector",obras=[0],
                      clave=secrets.token_hex(16),activa=True)
        pedir("/api/gestion/usuario",visita)
        lector = browser.new_context()
        try:
            assert lector.request.post(url+"/api/gestion/entrar",data=visita).status==200
            assert lector.request.get(url+"/api/estado").status==200
            assert lector.request.post(url+"/api/accion",data=b).status==403
        finally:
            lector.close()
        pedir("/api/accion",dict(b,rol="consulta"),403)
        pedir("/api/accion",dict(b,version=b["version"]-1),409)
        with (datos/"soporte/ofertas_refuerzo.csv").open() as f:
            assert {r["vigencia_hasta_local"] for r in csv.DictReader(f)}=={"2030-04-16T06:45:00"}
        accion("vencer")
        pedir("/api/accion",decision("vencida"),409)
        assert estado()["estado"]["decision"] is None
        assert estado()["estado"]["reloj"]=="vencida"
        abrir("escenarios")
        registrar(7,"Autorización","Aprobación bloqueada por cuenta lectora y rol simulado de consulta (403), versión antigua (409) y vencimiento simulado del 16/04 a las 06:45 (409).")

        r = pedir("/api/accion",dict(decision("rechazo"),accion="rechazar"))
        assert "responsable" not in r["recibo"] and "tarea_id" not in r["recibo"] and not r["investigacion"]["tareas"]
        accion("reiniciar",confirmar="NUEVO_ENSAYO")
        accion("dotacion",personas=12)
        for rol in ROLES:
            respuesta(rol)
        abrir("escenarios")
        p.locator("#rol").select_option("jefatura")
        p.locator("#motivo").fill("Oferta y respaldos comprobados")
        with p.expect_response("**/api/accion") as envio:
            p.locator('[data-action="aprobar"]').click()
        b = envio.value.request.post_data_json
        primera = envio.value.json()
        tarea = primera["recibo"]
        copia = pedir("/api/accion",b)
        assert copia["repetida"] and copia["recibo"]==tarea and tarea["tarea_id"]
        pedir("/api/accion",dict(b,motivo="Cambio de motivo"),409)
        assert estado()["version"]==primera["version"]
        abrir("escenarios")
        registrar(8,"Reenvío",f"Rechazo sin tarea. Reenvío idéntico recupera {tarea['tarea_id']} sin nueva versión. Motivo distinto con el mismo ID da 409.")

    with servidor(base) as url:
        x = estado()
        assert x["estado"]["decision"]==tarea and pedir("/api/accion",b)["recibo"]==tarea
        accion("reiniciar",confirmar="NUEVO_ENSAYO")
        nuevo = estado()
        assert nuevo["estado"]["ronda"]==x["estado"]["ronda"]+1 and not nuevo["estado"]["decision"]
        assert any(e["detalle"].get("tarea_id")==tarea["tarea_id"] for e in nuevo["historial"])
        abrir("registro")
        registrar(9,"Persistencia","Proceso reiniciado con la misma base. Recibo conservado. Ensayo 3 sin decisión y tarea del ensayo 2 en el historial.")

        accion("dotacion",personas=12)
        for rol in ROLES:
            respuesta(rol)
        r = pedir("/api/accion",decision("seguimiento"))
        assert r["recibo"]["meta"]==270 and r["recibo"]["responsable"]=="ADM-01"
        x = accion("sin_acta")
        assert x["investigacion"]["fase"]=="Falta acta" and x["investigacion"]["tareas"]
        abrir("escenarios")
        texto = p.locator("#content").inner_text()
        assert all(k in texto for k in ("15:01","Alerta","270 m²","Ahorro real por conciliar"))
        registrar(10,"Seguimiento","ADM-01, meta 270 m². Al 18/04 a las 15:01 simuladas, alerta por falta de acta y ahorro pendiente de conciliación.")

        abrir("resumen")
        p.locator("#fuentesCierre summary").click()
        texto = p.locator("#fuentesCierre").inner_text()
        for nombre in ("obras.example.csv","dependencias_cpm.csv","ofertas_refuerzo.csv","costos_por_terminar.csv"):
            assert nombre in texto and ((datos/nombre).exists() or (datos/"soporte"/nombre).exists())
        assert "simuladas" in texto and "historial Git" in texto
        registrar(11,"Explicación","Fuentes de fecha, dotación y costo visibles. Se distinguen cálculo, simulación y trabajo de integración trazable en Git.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("salida",type=Path)
    parser.add_argument("--verificador",required=True)
    parser.add_argument("--copia-local", action="store_true",
                        help="Tomar la aplicación sin Git, credenciales, bases ni perfiles.")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Ejecutar sin -O para habilitar las comprobaciones.")
    args.salida.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as w:
        base = Path(tmp)
        if args.copia_local:
            for modulo in ("mvp", "confiabilidad"):
                destino = base / modulo
                destino.mkdir()
                for archivo in (ROOT / modulo).glob("*.py"):
                    shutil.copyfile(archivo, destino / archivo.name)
            for carpeta in ("web", "demo"):
                shutil.copytree(ROOT / "mvp" / carpeta, base / "mvp" / carpeta,
                                ignore=shutil.ignore_patterns(".*", "*.sqlite*", "*.db", "*.env"))
            # Una exportación Git puede traer el SHA incorporado. Una copia local normal no.
            sha = subprocess.check_output(
                [sys.executable, "-B", "-c", "import despliegue; print(despliegue.COMMIT)"],
                cwd=base / "mvp", env=dict(os.environ, ODINIA_COMMIT=""), text=True
            ).strip()
        else:
            sha = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
            archivo = base/"codigo.tar"
            subprocess.run(["git","archive",sha,"-o",str(archivo)],cwd=ROOT,check=True)
            with tarfile.open(archivo) as t:
                t.extractall(base,filter="data")
        browser = w.chromium.launch(executable_path=os.getenv("CHROME"))
        ejecutar(base,browser,args.salida,args.verificador,sha)
        browser.close()


if __name__=="__main__":
    main()
