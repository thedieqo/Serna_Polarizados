from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, insert, update, func
from sqlalchemy.exc import IntegrityError
from app.core.auth import require_role_access, require_sede, get_current_identity, require_write_access
from app.core.roles import CUENTA_PRUEBAS
from app.api.v1.soporte import get_soporte_db
from app.db.agenda_tables import agentes, citas
router=APIRouter(prefix='/agenda', tags=['agenda'], dependencies=[Depends(require_role_access),Depends(require_sede)])
COL=timezone(timedelta(hours=-5))
class Agente(BaseModel):
    model_config=ConfigDict(extra='forbid', str_strip_whitespace=True)
    nombre:str=Field(min_length=3,max_length=100)
    email:str=Field(max_length=254,pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    @field_validator('email')
    @classmethod
    def normalizar(cls,v): return v.lower()
class Datos(BaseModel):
    model_config=ConfigDict(extra='forbid', str_strip_whitespace=True)
    nombre:str=Field(min_length=3,max_length=120)
    telefono:str=Field(pattern=r'^[0-9]{7,15}$')
    vehiculo:str=Field(default='',max_length=120)
    placa:str=Field(default='',pattern=r'^([A-Z0-9]{6})?$')
    servicio:str=Field(min_length=2,max_length=160)
    observaciones:str=Field(default='',max_length=1500)
class Nueva(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:UUID
    agente_id:str=Field(max_length=100)
    fecha:datetime
    datos:Datos
    @field_validator('fecha')
    @classmethod
    def zona(cls,v):
        if v.tzinfo is None: raise ValueError('Indica la zona horaria')
        return v.astimezone(COL)
class Cambio(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:int=Field(ge=1)
    estado:Literal['agendada','confirmada','llego','cancelada','no_asistio']
    fecha:datetime|None=None
    @field_validator('fecha')
    @classmethod
    def zona(cls,v):
        if v is not None and v.tzinfo is None: raise ValueError('Indica la zona horaria')
        return v.astimezone(COL) if v else None
@router.get('/agentes')
def listar_agentes(db=Depends(get_soporte_db),identity=Depends(get_current_identity),rol=Depends(require_role_access)):
    q=select(agentes).where(agentes.c.activo.is_(True)).order_by(agentes.c.nombre)
    if rol=='call_center' and identity.email.lower()!=CUENTA_PRUEBAS:q=q.where(agentes.c.email==identity.email.lower())
    return [dict(x) for x in db.execute(q).mappings()]
@router.post('/agentes',dependencies=[Depends(require_write_access)])
def crear_agente(payload:Agente,db=Depends(get_soporte_db)):
    try:
        ident=str(uuid4());db.execute(insert(agentes).values(id=ident,**payload.model_dump(),activo=True));db.commit()
        return {'id':ident}
    except IntegrityError:
        db.rollback();raise HTTPException(409,'Ese correo ya tiene un perfil de call center.')
@router.get('')
def listar(desde:date,hasta:date,sede=Depends(require_sede),offset:int=Query(0,ge=0),db=Depends(get_soporte_db)):
    if hasta<desde or (hasta-desde).days>62:raise HTTPException(422,'Consulta un periodo de hasta 63 días.')
    filtro=(citas.c.sede==sede,citas.c.fecha>=datetime.combine(desde,time.min,COL),citas.c.fecha<datetime.combine(hasta+timedelta(days=1),time.min,COL))
    rows=db.execute(select(citas,agentes.c.nombre.label('asesor')).join(agentes,citas.c.agente_id==agentes.c.id).where(*filtro).order_by(citas.c.fecha,citas.c.id).offset(offset).limit(51)).mappings().all()
    resumen=db.execute(select(agentes.c.id.label('agente_id'),agentes.c.nombre.label('asesor'),citas.c.estado,func.count().label('cantidad')).join(agentes,citas.c.agente_id==agentes.c.id).where(*filtro).group_by(agentes.c.id,agentes.c.nombre,citas.c.estado)).mappings().all()
    return {'citas':[dict(x) for x in rows[:50]],'hay_mas':len(rows)>50,'resumen':[dict(x) for x in resumen]}
@router.post('',dependencies=[Depends(require_write_access)])
def crear(payload:Nueva,sede=Depends(require_sede),identity=Depends(get_current_identity),db=Depends(get_soporte_db)):
    agente=db.execute(select(agentes).where(agentes.c.id==payload.agente_id,agentes.c.activo.is_(True))).mappings().first()
    if not agente or (identity.email.lower()!=CUENTA_PRUEBAS and agente['email']!=identity.email.lower()):raise HTTPException(403,'Solo puedes agendar con tu propio perfil.')
    values={'id':str(payload.id),'sede':sede,'agente_id':payload.agente_id,'datos':payload.datos.model_dump(),'fecha':payload.fecha,'estado':'agendada','version':1,'historial':[{'accion':'creada','por':identity.email,'fecha':datetime.now(timezone.utc).isoformat()}]}
    try:db.execute(insert(citas).values(**values));db.commit()
    except IntegrityError:
        db.rollback()
        anterior=db.execute(select(citas).where(citas.c.id==str(payload.id),citas.c.sede==sede)).mappings().first()
        if not anterior or anterior['agente_id']!=payload.agente_id or anterior['datos']!=values['datos']:
            raise HTTPException(409,'El envío cambió. Actualiza la agenda antes de volver a guardar.')
        fecha_anterior=anterior['fecha']
        if fecha_anterior.tzinfo is None: fecha_anterior=fecha_anterior.replace(tzinfo=COL)
        if fecha_anterior!=payload.fecha:raise HTTPException(409,'La fecha cambió. Actualiza la agenda.')
    return {'id':str(payload.id)}
@router.put('/{ident}',dependencies=[Depends(require_write_access)])
def cambiar(ident:UUID,payload:Cambio,sede=Depends(require_sede),identity=Depends(get_current_identity),rol=Depends(require_role_access),db=Depends(get_soporte_db)):
    row=db.execute(select(citas).where(citas.c.id==str(ident),citas.c.sede==sede).with_for_update()).mappings().first()
    if not row:raise HTTPException(404,'Cita no encontrada en esta sede.')
    if row['version']!=payload.version:raise HTTPException(409,'La cita cambió. Actualiza la agenda para revisar su estado.')
    if payload.fecha and rol not in ('call_center','gerencia'):raise HTTPException(403,'La reprogramación corresponde a call center.')
    historial=list(row['historial'])+[{'accion':'actualizada','por':identity.email,'fecha':datetime.now(timezone.utc).isoformat(),'estado_anterior':row['estado'],'estado':payload.estado,'cita_anterior':row['fecha'].isoformat(),'cita_nueva':payload.fecha.isoformat() if payload.fecha else None}]
    values={'estado':payload.estado,'historial':historial,'version':row['version']+1}
    if payload.fecha:values['fecha']=payload.fecha
    db.execute(update(citas).where(citas.c.id==str(ident),citas.c.sede==sede).values(**values));db.commit()
    return {'actualizada':True}
