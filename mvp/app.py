"""Entrada opcional FastAPI con los mismos controles de sesión que el servidor local."""
from fastapi import FastAPI, Response, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from instalacion import MAX
from gestion import atender, preparar
import asyncio
import seguimiento

app = FastAPI(title='OdinIA',version='0.3.0')
origenes = ['http://localhost:5173','http://127.0.0.1:5173']
app.add_middleware(CORSMiddleware,allow_origins=origenes,allow_credentials=True,
                   allow_methods=['POST','GET'],allow_headers=['Content-Type'])
preparar()
seguimiento.iniciar()


@app.get('/{ruta:path}',include_in_schema=False)
@app.post('/{ruta:path}',include_in_schema=False)
async def interfaz(request:Request,ruta:str):
    if request.method=="POST":
        if request.headers.get("content-type","").split(";")[0]!="application/json":
            return Response(status_code=415)
        origen = request.headers.get("origin")
        if origen and origen not in origenes+[str(request.base_url).rstrip("/")]:
            return Response(status_code=403)
    body = await request.body()
    if len(body)>MAX:
        return Response(status_code=413)
    target = "/"+ruta+"?"+request.url.query
    code,mime,data,name,cookie = await asyncio.to_thread(
        atender,request.method,target,body,request.headers.get("cookie",""))
    headers = {'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
               'Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'"}
    if name:headers['Content-Disposition']='attachment; filename="'+name+'"'
    if cookie:headers['Set-Cookie']=cookie
    if not isinstance(data,bytes):
        return StreamingResponse(data,media_type=mime,headers={**headers,'X-Accel-Buffering':'no'})
    return Response(data,media_type=mime,status_code=code,headers=headers)
