import secrets
from fastapi import Response
from datetime import date,datetime,time,timedelta
from typing import Literal
from uuid import UUID, uuid5
from decimal import Decimal
from pydantic import ConfigDict, ValidationError
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func,select,text
from pydantic import BaseModel, Field
from app.core.auth import identidad_verificada,get_current_identity,require_sede,require_role_access,require_write_access
from app.core.sedes import SEDES
from app.db.session import get_db
from app.db.gerencia_tables import equipo
from app.db.agenda_tables import citas
from app.db.registro_tables import instalaciones,vehiculos,inventario
from app.api.v1.soporte import get_soporte_db
from app.api.v1.materiales import Ingreso
from app.services.materiales import ingresar
from app.services.operacion import leer,guardar,registros,config
from app.services.proceso import estado_por_condiciones

zona=ZoneInfo('America/Bogota')
router=APIRouter()
write=[Depends(require_write_access)]
class Config(BaseModel):
    cupos:int=Field(ge=1,le=100)
    intervalo:int=Field(ge=1,le=1440)
    duracion:int=Field(ge=1,le=1440)
    llegada:str=Field(pattern=r'^([01]\d|2[0-3]):[0-5]\d$')

class Permiso(BaseModel):
    empleado:UUID
    inicio:date
    fin:date
    hora:str=Field(pattern=r'^([01]\d|2[0-3]):[0-5]\d$')
    dias:list[int]=Field(min_length=1,max_length=7)

class Cuenta(BaseModel):
    inicio:date
    fin:date
    concepto:str=Field(min_length=4,max_length=240)
    monto:int=Field(strict=True,gt=0,le=1000000000)

def exigir(ok):
    if not ok: raise HTTPException(403,'Acceso restringido.')

def personal(sede:str,usuario=Depends(identidad_verificada),db=Depends(get_soporte_db)):
    exigir(sede in SEDES and usuario.google and usuario.email_verified)
    filas=db.execute(select(equipo).where(equipo.c.sede==sede,equipo.c.activo.is_(True),
        func.lower(func.trim(equipo.c.email))==usuario.email.strip().lower())).mappings().all()
    exigir(len(filas)==1)
    return filas[0]

def horario(db,sede,ident,hoy):
    permiso=leer(db,sede,'permiso',ident)
    if permiso and permiso['inicio']<=hoy.isoformat()<=permiso['fin'] and hoy.weekday() in permiso['dias']:
        return permiso['hora']
    return config(db,sede)['llegada']

class EntradaQR(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    codigo: str = Field(pattern=r'^[A-Za-z0-9_-]{32}$')
    latitud: float = Field(ge=-90, le=90)
    longitud: float = Field(ge=-180, le=180)
    precision: float = Field(gt=0)

@router.post('/operacion/qr-entrada', dependencies=write)
def qr_entrada(response: Response, sede=Depends(require_sede), rol=Depends(require_role_access), db=Depends(get_db)):
    exigir(rol == 'administrador')
    response.headers['Cache-Control'] = 'no-store'
    if db.bind.dialect.name == 'postgresql':
        db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:s))'), {'s':'entrada:'+sede})
    ahora = datetime.now(zona).timestamp()
    activos = leer(db,sede,'qr_entrada','vigentes',True) or {}
    activos = {k:v for k,v in activos.items() if v>ahora}
    codigo = next((k for k,v in activos.items() if v>ahora+45),None)
    if codigo is None:
        codigo = secrets.token_urlsafe(24)
        activos[codigo] = ahora+90
        guardar(db,sede,'qr_entrada','vigentes',activos,True)
    db.commit()
    return dict(codigo=codigo, renueva_ms=max(1000,int((activos[codigo]-ahora-45)*1000)+100),sede=sede)

def lectura_entrada(db,sede,clave,mapa=False):
    dato=leer(db,sede,'entrada',clave)
    if dato and not mapa:
        return {k:v for k,v in dato.items() if k!='ubicacion'}
    return dato

