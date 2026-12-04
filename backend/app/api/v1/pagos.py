from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4
import base64, binascii
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, insert, update, delete
from app.api.v1.soporte import get_soporte_db
from app.core.auth import require_role_access, require_sede, require_write_access, get_current_identity
from app.core.sedes import SEDES
from app.db.gerencia_tables import equipo, actividad
from app.db.pagos_tables import cuentas, tarifas, asistencias, cortes, items
from app.services.pagos import bloquear, sin_corte, persona, calcular
from app.services.ventas import BOGOTA

router=APIRouter(prefix='/pagos',tags=['pagos'])

class Modelo(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)

class Cuenta(Modelo):
    banco:str=Field(min_length=2,max_length=100)
    tipo:str=Field(pattern='^(ahorros|corriente)$')
    numero:str=Field(pattern=r'^[0-9]{5,30}$')
    titular:str=Field(min_length=3,max_length=120)
    documento:str=Field(pattern=r'^[0-9]{5,15}$')
    revision:int=Field(ge=0)

class Tarifa(Modelo):
    desde:date
    diario_cop:int=Field(default=0,ge=0,le=10000000)
    trabajo_cop:int=Field(default=0,ge=0,le=10000000)
    fijo_corte_cop:int=Field(default=0,ge=0,le=100000000)
    frecuencia_fijo:str=Field(default='mensual',pattern='^(mensual|quincenal)$')
    comision_porcentaje:Decimal=Field(default=Decimal('0'),ge=0,le=100,max_digits=5,decimal_places=2)
    motivo:str=Field(min_length=3,max_length=300)

class Asistencia(Modelo):
    empleado_id:UUID
    fecha:date
    tipo:str=Field(pattern='^(asistencia|festivo|ausencia)$')
    revision:int=Field(default=0,ge=0)

class Corte(Modelo):
    sede:str
    desde:date
    hasta:date
    empleados:list[UUID]=Field(min_length=1,max_length=100)
    @model_validator(mode='after')
    def fechas(self):
        if self.sede not in SEDES:raise ValueError('Selecciona una sede válida.')
        if self.hasta<self.desde or (self.hasta-self.desde).days>62:raise ValueError('Selecciona un corte de hasta 63 días.')
        if len(set(self.empleados))!=len(self.empleados):raise ValueError('No repitas empleados.')
        return self

class Pago(Modelo):
    fecha:date
    referencia:str=Field(min_length=3,max_length=150)
    comprobante:str=Field(min_length=8,max_length=11200000)


def auditar(db,empleado,actor,accion,antes,despues,motivo='Gestión de pagos'):
    db.execute(insert(actividad).values(empleado_id=empleado,actor=actor,accion=accion,motivo=motivo,antes=antes,despues=despues))


def solo_gerencia(rol):
    if rol!='gerencia':raise HTTPException(403,'Solo Gerencia puede preparar y aprobar pagos.')

@router.get('/empleados')
def empleados(sede:str,rol=Depends(require_role_access),actual=Depends(require_sede),db=Depends(get_soporte_db)):
    if sede not in SEDES:raise HTTPException(422,'Sede inválida.')
    if rol=='administrador' and sede!=actual:raise HTTPException(403,'Solo puedes registrar asistencia en tu sede.')
    filas=db.execute(select(equipo.c.id,equipo.c.nombre,equipo.c.perfil).where(equipo.c.sede==sede).order_by(equipo.c.nombre)).mappings().all()
    return [dict(f) for f in filas]

@router.get('/configuracion/{ident}')
def configuracion(ident:UUID,rol=Depends(require_role_access),db=Depends(get_soporte_db)):
    solo_gerencia(rol);persona(db,str(ident))
    cuenta=db.execute(select(cuentas).where(cuentas.c.empleado_id==str(ident))).mappings().first()
    planes=db.execute(select(tarifas).where(tarifas.c.empleado_id==str(ident)).order_by(tarifas.c.desde.desc())).mappings().all()
    return {'cuenta':cuenta['datos'] if cuenta else None,'revision':cuenta['revision'] if cuenta else 0,'tarifas':[dict(t) for t in planes]}

