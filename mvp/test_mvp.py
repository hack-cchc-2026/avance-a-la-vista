"""Pruebas reproducibles. No utilizan la base de datos de la presentación."""
import unittest,tempfile,json,base64
from pathlib import Path
import motor as m, servicio as api,ingesta as g
from formatos import escribir
from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED

def file(name,datos=None):
    if datos is None: datos=(api.raiz()/'ejemplos'/name).read_bytes()
    return {'nombre':name,'base64':base64.b64encode(datos).decode()}
class Pruebas(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(setattr,api,'DB',api.DB)
        api.DB=str(Path(temp.name)/'prueba.db')
        api.preparar()
        self.v=1
    def req(self,ruta,code=200,**data):
        res,_,body,_=api.responder('POST' if data else 'GET','/api/'+ruta,json.dumps({'version':self.v,**data}).encode(),usuario=1)
        self.assertEqual(res,code,body[:180])
        r=json.loads(body)
        if res==200:self.v=r['version']
        return r
    def accion(self,a,code=200,**kw):return self.req('accion',code,accion=a,**kw)
    def lote(self,*names):
        return self.req('previsualizar',archivos=[file(n) if isinstance(n,str) else n for n in names])
    def aplicar(self,*args):
        return self.req('aplicar',token=self.lote(*args)['token'])['calculo']
    def reiniciar(self):return self.accion('reiniciar',confirmar='NUEVO_ENSAYO')['calculo']
    def test_base_y_red(self):
        c=self.req('estado')['calculo']
        self.assertEqual(len(c['partidas']),200)
        self.assertEqual(sum(0<i['avance']<i['total'] for i in c['partidas']),43)
        self.assertEqual((len(m.ORDEN),sum(map(len,m.PRED.values()))),(203,319))
        self.assertEqual((c['pv'],c['ev'],c['ac'],c['utilidad']),(822426437,800457617,831293701,43926426))
        self.assertEqual([x['utilidad'] for x in c['escenarios']],[43046426,43926426,44726426])
        self.assertEqual(c['criticas'],['P123','P165'])
        self.assertEqual(self.req('tension')['escenarios'][2]['utilidad'],44111426)
        self.assertEqual(self.req('estado')['calculo']['utilidad'],43926426)
    def test_actualizar_todas(self):
        for formato in ('csv','xlsx'):
            name='partidas.'+formato
            buf=g.plantilla(m.inicial(),'todas',formato)
            res=self.lote(file(name,buf))
            self.assertEqual(res['leidas'],200)
            self.assertFalse(res['errores'] or res.get('token'))
            filas=[['partida_id','ac_clp']]+[[i,r['ac']+120] for i,r in m.base.items()]
            c=self.aplicar(file(name,escribir(filas,formato)))
            self.assertEqual(c['utilidad'],43926426-24000)
            self.assertEqual(sum(r['modificado'] for r in c['partidas']),200)
            self.reiniciar()
    def test_mezcla_y_repeticion(self):
        nombres=['01_avance.csv','02_costo.xlsx','03_plazo.csv']
        c=self.aplicar(*nombres)
        self.assertEqual((c['utilidad'],c['entrega'],c['ev']),(41376426,'2026-09-07',800855453))
        self.assertNotIn('token',self.lote(*nombres))
        self.assertEqual(self.v,2)
        self.assertEqual(c['curva'][3]['ev_clp'],800855453)
        self.assertEqual(c['curva'][4]['ev_clp'],None)
        self.reiniciar()
        self.assertEqual(self.aplicar('05_cierre.xlsx')['utilidad'],41376426)
    def test_otra_ruta(self):
        c=self.aplicar('04_ruta.xlsx')
        self.assertEqual(c['criticas'],['P040'])
        self.assertEqual(c['optima'],'A0')
        self.assertEqual({r['entrega'] for r in c['escenarios']},{'2026-09-16'})
        self.assertEqual(c['utilidad'],38526426)
    def test_recuperacion(self):
        c=self.aplicar('06_recuperar.xlsx')
        self.assertEqual((c['entrega'],c['utilidad']),('2026-08-31',45126426))
    def test_error_atomico(self):
        self.assertEqual(len(self.lote('99_errores.csv')['errores']),4)
        self.assertTrue(self.lote('05_cierre.xlsx','01_avance.csv')['errores'])
        self.assertTrue(self.lote('01_avance.csv',file('malo.xlsx',b'x'))['errores'])
        self.assertEqual(self.req('estado')['version'],1)
        self.assertEqual(self.req('estado')['estado']['cambios'],{})
    def test_otro_caso(self):
        f=file('jurado.csv',b'partida_id,etc_clp\nP019,1755239')
        self.assertEqual(self.aplicar(f)['utilidad'],43426426)
        self.assertEqual(self.reiniciar()['utilidad'],43926426)
        self.assertEqual(len(self.req('estado')['historial']),3)
    def test_bloqueos(self):
        for campo,v in [('ac_clp','1'),('dias_restantes','3'),('avance','9999'),('avance','225.3'),('avance','-1'),('avance','325'),('etc_clp','0'),('etc_clp','1.000'),('avance,corte','224,2031-04-15'),('avance,unidad','224,un'),('avance,x','224,z')]:
            data=('partida_id,'+campo+'\nP165,'+v).encode()
            self.assertTrue(self.lote(file('x.csv',data))['errores'],campo)
    def test_excel_formula(self):
        ent=BytesIO(g.plantilla(m.inicial(),'P138','xlsx'));out=BytesIO()
        with ZipFile(ent) as z,ZipFile(out,'w',ZIP_DEFLATED) as f:
            for n in z.namelist():f.writestr(n,z.read(n).replace(b'<v>310</v>',b'<f>309+1</f><v>310</v>'))
        self.assertIn('fórmula',self.lote(file('dato.xlsx',out.getvalue()))['errores'][0]['detalle'])
    def test_concurrencia(self):
        t=self.lote('02_costo.xlsx')['token']
        self.accion('dotacion',personas=12)
        self.req('aplicar',409,token=t)
        self.req('aplicar',409,token=t,version=1)
        self.assertEqual(self.req('estado')['calculo']['utilidad'],44726426)
    def test_decidir(self):
        args=dict(motivo='Oferta comprobada',rol='jefatura')
        self.accion('aprobar',403,motivo='Ensayo',rol='consulta')
        self.accion('aprobar',409,**args)
        self.accion('dotacion',personas=12)
        self.accion('validar',clave='personal',valor=True)
        self.accion('dotacion',personas=8)
        self.assertFalse(self.req('estado')['estado']['checks'])
        self.accion('dotacion',personas=12)
        for k in api.CHECKS:self.accion('validar',clave=k,valor=True)
        self.assertEqual(self.accion('aprobar',**args)['estado']['decision']['meta'],270)
        self.accion('aprobar',409,**args)
        self.assertEqual(self.accion('sin_acta')['estado']['reloj'],'sin_acta')
        self.reiniciar()
        self.accion('vencer')
        self.accion('validar',409,clave='personal',valor=True)
        self.assertNotIn('responsable',self.accion('rechazar',**args)['estado']['decision'])
    def test_recibo_identificado(self):
        anterior=self.accion('dotacion',personas=12)['propuesta_id']
        self.accion('dotacion',personas=8)
        self.accion('dotacion',personas=12)
        for k in api.CHECKS:
            x=self.accion('validar',clave=k,valor=True)
        b=dict(version=self.v,id_decision='solicitud-1',propuesta_id=x['propuesta_id'],
               motivo='Oferta comprobada',rol='jefatura')
        self.accion('aprobar',409,**dict(b,propuesta_id=anterior))
        self.accion('aprobar',403,**dict(b,rol='consulta'))
        primero=self.accion('aprobar',**b)
        self.assertFalse(primero['repetida'])
        self.assertTrue(primero['recibo']['tarea_id'])
        self.assertEqual(self.accion('aprobar',**b)['recibo'],primero['recibo'])
        self.accion('aprobar',409,**dict(b,motivo='Motivo distinto'))
        self.accion('rechazar',409,**b)
        self.accion('aprobar',403,**dict(b,rol='consulta'))
        self.reiniciar()
        api.preparar()
        v=self.v
        repetida=self.accion('aprobar',**b)
        self.assertEqual(self.v,v)
        self.assertTrue(repetida['repetida'])
        self.assertEqual(repetida['recibo'],primero['recibo'])
        self.assertIsNone(repetida['estado']['decision'])
        rechazo=dict(b,version=v,propuesta_id=repetida['propuesta_id'],id_decision='solicitud-2')
        self.assertNotIn('tarea_id',self.accion('rechazar',**rechazo)['recibo'])
        self.assertTrue(self.accion('rechazar',**rechazo)['repetida'])

if __name__=='__main__':unittest.main()
