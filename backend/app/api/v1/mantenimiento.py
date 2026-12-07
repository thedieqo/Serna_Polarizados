from datetime import datetime,timezone
from uuid import UUID
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import select,insert,update
from sqlalchemy.exc import IntegrityError
from app.core.auth import get_current_identity,require_write_access
from app.core.roles import CUENTA_PRUEBAS
from app.api.v1.soporte import get_soporte_db
from app.db.mantenimiento_tables import pendientes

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