@router.put('/configuracion/{ident}/cuenta',dependencies=[Depends(require_write_access)])
def guardar_cuenta(ident:UUID,payload:Cuenta,rol=Depends(require_role_access),identity=Depends(get_current_identity),db=Depends(get_soporte_db)):
    solo_gerencia(rol);bloquear(db);persona(db,str(ident))
    antes=db.execute(select(cuentas).where(cuentas.c.empleado_id==str(ident))).mappings().first()
    if payload.revision!=(antes['revision'] if antes else 0):raise HTTPException(409,'Los datos cambiaron. Vuelve a abrir la ficha.')
    datos=payload.model_dump(exclude={'revision'})
    if antes:db.execute(update(cuentas).where(cuentas.c.empleado_id==str(ident)).values(datos=datos,revision=payload.revision+1))
    else:db.execute(insert(cuentas).values(empleado_id=str(ident),datos=datos,revision=1))
    auditar(db,str(ident),identity.email,'cuenta_pago',antes['datos'] if antes else None,datos)
    db.commit();return {'guardado':True}

@router.post('/configuracion/{ident}/tarifas',dependencies=[Depends(require_write_access)])
def guardar_tarifa(ident:UUID,payload:Tarifa,rol=Depends(require_role_access),identity=Depends(get_current_identity),db=Depends(get_soporte_db)):
    solo_gerencia(rol);bloquear(db);persona(db,str(ident))
    ultimo=db.execute(select(tarifas.c.desde).where(tarifas.c.empleado_id==str(ident)).order_by(tarifas.c.desde.desc())).scalar()
    if ultimo and payload.desde<=ultimo:raise HTTPException(409,'La nueva tarifa debe comenzar después de la última registrada.')
    cerrado=db.execute(select(cortes.c.hasta).join(items,items.c.corte_id==cortes.c.id).where(items.c.empleado_id==str(ident),cortes.c.estado=='aprobado',cortes.c.hasta>=payload.desde)).first()
    if cerrado:raise HTTPException(409,'Esta fecha afecta un corte aprobado. Elige una fecha posterior.')
    datos=payload.model_dump(mode='json',exclude={'desde','motivo'})
    db.execute(insert(tarifas).values(id=str(uuid4()),empleado_id=str(ident),desde=payload.desde,datos=datos,actor=identity.email))
    auditar(db,str(ident),identity.email,'tarifa_pago',None,datos|{'desde':str(payload.desde)},payload.motivo)
    db.commit();return {'guardado':True}

@router.get('/asistencias')
def listar_asistencias(sede:str,desde:date,hasta:date,rol=Depends(require_role_access),actual=Depends(require_sede),db=Depends(get_soporte_db)):
    if sede not in SEDES or hasta<desde or (hasta-desde).days>62:raise HTTPException(422,'Revisa la sede y las fechas.')
    if rol=='administrador' and sede!=actual:raise HTTPException(403,'Solo puedes consultar tu sede.')
    return [dict(r) for r in db.execute(select(asistencias).where(asistencias.c.sede==sede,asistencias.c.fecha>=desde,asistencias.c.fecha<=hasta).order_by(asistencias.c.fecha)).mappings()]

