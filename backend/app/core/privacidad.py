"""Filtrado de respuestas privadas antes de enviarlas al navegador."""
import json
import re
from fastapi.responses import JSONResponse

PRIVADOS={'cedula','documento','tipo_documento','correo','email','direccion','eps','rh','grupo_sanguineo',
          'foto_mini','contacto_emergencia','telefono_emergencia','cuenta_bancaria','numero_cuenta',
          'salud','fecha_nacimiento','archivos','banco','sangre','documento_cliente','datos_bancarios'}
CORREO=re.compile(r'[^\s<>@]+@[^\s<>@]+')

def limitar(d):
    if isinstance(d,list):return [limitar(x) for x in d]
    if isinstance(d,dict):
        return {k:limitar(v) for k,v in d.items() if k.lower() not in PRIVADOS and not any(x in k.lower() for x in ('documento','cedula','correo','email','emergencia'))}
    if isinstance(d,str) and '@' in d:return CORREO.sub('Cuenta privada',d)
    return d

async def proteger(request,call_next):
    rol=request.headers.get('x-rol')
    ruta=request.url.path
    if not ruta.startswith('/api/v1/') or ruta.startswith(('/api/v1/auth/','/api/v1/mantenimiento/','/api/v1/personal-qr/')) or request.method=='OPTIONS':
        return await call_next(request)
    if rol=='propietario' and request.method not in ('GET','HEAD'):
        return JSONResponse({'detail':'Perfil de solo lectura.'},403)
    res=await call_next(request)
    if rol in ('gerencia','mantenimiento') or 'application/json' not in res.headers.get('content-type',''):
        return res
    body=b''.join([chunk async for chunk in res.body_iterator])
    headers={k:v for k,v in res.headers.items() if k not in ('content-length','etag')}
    headers['cache-control']='private, no-store'
    return JSONResponse(limitar(json.loads(body)),res.status_code,headers=headers)
