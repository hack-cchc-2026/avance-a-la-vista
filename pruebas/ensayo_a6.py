"""Ensayo de presentación. Solo --flash permite usar el proveedor con datos sintéticos."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

PREGUNTA = "¿Conviene pasar de 8 a 12 personas en P165? Calcula el beneficio neto y revisa riesgos."


@contextmanager
def iniciar(base,flash):
    env = {k:os.environ[k] for k in ("PATH","SYSTEMROOT","LANG","SSL_CERT_FILE") if k in os.environ}
    if flash:
        env["DEEPSEEK_KEY"] = os.environ["DEEPSEEK_KEY"]
        perfil = base/"mvp/.local/proveedores.json"
        perfil.parent.mkdir()
        perfil.write_text(json.dumps(dict(deepseek=dict(base="https://api.deepseek.com/v1",
                          modelo="deepseek-flash",clave_env="DEEPSEEK_KEY",thinking="disabled",timeout=45))))
    comando = [sys.executable,"-S","mvp/iniciar.py","--sin-navegador","--puerto","0"]
    with (base/"http.log").open("w") as log, subprocess.Popen(
            comando,cwd=base,env=env,stdout=subprocess.PIPE,stderr=log,text=True) as proceso:
        try:
            linea = next((s for s in proceso.stdout if "http://127.0.0.1:" in s), "")
            if not linea:
                raise RuntimeError("El servidor no anunció su dirección. Revisa http.log.")
            yield re.search(r"http://127[.]0[.]0[.]1:[0-9]+/",linea)[0]
        finally:
            proceso.terminate()


def ensayar(p,base,url,salida,flash):
    inicio = time.monotonic()
    errores = []
    p.on("pageerror",lambda e: errores.append(str(e)))
    def permitir(r):
        if r.request.url.startswith(url):
            r.continue_()
        else:
            errores.append("Solicitud externa del navegador")
            r.abort()
    p.route("**/*",permitir)
    def leer(ruta="estado"):
        r = p.request.get(url+"api/"+ruta)
        assert r.ok, r.status
        return r.json()
    def foto(nombre,selector=None):
        assert not errores,errores
        if selector:
            p.locator(selector).screenshot(path=salida/(nombre+".png"))
        else:
            p.screenshot(path=salida/(nombre+".png"),full_page=True)
    def pulsar(nombre):
        p.get_by_role("button",name=nombre,exact=True).first.click()
    def navegar(tab):
        p.locator(f'#nav [data-go="{tab}"]').click()
    def equipo(n):
        with p.expect_response("**/api/accion") as evento:
            p.locator(f'#content .title [data-n="{n}"]').click()
        r = evento.value.json()
        p.locator(f'#content .title [data-n="{n}"].active').wait_for()
        return r["calculo"]

    p.set_default_timeout(10000)
    p.goto(url)
    assert leer("gestion")["inicial"]
    for campo,valor in dict(nombre="Equipo de ensayo",usuario="ensayo",clave=secrets.token_hex(18)).items():
        p.locator(f'[name="{campo}"]').fill(valor)
    pulsar("Crear cuenta y entrar")
    p.get_by_text("Cargar datos demo",exact=True).wait_for()
    assert not leer("gestion")["demo"]
    with p.expect_response("**/api/gestion/demo") as activacion:
        pulsar("Cargar datos demo")
    assert activacion.value.ok,activacion.value.text()[:170]
    p.locator("#motorChat").wait_for()
    sha = leer("version")["commit"]
    assert sha and sha in (base/"LEEME.txt").read_text()
    assert p.locator("#motorChat").input_value()==("flash" if flash else "reglas")
    if not flash:
        assert not leer("proveedores")["proveedores"]
    modo = "flash" if flash else "local"
    reporte = dict(fecha=datetime.now(timezone.utc).isoformat(),commit=sha,modo=modo,pregunta=PREGUNTA)
    navegar("resumen")
    assert leer()["calculo"]["utilidad_inicial"]==74658830
    foto("01-resumen")
    navegar("chat")
    p.locator("#escribir textarea").fill(PREGUNTA)
    with p.expect_response("**/api/chat/eventos" if flash else "**/api/controller") as consulta:
        p.locator("#escribir [type=submit]").click()
    if flash:
        assert consulta.value.ok
        # El chat consume un flujo NDJSON. Comprobar la traza exportada por la propia interfaz.
        p.locator("#exportarChat").wait_for(timeout=150000)
        with p.expect_download() as descarga:
            p.locator("#exportarChat").click()
        turno = json.loads(descarga.value.path().read_text())["turnos"][-1]
        assert "respuesta" in turno,turno.get("error")
        eventos,r = turno["eventos"],turno["respuesta"]
        assert eventos[-1]["tipo"]=="fin"
        assert r["operacion"]["motor"]==r["operacion"]["deepseek"]==800000
        assert "S05" in r["fuentes"] and len(r["llamadas"])>=2
        assert all(l["modelo"]=="deepseek-flash" and l["id"] for l in r["llamadas"])
        reporte.update(operacion=r["operacion"],herramientas=[e["codigo"] for e in eventos if e["tipo"]=="herramienta"],
                       llamadas=[{k:l[k] for k in ("modelo","tokens")} for l in r["llamadas"]],ms=r["ms"])
        p.locator(".mensajeIA .cuenta").wait_for()
        p.locator(".mensajeIA").evaluate("el=>el.scrollIntoView({block:'start'})")
    else:
        r = consulta.value.json()
        assert r["origen"]=="reglas" and "800.000" in str(r["bloques"])
        assert "Reposición de placa" in str(r["bloques"])
        reporte.update(llamadas=[],fuentes=[b["fuente"] for b in r["bloques"]])
        p.get_by_text("Sin llamadas externas",exact=False).wait_for()
    assert leer()["version"]==1
    foto("02-"+modo)
    if flash:
        p.locator(".mensajeIA .actividad summary").first.click()
        p.set_viewport_size({"width":1440,"height":1320})
        p.locator("#mensajes").evaluate("el=>el.scrollTop=el.scrollHeight")
        foto("03-cronologia")
        p.set_viewport_size({"width":1440,"height":960})
        p.locator("#motorChat").select_option("reglas")
        p.locator("#escribir textarea").fill(PREGUNTA)
        p.locator("#escribir [type=submit]").click()
        p.get_by_text("Sin llamadas externas",exact=False).wait_for()
    navegar("escenarios")
    seis = equipo(6)
    partida = next(x for x in seis["partidas"] if x["id"]=="P165")
    assert partida["total"]-partida["avance"]==91 and seis["atraso"]==8
    ocho = equipo(8)
    assert ocho["optima"]=="A1" and not ocho["escenarios"][2]["disponible"]
    assert (ocho["entrega"],ocho["utilidad"])==("2030-09-04",43926426)
    foto("04-imprevisto")
    doce = equipo(12)
    assert (doce["entrega"],doce["utilidad"])==("2030-08-31",44726426)
    assert p.locator('[data-action="aprobar"]').is_disabled()
    reporte["escenarios"]=[{k:c[k] for k in ("id","personas","entrega","atraso","utilidad")} for c in (seis,ocho,doce)]
    navegar("gemelos")
    for rol in ("terreno","bodega","administracion","direccion"):
        f = p.locator(f'form[data-gemelo="{rol}"]')
        f.locator("..").locator("summary").click()
        f.locator("select").select_option("si")
        f.locator("input").fill("Ensayo sintético · "+rol)
        with p.expect_response("**/api/accion") as cambio:
            f.locator("button").click()
        assert cambio.value.ok
        p.locator("#v").get_by_text("v"+str(cambio.value.json()["version"]),exact=False).wait_for()
    p.get_by_text("4 de 4 respaldos",exact=False).wait_for()
    foto("05-gemelos")
    navegar("escenarios")
    p.locator("#rol").select_option("jefatura")
    p.locator("#motivo").fill("Ejercicio con cuatro respaldos simulados y control de avance pendiente")
    p.locator('[data-action="aprobar"]').click()
    p.locator('[data-action="sin_acta"]').wait_for()
    tarea = leer()["estado"]["decision"]
    assert tarea["meta"]==270 and tarea["responsable"]=="ADM-01"
    p.reload()
    p.locator('[data-action="sin_acta"]').wait_for()
    assert leer()["estado"]["decision"]==tarea
    foto("06-decision")
    pulsar("Avanzar sin acta")
    p.get_by_text("Alerta · falta el acta",exact=False).wait_for()
    estado = leer()
    assert estado["investigacion"]["fase"]=="Falta acta"
    assert "Ahorro real por conciliar" in p.locator("#content").inner_text()
    foto("07-control")
    reporte.update(tarea=tarea["tarea_id"],meta=tarea["meta"],control=estado["investigacion"]["fase"],
                   segundos_recorrido=round(time.monotonic()-inicio,1))
    p.get_by_role("link",name="Mis obras").click()
    p.get_by_text("Simular cuatro semanas de obra",exact=True).click()
    p.locator('[data-accion="iniciarSemana:ruta"]').click()
    for n in (1,2):
        p.locator("input[type=file]").set_input_files(base/f"pruebas/cortes-semanales/ruta-0{n}.example.csv")
        pulsar("Aplicar archivo y analizar")
        p.locator(f".serieObra tbody tr:nth-child({n})").wait_for()
    pulsar("Controller ejecutivo")
    card = p.locator("article.prioritaria")
    assert "500.000" in card.locator(".impactoDueno").inner_text()
    card.locator(".resumenTendencia summary").click()
    caso = card.locator('.causaCorte[data-tipo="ruta"]')
    caso.get_by_text("Ver investigación").click()
    caso.locator(".resultadoCausa section").wait_for()
    assert "ELE" in caso.inner_text()
    foto("08-investigacion",".prioritaria .causaCorte[data-tipo=ruta]")
    card.locator(".resumenTendencia summary").click()
    card.locator(".alternativasDueno summary").click()
    card.locator('[name="reducir"]').fill("7")
    card.locator('[name="pendiente"]').fill("8019000")
    with p.expect_response("**/api/gestion/simular") as simulacion:
        pulsar("Simular impacto")
    resultado = simulacion.value.json()
    assert (resultado["utilidad"],resultado["dias"],resultado["nuevas"])==(-300000,-5,["EST"])
    card.locator(".resultadoImpacto strong").first.wait_for()
    foto("09-cartera","article.prioritaria")
    reporte["simulacion_cartera"]=resultado
    (salida/"registro.json").write_text(json.dumps(reporte,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(reporte,ensure_ascii=False))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("zip",type=Path)
    parser.add_argument("salida",type=Path)
    parser.add_argument("--flash",action="store_true",help="Usa datos sintéticos y consume tokens de DeepSeek")
    args=parser.parse_args()
    if not __debug__ or (args.flash and not os.getenv("DEEPSEEK_KEY")):
        parser.error("Ejecuta sin -O. El modo Flash requiere DEEPSEEK_KEY en el entorno.")
    args.salida.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as w:
        with ZipFile(args.zip) as z:
            z.extractall(tmp)
        base=Path(tmp)/"OdinIA"
        with iniciar(base,args.flash) as url:
            browser=w.chromium.launch(executable_path=os.getenv("CHROME"))
            ensayar(browser.new_page(viewport={"width":1440,"height":960}),base,url,args.salida,args.flash)
            browser.close()


if __name__=="__main__":
    main()