@router.put('/asistencias',dependencies=[Depends(require_write_access)])
def asistencia(payload:Asistencia,rol=Depends(require_role_access),actual=Depends(require_sede),identity=Depends(get_current_identity),db=Depends(get_soporte_db)):
    bloquear(db);p=persona(db,str(payload.empleado_id))
    if p['sede'] not in SEDES:raise HTTPException(422,'Este empleado no tiene sede asignada.')
    if rol=='administrador' and p['sede']!=actual:raise HTTPException(403,'Solo puedes registrar tu sede.')
    if payload.fecha>datetime.now(BOGOTA).date():raise HTTPException(422,'Registra únicamente días ya transcurridos.')
    sin_corte(db,p['id'],payload.fecha,payload.fecha)
    antes=db.execute(select(asistencias).where(asistencias.c.empleado_id==p['id'],asistencias.c.fecha==payload.fecha)).mappings().first()
    if payload.revision!=(antes['revision'] if antes else 0):raise HTTPException(409,'El día ya cambió. Actualiza la asistencia.')
    datos={'sede':p['sede'],'tipo':payload.tipo,'actor':identity.email,'revision':payload.revision+1}
    if antes:db.execute(update(asistencias).where(asistencias.c.empleado_id==p['id'],asistencias.c.fecha==payload.fecha).values(**datos))
    else:db.execute(insert(asistencias).values(empleado_id=p['id'],fecha=payload.fecha,**datos))
    auditar(db,p['id'],identity.email,'asistencia_pago',None,datos|{'fecha':str(payload.fecha)})
    db.commit();return {'guardado':True}

@router.get('/cortes')
def listar_cortes(response:Response,rol=Depends(require_role_access),db=Depends(get_soporte_db),offset:int=Query(0,ge=0)):
    response.headers['Cache-Control']='no-store'
    q=select(cortes)
    if rol=='propietario':q=q.where(cortes.c.estado=='aprobado')
    else:q=q.where(cortes.c.estado!='cancelado')
    filas=db.execute(q.order_by(cortes.c.created_at.desc(),cortes.c.id).offset(offset).limit(31)).mappings().all()
    pagos=db.execute(select(items.c.id,items.c.corte_id,items.c.detalle,items.c.total_cop,items.c.estado,items.c.fecha_pago,items.c.referencia).where(items.c.corte_id.in_([c['id'] for c in filas[:30]]))).mappings().all()
    salida=[dict(c)|{'pagos':[dict(p) for p in pagos if p['corte_id']==c['id']]} for c in filas[:30]]
    return {'cortes':salida,'hay_mas':len(filas)>30}

@router.post('/cortes',dependencies=[Depends(require_write_access)])
def crear_corte(payload:Corte,rol=Depends(require_role_access),identity=Depends(get_current_identity),db=Depends(get_soporte_db)):
    solo_gerencia(rol);bloquear(db)
    if payload.hasta>=datetime.now(BOGOTA).date():raise HTTPException(422,'Espera a que termine el corte para prepararlo.')
    resultados=[]
    for empleado in payload.empleados:
        sin_corte(db,str(empleado),payload.desde,payload.hasta)
        resultados.append((str(empleado),calcular(db,str(empleado),payload.sede,payload.desde,payload.hasta)))
    ident=str(uuid4())
    db.execute(insert(cortes).values(id=ident,sede=payload.sede,desde=payload.desde,hasta=payload.hasta,estado='borrador',creado_por=identity.email))
    for empleado,detalle in resultados:
        if detalle['total_cop']>2000000000:raise HTTPException(422,'El total supera el límite del corte.')
        db.execute(insert(items).values(id=str(uuid4()),corte_id=ident,empleado_id=empleado,detalle=detalle,total_cop=detalle['total_cop'],estado='pendiente'))
        auditar(db,empleado,identity.email,'corte_preparado',None,{'corte_id':ident,'total_cop':detalle['total_cop']})
    db.commit();return {'id':ident}

@router.post('/cortes/{ident}/aprobar',dependencies=[Depends(require_write_access)])
def aprobar(ident:UUID,rol=Depends(require_role_access),identity=Depends(get_current_identity),db=Depends(get_soporte_db)):
    solo_gerencia(rol);bloquear(db)
    c=db.execute(select(cortes).where(cortes.c.id==str(ident)).with_for_update()).mappings().first()
    if not c or c['estado']!='borrador':raise HTTPException(409,'Este corte ya no está pendiente de revisión.')
    for p in db.execute(select(items).where(items.c.corte_id==c['id'])).mappings():
        actual=calcular(db,p['empleado_id'],c['sede'],c['desde'],c['hasta'])
        if actual!=p['detalle']:raise HTTPException(409,'Los datos cambiaron desde la preparación. Cancela este borrador y prepara el corte nuevamente.')
        auditar(db,p['empleado_id'],identity.email,'corte_aprobado',None,{'corte_id':c['id'],'total_cop':p['total_cop']})
    db.execute(update(cortes).where(cortes.c.id==c['id']).values(estado='aprobado',aprobado_por=identity.email,aprobado_en=datetime.now(timezone.utc)))
    db.commit();return {'aprobado':True}

