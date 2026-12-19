import base64
import io
import unittest
import zipfile

import formatos
import test_gestion


def libro(nombre, filas):
    salida = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(formatos.escribir(filas,"xlsx"))) as original, zipfile.ZipFile(salida,"w") as z:
        for ruta in original.namelist():
            z.writestr(ruta,original.read(ruta).replace(b'name="Cierre"',f'name="{nombre}"'.encode()))
    return base64.b64encode(salida.getvalue()).decode()


def archivos(pre="1FC",nombre="Escuela",total=100):
    presupuesto = [[],["Escuela – Santiago"],["1.1","Muros","m2","2.5",4,10,100]]
    for label,uf in (("COSTO DIRECTO",10),("Gastos generales",2),("Utilidades",1),
                     ("TOTAL NETO",13),("IVA",2),("TOTAL PRESUPUESTO (IVA incluido)",15)):
        presupuesto.append(["",label,"","","",uf,total if uf==10 else uf*10])
    programa = [[],[nombre+" – Santiago"]]+[[]]*5+[
        [1,"0","Inicio",0,"",46447,46447],
        [2,"1.1","Muro",2,pre,46447,46448]+[""]*7+[11]]
    return dict(presupuesto=libro("Presupuesto",presupuesto), programa=libro("Programa",programa),accion="vista")


class Importacion(unittest.TestCase):
    setUp = test_gestion.Gestion.setUp
    api = test_gestion.Gestion.api

    def test_vista_edicion_y_aislamiento(self):
        self.api("obra",dict(accion="guardar",obra=test_gestion.proyecto()))
        antes = self.api()["obras"]
        b = archivos()
        vista = self.api("cchc",b)
        self.assertEqual(self.api()["obras"],antes)
        self.assertEqual(vista["items"][0]["unidad"],"m2")
        self.assertEqual(vista["programa"]-vista["uf"],1)
        self.api("cchc",dict(b,accion="confirmar",id=1))
        nueva,otra = self.api()["obras"]
        self.assertEqual(otra,antes[0])
        self.assertEqual(nueva["presupuesto"],120)
        self.assertEqual(nueva["entrega"],vista["termino"])
        self.assertEqual(nueva["partidas"][1]["pre"],["1"])
        self.api("obra",dict(id=nueva["id"],revision=1,accion="guardar",obra=dict(nueva,cchc={})))
        self.assertEqual(self.api()["obras"][0]["cchc"],vista)

    def test_errores_no_crean_obras(self):
        for b in (archivos("9FC"),archivos("2FC"),archivos(nombre="Otra"),archivos(total=99),
                  dict(archivos(),programa="!!!!"),dict(archivos(),programa="PCFET0NUWVBFPg==")):
            self.api("cchc",dict(b,accion="confirmar"),422)
        self.assertFalse(self.api()["obras"])

    def test_solo_admin(self):
        u = dict(nombre="Editor",usuario="editor",clave="pruebas editor",rol="editor",activa=True,obras=[])
        self.api("usuario",u)
        self.api("entrar",u)
        self.api("cchc",archivos(),403)
        self.api("cchc",dict(archivos(),accion="confirmar"),403)

    def test_project(self):
        xml = """<Project><Name>Escuela</Name><MinutesPerDay>540</MinutesPerDay><Tasks>
        <Task><UID>8</UID><WBS>1</WBS><Name>Inicio</Name><Start>2027-01-01</Start>
        <Finish>2027-01-01</Finish><Cost>0</Cost><Duration>PT0H0M0S</Duration></Task>
        <Task><UID>9</UID><WBS>2</WBS><Name>Muros</Name><Start>2027-01-06</Start>
        <Finish>2027-01-07</Finish><Duration>PT18H0M0S</Duration><Cost>10</Cost>
        <PredecessorLink><Type>1</Type><PredecessorUID>8</PredecessorUID><LinkLag>10800</LinkLag></PredecessorLink>
        </Task></Tasks></Project>"""
        b = dict(archivos(),programa=base64.b64encode(xml.encode()).decode())
        self.assertEqual(self.api("cchc",b)["tareas"][1]["pre"],"8FC+2")
        self.api("cchc",dict(b,accion="confirmar"))
        self.assertEqual(self.api()["obras"][0]["entrega"],"2027-01-07")