@router.get('/personal-qr/{sede}')
def ficha(sede:str,p=Depends(personal),db=Depends(get_soporte_db)):
    hoy=datetime.now(zona).date()
    clave=f"{hoy}:{p['id']}"
    return dict(nombre=p['nombre'],perfil=p['perfil'],hora=horario(db,sede,p['id'],hoy),
        entrada=lectura_entrada(db,sede,clave),salida=leer(db,sede,'salida',clave))

@router.post('/personal-qr/{sede}/marca/{tipo}',dependencies=write)
def marca(sede:str,tipo:Literal['entrada','salida'],p=Depends(personal),db=Depends(get_soporte_db),registro:EntradaQR|None=None):
    ahora=datetime.now(zona)
    clave=f"{ahora.date()}:{p['id']}"
    extra={}
    if tipo=='entrada':
        activos=leer(db,sede,'qr_entrada','vigentes') or {}
        if not registro or activos.get(registro.codigo,0)<=ahora.timestamp():
            raise HTTPException(409,'El QR venció o no corresponde a la sede. Escanea el código actual.')
        if leer(db,sede,'entrada',clave):
            raise HTTPException(409,'Ya registraste la entrada de hoy.')
        extra['ubicacion']=registro.model_dump(exclude={'codigo'})
    if tipo=='salida' and not leer(db,sede,'entrada',clave):raise HTTPException(409,'Primero registra tu entrada.')
    hora=horario(db,sede,p['id'],ahora.date())
    guardar(db,sede,tipo,clave,dict(**extra,nombre=p['nombre'],hora=ahora.strftime('%H:%M'),fecha=ahora.isoformat(),prevista=hora,
        tarde=tipo=='entrada' and ahora.strftime('%H:%M')>hora))
    db.commit()
    return {'ok':True}

@router.post('/personal-qr/{sede}/cuenta',dependencies=write)
def cuenta(sede:str,c:Cuenta,p=Depends(personal),db=Depends(get_soporte_db)):
    exigir(p['perfil'] in ('administrador','instalador','instalador_ppf'))
    if not c.inicio<=c.fin<=datetime.now(zona).date() or not c.concepto.strip():raise HTTPException(422,'Revisa las fechas y el detalle.')
    clave=f"{p['id']}:{c.inicio}:{c.fin}"
    guardar(db,sede,'cuenta',clave,dict(**c.model_dump(mode='json'),nombre=p['nombre'],
        tipo='Comisión' if p['perfil']=='administrador' else 'Instalaciones sin básico',fecha=datetime.now(zona).isoformat()))
    db.commit()
    return {'ok':True}

@router.get('/operacion/equipo')
def estado(dia:date,sede=Depends(require_sede),rol=Depends(require_role_access),db=Depends(get_db)):
    exigir(rol in ('administrador','gerencia'))
    personas=db.execute(select(equipo.c.id,equipo.c.nombre).where(equipo.c.activo.is_(True),equipo.c.sede==sede).order_by(equipo.c.nombre))
    return dict(config=config(db,sede),equipo=[dict(id=i,nombre=n,hora=horario(db,sede,i,dia),
        entrada=lectura_entrada(db,sede,f'{dia}:{i}',rol=='gerencia'),salida=leer(db,sede,'salida',f'{dia}:{i}'),
        permiso=leer(db,sede,'permiso',i)) for i,n in personas],
        cuentas=list(registros(db,sede,'cuenta').values()) if rol=='gerencia' else [])

@router.put('/operacion/config',dependencies=write)
def configurar(c:Config,sede=Depends(require_sede),rol=Depends(require_role_access),db=Depends(get_db)):
    exigir(rol=='administrador')
    if db.bind.dialect.name=='postgresql':db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:s))'),{'s':'agenda:'+sede})
    guardar(db,sede,'config','sede',c.model_dump(),True)
    db.commit()

@router.put('/operacion/permiso',dependencies=write)
def permiso(c:Permiso,sede=Depends(require_sede),rol=Depends(require_role_access),db=Depends(get_db)):
    exigir(rol=='administrador')
    exigir(db.scalar(select(equipo.c.id).where(equipo.c.id==str(c.empleado),equipo.c.sede==sede,equipo.c.activo.is_(True))))
    if c.fin<c.inicio or not set(c.dias)<=set(range(7)):raise HTTPException(422,'Revisa el permiso.')
    guardar(db,sede,'permiso',str(c.empleado),c.model_dump(mode='json'),True)
    db.commit()