@router.post('/cortes/{ident}/cancelar',dependencies=[Depends(require_write_access)])
def cancelar(ident:UUID,rol=Depends(require_role_access),identity=Depends(get_current_identity),db=Depends(get_soporte_db)):
    solo_gerencia(rol);bloquear(db)
    c=db.execute(select(cortes).where(cortes.c.id==str(ident))).mappings().first()
    if not c or c['estado']!='borrador':raise HTTPException(409,'Solo se puede cancelar un borrador.')
    db.execute(update(cortes).where(cortes.c.id==str(ident)).values(estado='cancelado'))
    auditar(db,str(ident),identity.email,'corte_cancelado',None,{'corte_id':str(ident)})
    db.commit();return {'cancelado':True}

@router.post('/items/{ident}/pagar',dependencies=[Depends(require_write_access)])
def pagar(ident:UUID,payload:Pago,rol=Depends(require_role_access),identity=Depends(get_current_identity),db=Depends(get_soporte_db)):
    if rol!='propietario':raise HTTPException(403,'El dueño registra los pagos realizados.')
    bloquear(db)
    p=db.execute(select(items).where(items.c.id==str(ident)).with_for_update()).mappings().first()
    c=db.execute(select(cortes).where(cortes.c.id==p['corte_id'])).mappings().first() if p else None
    if not c or c['estado']!='aprobado' or p['estado']!='pendiente':raise HTTPException(409,'El pago no está pendiente o aún no está aprobado.')
    if payload.fecha>datetime.now(BOGOTA).date() or payload.fecha<c['hasta']:raise HTTPException(422,'Revisa la fecha del pago.')
    try:contenido=base64.b64decode(payload.comprobante,validate=True)
    except (ValueError,binascii.Error):raise HTTPException(422,'Comprobante inválido.')
    mime='application/pdf' if contenido.startswith(b'%PDF-') else 'image/jpeg' if contenido.startswith(b'\xff\xd8\xff') else 'image/png' if contenido.startswith(b'\x89PNG\r\n\x1a\n') else None
    if not mime or len(contenido)>8*1024*1024:raise HTTPException(422,'Usa un comprobante PDF, JPG o PNG de hasta 8 MB.')
    db.execute(update(items).where(items.c.id==str(ident)).values(estado='pagado',pagado_por=identity.email,fecha_pago=payload.fecha,referencia=payload.referencia,comprobante=contenido,mime=mime,registrado_en=datetime.now(timezone.utc)))
    auditar(db,p['empleado_id'],identity.email,'pago_registrado',None,{'pago_id':str(ident),'total_cop':p['total_cop'],'fecha':str(payload.fecha),'referencia':payload.referencia})
    db.commit();return {'pagado':True}

@router.get('/items/{ident}/comprobante')
def comprobante(ident:UUID,rol=Depends(require_role_access),db=Depends(get_soporte_db)):
    p=db.execute(select(items).join(cortes,cortes.c.id==items.c.corte_id).where(items.c.id==str(ident),cortes.c.estado=='aprobado',items.c.estado=='pagado')).mappings().first()
    if not p:raise HTTPException(404,'Comprobante no disponible.')
    extension={'application/pdf':'pdf','image/jpeg':'jpg','image/png':'png'}[p['mime']]
    return Response(p['comprobante'],media_type=p['mime'],headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Disposition':f'attachment; filename="comprobante.{extension}"'})
