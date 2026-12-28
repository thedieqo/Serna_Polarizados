from datetime import datetime,timezone
from uuid import UUID
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,ConfigDict,Field,field_validator
from sqlalchemy import select,insert,update
from sqlalchemy.exc import IntegrityError
from app.core.auth import get_current_identity,require_write_access
from app.core.roles import CUENTA_PRUEBAS, CONFIG_DIRECCION
from app.api.v1.soporte import get_soporte_db
from app.db.mantenimiento_tables import pendientes,gerencia_config,gerencia_historial

def autorizar(identity=Depends(get_current_identity)):
 if not identity.email_verified or identity.email.lower()!=CUENTA_PRUEBAS:
  raise HTTPException(403,'Este espacio es privado de Mantenimiento.')
 return identity
router=APIRouter(prefix='/mantenimiento',tags=['mantenimiento'],dependencies=[Depends(autorizar)])
class Datos(BaseModel):
 model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
 titulo:str=Field(min_length=3,max_length=160)
 detalle:str=Field(default='',max_length=6000)
 estado:Literal['pendiente','en_revision','resuelto']='pendiente'
class Nuevo(Datos):
 id:UUID
class Edicion(Datos):
 revision:int=Field(ge=1)
def evento(identity,p):
 return {'fecha':datetime.now(timezone.utc).isoformat(),'por':identity.email,**p.model_dump(exclude={'id','revision'})}
@router.get('/pendientes')
def listar(db=Depends(get_soporte_db)):
 return {'pendientes':[dict(r) for r in db.execute(select(pendientes).order_by(pendientes.c.updated_at.desc())).mappings()]}
@router.post('/pendientes',dependencies=[Depends(require_write_access)])
def crear(p:Nuevo,identity=Depends(autorizar),db=Depends(get_soporte_db)):
 datos=p.model_dump(exclude={'id'})|{'id':str(p.id),'revision':1,'historial':[evento(identity,p)]}
 try:db.execute(insert(pendientes).values(**datos));db.commit()
 except IntegrityError:
  db.rollback();raise HTTPException(409,'Este pendiente ya existe. Actualiza la lista.')
 return datos
@router.put('/pendientes/{ident}',dependencies=[Depends(require_write_access)])
def editar(ident:UUID,p:Edicion,identity=Depends(autorizar),db=Depends(get_soporte_db)):
 antes=db.execute(select(pendientes).where(pendientes.c.id==str(ident)).with_for_update()).mappings().first()
 if not antes:raise HTTPException(404,'No encontramos el pendiente.')
 if antes['revision']!=p.revision:raise HTTPException(409,'El pendiente cambió. Actualiza antes de guardar.')
 datos=p.model_dump(exclude={'revision'})|{'revision':p.revision+1,'historial':antes['historial']+[evento(identity,p)],'updated_at':datetime.now(timezone.utc)}
 db.execute(update(pendientes).where(pendientes.c.id==str(ident)).values(**datos));db.commit()
 return {'id':str(ident),**datos}

class CambioGerencia(BaseModel):
 model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
 email:str|None=Field(max_length=254,pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
 motivo:str=Field(min_length=10,max_length=300)
 revision:int=Field(ge=0)
 @field_validator('email')
 @classmethod
 def normalizar(cls,v):return v.lower() if v else None

def _config_gerencia(db):
 return db.execute(select(gerencia_config).where(gerencia_config.c.id==CONFIG_DIRECCION)).mappings().first()

def _payload_gerencia(actual,db):
 historial=[dict(r) for r in db.execute(select(gerencia_historial).order_by(gerencia_historial.c.id.desc()).limit(20)).mappings()]
 return {'email':(actual['email'] if actual else None),'asignado':bool(actual and (actual['email'] or '').strip()),'revision':(actual['revision'] if actual else 0),'updated_by':(actual['updated_by'] if actual else None),'updated_at':(actual['updated_at'] if actual else None),'historial':historial}

@router.get('/gerencia')
def leer_gerencia(db=Depends(get_soporte_db)):
 return _payload_gerencia(_config_gerencia(db),db)

@router.put('/gerencia',dependencies=[Depends(require_write_access)])
def cambiar_gerencia(p:CambioGerencia,identity=Depends(autorizar),db=Depends(get_soporte_db)):
 if p.email is None and not p.revision:raise HTTPException(409,"No hay acceso para revocar.")
 if p.email==CUENTA_PRUEBAS.lower():raise HTTPException(409,'Este correo está reservado para Mantenimiento.')
 actual=db.execute(select(gerencia_config).where(gerencia_config.c.id==CONFIG_DIRECCION).with_for_update()).mappings().first()
 ahora=datetime.now(timezone.utc)
 try:
  if not actual:
   if p.revision!=0:raise HTTPException(409,'El correo de Dirección General cambió. Actualiza antes de guardar.')
   db.execute(insert(gerencia_config).values(id=CONFIG_DIRECCION,email=p.email,revision=1,updated_by=identity.email,updated_at=ahora))
   db.execute(insert(gerencia_historial).values(email_anterior=None,email_nuevo=p.email,motivo=p.motivo,actor=identity.email,created_at=ahora))
  else:
   if actual['revision']!=p.revision:raise HTTPException(409,'El correo de Dirección General cambió. Actualiza antes de guardar.')
   if actual['email'] and p.email==actual['email']:raise HTTPException(409,'El correo indicado ya es el de Dirección General.')
   db.execute(insert(gerencia_historial).values(email_anterior=actual['email'],email_nuevo=p.email,motivo=p.motivo,actor=identity.email,created_at=ahora))
   db.execute(update(gerencia_config).where(gerencia_config.c.id==CONFIG_DIRECCION).values(email=p.email,revision=actual['revision']+1,updated_by=identity.email,updated_at=ahora))
  db.commit()
 except IntegrityError:
  db.rollback();raise HTTPException(409,'No pudimos guardar el cambio. Actualiza e intenta nuevamente.')
 except HTTPException:
  db.rollback();raise
 return _payload_gerencia(_config_gerencia(db),db)
