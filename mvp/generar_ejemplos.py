from pathlib import Path
from formatos import escribir
from ingesta import CAB
def guardar(nombre,filas):
    (Path(__file__).parent/'ejemplos'/nombre).write_bytes(escribir([CAB]+filas,nombre.split('.')[-1]))
if __name__=='__main__':
    f='2030-04-15'
    obra=['P160',f,'m2',72,2472696,953840,None,'Acta 72 · recinto sur']
    costo=['P138',f,'m2',None,None,3625301,None,'Nueva oferta de fundaciones']
    plazo=['P123',f,'un',None,None,None,30,'Reprogramación montaje']
    guardar('01_avance.csv',[obra])
    guardar('02_costo.xlsx',[costo])
    guardar('03_plazo.csv',[plazo])
    guardar('04_ruta.xlsx',[['P040',f,'m2',None,None,None,151,'Prueba extrema de restricción']])
    guardar('05_cierre.xlsx',[obra,costo,plazo])
    guardar('06_recuperar.xlsx',[['P123',f,'un',None,None,8004208,23,'Oferta simulada para acortar montaje en cuatro días']])
    guardar('99_errores.csv',[costo,['P160',f,'m2',130],['P888',f,'un',7],costo,['P019',f,'m2',10]])
