from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, insert, update, func, text
from sqlalchemy.exc import IntegrityError
from app.core.auth import require_role_access, require_sede, get_current_identity, require_write_access, acceso_sede
from app.core.config import get_settings
from app.core.sedes import SEDES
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
    vehiculo:str=Field(min_length=2,max_length=120)
    placa:str=Field(default='',pattern=r'^([A-Z0-9]{6})?$')
    servicio:str=Field(default='',max_length=160)
    documento:str=Field(default='',pattern=r'^[0-9]{0,15}$')
    email:str=Field(default='',max_length=254)
    canal:Literal['whatsapp','messenger','facebook','instagram','presencial']='whatsapp'
    @field_validator('email')
    @classmethod
    def correo(cls,v):
        import re
        if v and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',v): raise ValueError('Correo inválido')
        return v.lower()
    observaciones:str=Field(default='',max_length=1500)
class Nueva(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:UUID
    agente_id:str|None=Field(default=None,max_length=100)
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
    sede_destino:str|None=None
    contacto:Literal['enviado','sin_respuesta']|None=None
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
@router.get('/equipo')
def estadisticas_equipo(desde:date,hasta:date,db=Depends(get_soporte_db),rol=Depends(require_role_access)):
    if rol!='gerencia':raise HTTPException(403,'Solo Gerencia puede consultar el equipo.')
    if hasta<desde or (hasta-desde).days>62:raise HTTPException(422,'Consulta un periodo de hasta 63 días.')
    # Cuenta creación, no fecha de cita: reprogramar no atribuye una agenda nueva.
    filtro=(citas.c.created_at>=datetime.combine(desde,time.min,COL),citas.c.created_at<datetime.combine(hasta+timedelta(days=1),time.min,COL))
    rows=db.execute(select(citas.c.agente_id,citas.c.estado,func.count().label('cantidad')).where(*filtro).group_by(citas.c.agente_id,citas.c.estado)).mappings().all()
    equipo=[]
    for a in db.execute(select(agentes).order_by(agentes.c.nombre)).mappings():
        estados={r['estado']:r['cantidad'] for r in rows if r['agente_id']==a['id']}
        equipo.append({**dict(a),'total':sum(estados.values()),'estados':estados})
    return {'asesores':equipo}
@router.get('')
def listar(desde:date,hasta:date,sede=Depends(require_sede),offset:int=Query(0,ge=0),db=Depends(get_soporte_db),dia:date|None=None):
    if hasta<desde or (hasta-desde).days>62:raise HTTPException(422,'Consulta un periodo de hasta 63 días.')
    filtro=(citas.c.sede==sede,citas.c.fecha>=datetime.combine(desde,time.min,COL),citas.c.fecha<datetime.combine(hasta+timedelta(days=1),time.min,COL))
    if dia and not desde<=dia<=hasta:raise HTTPException(422,'El día está fuera del periodo.')
    listado=list(filtro)
    if dia:listado.extend([citas.c.fecha>=datetime.combine(dia,time.min,COL),citas.c.fecha<datetime.combine(dia+timedelta(days=1),time.min,COL)])
    rows=db.execute(select(citas,func.coalesce(agentes.c.nombre,'Administración de sede').label('asesor')).outerjoin(agentes,citas.c.agente_id==agentes.c.id).where(*listado).order_by(citas.c.fecha,citas.c.id).offset(offset).limit(51)).mappings().all()
    resumen=db.execute(select(citas.c.agente_id,func.coalesce(agentes.c.nombre,'Administración de sede').label('asesor'),citas.c.estado,func.count().label('cantidad')).outerjoin(agentes,citas.c.agente_id==agentes.c.id).where(*filtro).group_by(citas.c.agente_id,agentes.c.nombre,citas.c.estado)).mappings().all()
    local=citas.c.fecha if db.bind.dialect.name=='sqlite' else func.timezone('America/Bogota',citas.c.fecha)
    dias=db.execute(select(func.date(local).label('dia'),func.count().label('cantidad')).where(*filtro).group_by(func.date(local))).mappings().all()
    return {'citas':[dict(x) for x in rows[:50]],'hay_mas':len(rows)>50,'resumen':[dict(x) for x in resumen],'dias':[{'dia':str(x['dia']),'cantidad':x['cantidad']} for x in dias]}
def reservar_horario(db,sede,fecha,ident):
    # Serializa reservas de una sede, incluso si llegan de asesores distintos.
    if db.bind.dialect.name=='postgresql':
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:sede))"),{'sede':'agenda:'+sede})
    choque=db.execute(select(citas.c.id).where(citas.c.sede==sede,citas.c.id!=ident,citas.c.estado.in_(['agendada','confirmada','llego']),citas.c.fecha>fecha-timedelta(minutes=15),citas.c.fecha<fecha+timedelta(minutes=15))).first()
    if choque:raise HTTPException(409,'Ya hay una cita a menos de 15 minutos. Elige otra hora.')

