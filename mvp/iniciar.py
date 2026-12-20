"""Arranque local sin instalar dependencias."""
import argparse,webbrowser,threading
import importlib.util
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler
from servidor_http import Servidor
from instalacion import MAX
from gestion import preparar,atender


def origen_permitido(host, origin):
    """El proxy conserva Host y Origin. Nunca confiar en X-Forwarded-Host."""
    if host.split(':')[0] in ('localhost', '127.0.0.1'):
        esperado = 'http://' + host
    else:
        publico = os.environ.get('ODINIA_HOST', '').strip()
        esperado = 'https://' + publico
        if not publico or host != publico or os.environ.get('ODINIA_ORIGIN', '').rstrip('/') != esperado:
            return False
    return origin is None or origin == esperado


class Local(BaseHTTPRequestHandler):
    def ejecutar(self):
        if not origen_permitido(self.headers.get('Host', ''), self.headers.get('Origin')):
            self.send_error(403);return
        data=b''
        if self.command=='POST':
            if self.headers.get_content_type()!='application/json':self.send_error(415);return
            n=int(self.headers.get('Content-Length',0))
            if n<0 or n>MAX:self.send_error(413);return
            data=self.rfile.read(n)
        status,mime,body,file,cookie=atender(self.command,self.path,data,self.headers.get("Cookie",""))
        self.send_response(status)
        self.send_header('Content-Type',mime)
        if cookie:self.send_header('Set-Cookie',cookie)
        if isinstance(body,bytes):
            self.send_header('Content-Length',str(len(body)))
        else:
            self.send_header('Connection','close')
            self.send_header('X-Accel-Buffering','no')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'")
        if file:self.send_header('Content-Disposition','attachment; filename="'+file+'"')
        self.end_headers()
        try:
            for linea in ([body] if isinstance(body,bytes) else body):
                self.wfile.write(linea)
                self.wfile.flush()
        except (BrokenPipeError,ConnectionResetError):
            pass
    do_GET=ejecutar
    do_POST=ejecutar

def rutas(bd):
    gestion = Path(str(bd) + ".gestion.sqlite3")
    memoria = bd.parent / ".grail"
    return bd, gestion, memoria / bd.name, memoria / gestion.name


def seleccionar_base(parser, *, integrada=False, prueba=None):
    """Resolver una vez antes de abrir SQLite. Ambos proyectores heredan OBRA_DB."""
    raiz = Path(__file__).resolve().parent
    opciones = (raiz / "ensayos.sqlite3", raiz.parent / ".local" / "ensayos.sqlite3")
    if prueba is not None:
        bd = prueba.resolve()
        if any(p.exists() or p.is_symlink() for p in rutas(bd)):
            parser.error("La base de prueba y sus memorias deben ser nuevas.")
    elif "OBRA_DB" in os.environ:
        bd = Path(os.environ["OBRA_DB"]).expanduser()
        if not bd.is_absolute():
            parser.error("Usa una ruta absoluta para OBRA_DB.")
        bd = bd.resolve()
    else:
        bd = opciones[int(integrada)]
        alternativa = opciones[int(not integrada)]
        if any(p.exists() for p in rutas(alternativa)):
            print(f"Aviso. Hay otra instalación en {alternativa}. "
                  "Usa OBRA_DB para seleccionarla. Los datos se mantienen separados.", flush=True)
    if bd.is_dir() or bd.name.endswith(".gestion.sqlite3"):
        parser.error("Elige un archivo de obra, sin el sufijo .gestion.sqlite3.")
    _, cartera, demo, proyectos = rutas(bd)
    print(f"Base de obra · {bd}\nCartera · {cartera}\nMemoria de demo · {demo}\n"
          f"Memoria de cartera · {proyectos}", flush=True)
    return bd


if __name__=='__main__':
    args=argparse.ArgumentParser(epilog="OBRA_DB admite una ruta absoluta para compartir la base con el panel React.")
    args.add_argument('--puerto',type=int,default=8765)
    args.add_argument('--sin-navegador',action='store_true')
    args.add_argument('--grail', action='store_true', help='Sincronizar memoria en segundo plano')
    op=args.parse_args()
    if op.grail and not importlib.util.find_spec('grail'):
        args.error('Instala requisitos-grail.txt o inicia sin --grail para trabajar solo con SQLite.')
    bd = seleccionar_base(args)
    bd.parent.mkdir(parents=True, exist_ok=True)
    os.environ["OBRA_DB"] = str(bd)
    serv=Servidor(('127.0.0.1',op.puerto),Local)
    url=f'http://127.0.0.1:{serv.server_port}/'
    print('OdinIA | '+url+' | Ctrl+C para salir.',flush=True)
    if not op.sin_navegador:threading.Timer(.4,webbrowser.open,args=(url,)).start()
    from supervisor_grail import configurar
    supervisor = configurar(op.grail)
    try:
        preparar(supervisor.abrir)
        import seguimiento
        seguimiento.iniciar()
        supervisor.abrir('grail_obras.py')
        serv.servir()
    except KeyboardInterrupt:pass
    finally:
        serv.server_close()
        supervisor.cerrar()
