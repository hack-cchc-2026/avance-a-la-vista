"""Intercambio local. Excel de una hoja, valores planos y sin macros."""
import csv,io,zipfile,re
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from datetime import date,timedelta

def exigir(test,msg):
    if not test: raise ValueError(msg)

def csv_leer(data):
    try:texto=data.decode('utf-8-sig')
    except UnicodeDecodeError:texto=data.decode('cp1252')
    exigir('\0' not in texto,'Guarda como CSV UTF-8 o Excel XLSX.')
    header=texto.splitlines()[0] if texto else ''
    sep=';' if header.count(';')>header.count(',') else ','
    return list(enumerate(csv.reader(io.StringIO(texto),delimiter=sep,strict=True),1))

def excel_leer(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        nombres=z.namelist()
        exigir(len(nombres)<=150 and len(set(nombres))==len(nombres) and sum(f.file_size for f in z.infolist())<=10_000_000,'Libro demasiado grande o duplicado.')
        exigir(not any('vba' in x.lower() or 'externallinks/' in x.lower() for x in nombres),'Exporta sin macros ni vínculos.')
        def xml(s):
            b=z.read(s)
            exigir(b'<!' not in b and b'\0' not in b,'Usa un libro de valores sin declaraciones XML especiales.')
            return ET.fromstring(b)
        libro=xml('xl/workbook.xml')
        hojas=[v for v in nombres if re.fullmatch('xl/worksheets/[^/]+\\.xml',v)]
        exigir(len(hojas)==1 and len(libro.findall('.//{*}sheet'))==1,'Se requiere una sola hoja.')
        def texto(si):
            return ''.join(t.text or '' for t in si.findall('.//{*}t'))
        ss=[texto(si) for si in xml('xl/sharedStrings.xml').findall('{*}si')] if 'xl/sharedStrings.xml' in nombres else []
        offset= date(1904,1,1) if any(t.get('date1904') in ['1','true'] for t in libro.findall('{*}workbookPr')) else date(1899,12,30)
        out=[]
        for fila in xml(hojas[0]).findall('.//{*}sheetData/{*}row'):
            r=int(fila.get('r',len(out)+1));row=[]
            for c in fila.findall('{*}c'):
                ref=c.get('r','')
                exigir(c.find('{*}f') is None,f'Celda {ref} con fórmula. Pega solo los valores.')
                tipo=c.get('t','n');val=c.findtext('{*}v','') or ''
                if tipo=='inlineStr':val=texto(c)
                if not val:continue
                exigir(re.fullmatch('[A-Z][0-9]+',ref),f'Celda fuera de rango en fila {r}.')
                k=ord(ref[0])-65
                exigir(k>=len(row),f'Columnas fuera de orden en fila {r}.')
                if tipo=='s':val=ss[int(val)]
                if tipo=='n' and re.fullmatch(r'[0-9]+\.0+',val):val=val.split('.')[0]
                if tipo in ('e','b'):raise ValueError(f'Revisa la celda {ref}.')
                if out and k<len(out[0][1]) and out[0][1][k].strip().lower()=='corte' and re.fullmatch(r'\d+(\.0+)?',val):
                    val=str(offset+timedelta(days=int(float(val))))
                row+=['']*(k-len(row))+[val]
            if row:out.append((r,row))
        return out

def escribir(filas,ext):
    if ext=='csv':
        s=io.StringIO()
        csv.writer(s,delimiter=';').writerows(filas)
        return s.getvalue().encode('utf-8-sig')
    buf=io.BytesIO()
    ns='http://schemas.openxmlformats.org/'
    tip='application/vnd.openxmlformats-officedocument.spreadsheetml.'
    rel=ns+'officeDocument/2006/relationships'
    def ref(t,path):
        return f'<Relationships xmlns="{ns}package/2006/relationships"><Relationship Id="rId1" Type="{rel}/{t}" Target="{path}"/></Relationships>'
    def celda(i,j,v):
        pos=f'{chr(65+j)}{i}'
        if v is None or v=='':return ''
        if isinstance(v,int):return f'<c r="{pos}"><v>{v}</v></c>'
        return f'<c r="{pos}" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>'
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',f'<Types xmlns="{ns}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="{tip}sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="{tip}worksheet+xml"/></Types>')
        z.writestr('_rels/.rels',ref('officeDocument','xl/workbook.xml'))
        z.writestr('xl/_rels/workbook.xml.rels',ref('worksheet','worksheets/sheet1.xml'))
        s=ns+'spreadsheetml/2006/main'
        z.writestr('xl/workbook.xml',f'<workbook xmlns="{s}" xmlns:r="{rel}"><sheets><sheet name="Cierre" sheetId="1" r:id="rId1"/></sheets></workbook>')
        cols=''.join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i,w in enumerate([17,16,12,14,17,17,20,40],1))
        body=''.join(f'<row r="{i}">'+''.join(celda(i,j,v) for j,v in enumerate(row))+'</row>' for i,row in enumerate(filas,1))
        z.writestr('xl/worksheets/sheet1.xml',f'<worksheet xmlns="{s}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>{cols}</cols><sheetData>{body}</sheetData></worksheet>')
    return buf.getvalue()