@router.post('',dependencies=[Depends(require_write_access)])
def crear(payload:Nueva,sede=Depends(require_sede),identity=Depends(get_current_identity),db=Depends(get_soporte_db),rol=Depends(require_role_access)):
    if rol=='administrador':
        if payload.agente_id:raise HTTPException(403,'La cita presencial se registra a nombre de administración.')
        agente_id='admin:'+identity.email.lower()
    else:
        agente=db.execute(select(agentes).where(agentes.c.id==payload.agente_id,agentes.c.activo.is_(True))).mappings().first()
        if not agente or (identity.email.lower()!=CUENTA_PRUEBAS and agente['email']!=identity.email.lower()):raise HTTPException(403,'Solo puedes agendar con tu propio perfil.')
        agente_id=payload.agente_id
    reservar_horario(db,sede,payload.fecha,str(payload.id))
    values={'id':str(payload.id),'sede':sede,'agente_id':agente_id,'datos':payload.datos.model_dump(),'fecha':payload.fecha,'estado':'agendada','version':1,'historial':[{'accion':'creada','por':identity.email,'fecha':datetime.now(timezone.utc).isoformat()}]}
    try:db.execute(insert(citas).values(**values));db.commit()
    except IntegrityError:
        db.rollback()
        anterior=db.execute(select(citas).where(citas.c.id==str(payload.id),citas.c.sede==sede)).mappings().first()
        if not anterior or anterior['agente_id']!=agente_id or anterior['datos']!=values['datos']:
            raise HTTPException(409,'El envío cambió. Actualiza la agenda antes de volver a guardar.')
        fecha_anterior=anterior['fecha']
        if fecha_anterior.tzinfo is None: fecha_anterior=fecha_anterior.replace(tzinfo=COL)
        if fecha_anterior!=payload.fecha:raise HTTPException(409,'La fecha cambió. Actualiza la agenda.')
    return {'id':str(payload.id)}
@router.put('/{ident}',dependencies=[Depends(require_write_access)])
def cambiar(ident:UUID,payload:Cambio,sede=Depends(require_sede),identity=Depends(get_current_identity),rol=Depends(require_role_access),db=Depends(get_soporte_db),settings=Depends(get_settings)):
    row=db.execute(select(citas).where(citas.c.id==str(ident),citas.c.sede==sede).with_for_update()).mappings().first()
    if not row:raise HTTPException(404,'Cita no encontrada en esta sede.')
    if row['version']!=payload.version:raise HTTPException(409,'La cita cambió. Actualiza la agenda para revisar su estado.')
    destino=payload.sede_destino or sede
    if destino not in SEDES:raise HTTPException(422,'Selecciona una sede válida.')
    if destino!=sede and not acceso_sede(identity.email,rol,destino,settings):raise HTTPException(403,'Call center o Gerencia deben trasladar esta cita a la otra sede.')
    if (payload.fecha or destino!=sede) and payload.estado!='agendada':raise HTTPException(422,'Una cita reprogramada queda pendiente de confirmar.')
    if payload.estado in ('agendada','confirmada','llego'):
        reservar_horario(db,destino,payload.fecha or row['fecha'],str(ident))
    historial=list(row['historial'])+[{'accion':'actualizada','por':identity.email,'fecha':datetime.now(timezone.utc).isoformat(),'estado_anterior':row['estado'],'estado':payload.estado,'cita_anterior':row['fecha'].isoformat(),'cita_nueva':payload.fecha.isoformat() if payload.fecha else None,'sede_anterior':sede,'sede_nueva':destino,'contacto':payload.contacto}]
    values={'estado':payload.estado,'historial':historial,'version':row['version']+1,'sede':destino}
    if payload.fecha:values['fecha']=payload.fecha
    db.execute(update(citas).where(citas.c.id==str(ident),citas.c.sede==sede).values(**values));db.commit()
    return {'actualizada':True}
