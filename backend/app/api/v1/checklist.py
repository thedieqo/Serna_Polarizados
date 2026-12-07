"""Checklist compartido, separado de los permisos de gestión de la sede."""
from datetime import datetime
from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,Query
from pydantic import BaseModel,Field,ConfigDict
from sqlalchemy import select,func
from app.core.auth import require_role_access,require_sede,get_current_identity,require_write_access
from app.api.v1.soporte import get_soporte_db,require_gerencia
from app.api.v1.panel_sede import pendientes,crear_pendiente,resolver_pendiente,Pendiente,ResolverPendiente,BOGOTA
from app.db.gerencia_tables import pendientes_sede
router=APIRouter(prefix='/checklist',tags=['checklist'],dependencies=[Depends(require_sede),Depends(require_role_access)])
class Tarea(BaseModel):
 model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
 titulo:str=Field(min_length=3,max_length=150)
 categoria:Literal['gerencia','administrador']
@router.get('/conteos',dependencies=[Depends(require_gerencia)])
def conteos(db=Depends(get_soporte_db)):
 rows=db.execute(select(pendientes_sede.c.sede,func.count().label('cantidad')).where(pendientes_sede.c.completado.is_(False)).group_by(pendientes_sede.c.sede)).mappings()
 return {r['sede']:r['cantidad'] for r in rows}
@router.get('')
def listar(offset:int=Query(0,ge=0),completados:bool=False,sede=Depends(require_sede),db=Depends(get_soporte_db)):
 return pendientes(offset,completados,sede,db)
@router.post('',dependencies=[Depends(require_write_access)])
def crear(payload:Tarea,sede=Depends(require_sede),identity=Depends(get_current_identity),db=Depends(get_soporte_db)):
 return crear_pendiente(Pendiente(titulo=payload.titulo,categoria=payload.categoria,vencimiento=datetime.now(BOGOTA).date()),sede,identity,db)
@router.put('/{ident}',dependencies=[Depends(require_write_access)])
def completar(ident:UUID,payload:ResolverPendiente,sede=Depends(require_sede),identity=Depends(get_current_identity),db=Depends(get_soporte_db)):
 return resolver_pendiente(ident,payload,sede,identity,db)