@router.get('/operacion/envios')
def envios(sede=Depends(require_sede),rol=Depends(require_role_access),db=Depends(get_db)):
    return list(registros(db,sede,'envio').values())

class Despacho(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:UUID
    sku:str=Field(min_length=1,max_length=160)
    cantidad:int=Field(ge=1,le=100)
    ancho_m:Decimal=Field(gt=0,le=5,max_digits=4,decimal_places=3)

class RecepcionCaja(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    marca:str=Field(min_length=1,max_length=60)
    largo_m:Decimal=Field(gt=0,le=1000,max_digits=6,decimal_places=2)
    partes:list[Decimal]=Field(min_length=1,max_length=12)

def despachar(db,sede,p,correo):
    if not db.scalar(select(inventario.c.sku).where(inventario.c.sku==p.sku)):
        raise HTTPException(422,'Material no disponible en el catálogo de destino.')
    fecha=datetime.now(zona).isoformat()
    for n in range(1,p.cantidad+1):
        ident=str(p.id if n==1 else uuid5(p.id,str(n)))
        caja=dict(id=ident,sku=p.sku,cantidad=1,ancho_m=str(p.ancho_m))
        guardar(db,sede,'envio',ident,dict(caja=caja,numero=n,total=p.cantidad,enviado=fecha,recibido=None))
        guardar(db,sede,'remitente',ident,dict(email=correo))

@router.post('/operacion/envios',dependencies=write)
def enviar(p:Despacho,sede=Depends(require_sede),rol=Depends(require_role_access),db=Depends(get_db),usuario=Depends(get_current_identity)):
    exigir(rol=='gerencia')
    despachar(db,sede,p,usuario.email)
    db.commit()

@router.post('/operacion/envios/{ident}',dependencies=write)
def recibir(ident:UUID,sede=Depends(require_sede),rol=Depends(require_role_access),db=Depends(get_db),usuario=Depends(get_current_identity),datos:RecepcionCaja|None=None):
    exigir(rol=='administrador')
    d=leer(db,sede,'envio',str(ident),True)
    if not d or d['recibido']:raise HTTPException(409,'Envío no disponible o ya recibido.')
    caja=d['caja']
    if 'numero' in d:
        if not datos:raise HTTPException(422,'Completa la marca, los metros y la división de la caja.')
        caja=dict(caja,**datos.model_dump(),referencia_caja=str(ident)[:8].upper(),
                  tipo='entero' if len(datos.partes)==1 else 'partido',abierto=False)
    try:
        ingreso=Ingreso(**caja)
    except ValidationError:
        raise HTTPException(422,'Revisa que los anchos de las partes sumen el ancho enviado.')
    ingresar(db,ingreso,usuario.email)
    d['caja']=ingreso.model_dump(mode='json')
    d['recibido']=datetime.now(zona).isoformat()
    guardar(db,sede,'envio',str(ident),d,True)
    db.commit()

def categoria(datos):
    vidrios={x['vidrio_id'] for x in datos.get('plan_vidrios',[])}
    panoramas={'parabrisas','luneta'}
    if panoramas.union({'laterales_delanteros','laterales_traseros'})<=vidrios:return 'Completo'
    if vidrios and vidrios<=panoramas:return 'Panorámicos'
    if vidrios and vidrios<={'laterales_delanteros','laterales_traseros'}:return 'Laterales'
    return 'Otros' if vidrios else 'Sin clasificar'

@router.get('/operacion/informe')
def informe(desde:date,hasta:date,excel:bool=False,sede=Depends(require_sede),rol=Depends(require_role_access),db=Depends(get_db)):
    if not 0<=(hasta-desde).days<=366:raise HTTPException(422,'Selecciona un período de hasta 367 días.')
    inicio=datetime.combine(desde,time.min,zona)
    fin=datetime.combine(hasta+timedelta(days=1),time.min,zona)
    q=select(instalaciones,vehiculos.c.placa).join(vehiculos).where(instalaciones.c.fecha>=inicio,instalaciones.c.fecha<fin).order_by(instalaciones.c.fecha.desc())
    solicitudes=registros(db,sede,'factura')
    ventas=[]
    grupos={}
    nombres={e:n for e,n in db.execute(select(equipo.c.email,equipo.c.nombre).where(equipo.c.sede==sede))}
    for r in db.execute(q).mappings():
        d=r['desglose_precios'] or {}
        if d.get('orden_garantia') or r['estado'] in ('cancelado','anulado'):continue
        cobro=d.get('cobro') or {}
        cerrada=estado_por_condiciones(db,r)=='finalizado'
        fecha=r['fecha'].astimezone(zona).strftime('%Y-%m-%d')
        vendedor=d.get('vendedor')
        nombre=nombres.get(vendedor,'Sin asignar' if not vendedor else 'Administrador de sede')
        tipo=categoria(d)
        total=cobro.get('total_cop') or r['precio_total_cop'] or 0
        ventas.append(dict(id=r['id'],fecha=fecha,placa=r['placa'],tipo=tipo,vendedor=nombre,
            total=total,estado='Cerrada' if cerrada else 'En proceso',pagado=cobro.get('pagado_cop',0),
            medios=', '.join(f"{p['medio']} {p['monto_cop']}" for p in cobro.get('pagos',[])),
            facturacion='Pendiente de Siigo' if str(r['id']) in solicitudes else 'Sin enviar'))
        if cerrada:
            key=(fecha[:7],vendedor,tipo)
            g=grupos.setdefault(key,dict(mes=fecha[:7],vendedor=nombre,tipo=tipo,cantidad=0,total=0))
            g['cantidad']+=1
            g['total']+=total
            g['promedio']=round(g['total']/g['cantidad'])
    if excel:
        from openpyxl import Workbook
        from fastapi.responses import Response
        from io import BytesIO
        libro=Workbook()
        for hoja,titulo,datos,campos in [(libro.active,'Ventas',ventas,'fecha placa tipo vendedor total estado pagado medios facturacion'),
                (libro.create_sheet(),'Rendimiento',grupos.values(),'mes vendedor tipo cantidad total promedio')]:
            hoja.title=titulo
            hoja.freeze_panes='A2'
            hoja.append([s.capitalize() for s in campos.split()])
            for row in datos:
                hoja.append([row[k] for k in campos.split()])
                for celda in hoja[hoja.max_row]:
                    if celda.data_type=='f':celda.data_type='s'
            hoja.auto_filter.ref=hoja.dimensions
            for columna in hoja.columns:hoja.column_dimensions[columna[0].column_letter].width=26
        buf=BytesIO()
        libro.save(buf)
        return Response(buf.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={'Content-Disposition':f'attachment; filename="ventas-{sede}-{desde}-{hasta}.xlsx"'})
    agenda=[dict(fecha=f.astimezone(zona).strftime('%Y-%m-%d %H:%M'),estado=e,placa=d.get('placa','')) for f,e,d in
        db.execute(select(citas.c.fecha,citas.c.estado,citas.c.datos).where(citas.c.sede==sede,citas.c.fecha>=inicio,citas.c.fecha<fin).order_by(citas.c.fecha))]
    return dict(ventas=ventas,grupos=list(grupos.values()),agenda=agenda)

@router.post('/operacion/factura/{ident}',dependencies=write)
def facturar(ident:int,sede=Depends(require_sede),rol=Depends(require_role_access),db=Depends(get_db),usuario=Depends(get_current_identity)):
    exigir(rol in ('gerencia','administrador'))
    row=db.execute(select(instalaciones).where(instalaciones.c.id==ident).with_for_update()).mappings().first()
    if not row or (row['desglose_precios'] or {}).get('orden_garantia') or estado_por_condiciones(db,row)!='finalizado':
        raise HTTPException(409,'Falta el pago completo o la orden de servicio.')
    guardar(db,sede,'factura',str(ident),dict(fecha=datetime.now(zona).isoformat(),por=usuario.email,estado='pendiente_siigo'))
    db.commit()
