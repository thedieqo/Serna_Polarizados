from uuid import UUID
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Query
from pydantic import BaseModel,ConfigDict,Field,field_validator
from sqlalchemy import select,insert
from sqlalchemy.exc import IntegrityError
from app.api.v1.soporte import get_soporte_db
from app.core.auth import require_sede,require_role_access,require_admin_identity
from app.db.recepcion_tables import recepciones
from app.core.sedes import SEDES

PRODUCTOS=["Polarizado nano cerámico","Película nano cerámico","Polarizado High definition","Película High definition","Polarizado Ultra Hd","Película Ultra Hd","Polarizado IRX","Película IRX","Polarizado Color Stable 3M","Película Color Stable 3M","Polarizado Ceramic IR 3M","Película Ceramic IR 3M","Laminado Semi-blindaje","PPF","Wrap","Winshield"]
MEDIOS=["efectivo","transferencia","tarjeta_debito","tarjeta_credito","sistecredito"]
router=APIRouter(prefix="/recepcion",tags=["recepcion"])
class Recepcion(BaseModel):
 model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
 id:UUID
 sede:str="el-carmen"
 @field_validator("sede")
 @classmethod
 def sede_valida(cls,v):
  if v not in SEDES:raise ValueError("Sede no válida")
  return v
 nombre:str=Field(min_length=3,max_length=120)
 tipo_documento:Literal["Cédula","NIT","Cédula de extranjería"]
 documento:str=Field(pattern=r"^[0-9]{5,15}$")
 email:str=Field(max_length=254,pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
 telefono:str|None=Field(default=None,pattern=r"^[0-9]{7,15}$")
 vehiculo:str=Field(min_length=2,max_length=120)
 placa:str=Field(pattern=r"^[A-Z0-9]{6}$")
 productos:list[str]=Field(min_length=1,max_length=16)
 total_cop:int=Field(strict=True,gt=0,le=1000000000)
 medios:list[str]=Field(min_length=1,max_length=5)
 @field_validator("nombre","vehiculo")
 @classmethod
 def nombres(cls,v):return ' '.join(x[:1].upper()+x[1:].lower() for x in v.split())
 @field_validator("productos")
 @classmethod
 def productos_validos(cls,v):
  if len(set(v))!=len(v) or any(x not in PRODUCTOS for x in v):raise ValueError("Selecciona productos válidos")
  return v
 @field_validator("medios")
 @classmethod
 def medios_validos(cls,v):
  if len(set(v))!=len(v) or any(x not in MEDIOS for x in v):raise ValueError("Selecciona medios válidos")
  return v
@router.post("/publica",status_code=201)
def recibir(payload:Recepcion,db=Depends(get_soporte_db)):
 datos=payload.model_dump(mode="json");datos.pop("id")
 try:
  db.execute(insert(recepciones).values(id=str(payload.id),sede=payload.sede,datos=datos));db.commit()
 except IntegrityError:
  db.rollback()
  anterior=db.execute(select(recepciones.c.datos).where(recepciones.c.id==str(payload.id))).scalar_one_or_none()
  if anterior!=datos:raise HTTPException(409,"El envío cambió; inicia un nuevo registro.")
 return {"recibido":True}
@router.get("/pendientes",dependencies=[Depends(require_role_access),Depends(require_admin_identity)])
def pendientes(sede=Depends(require_sede),offset:int=Query(0,ge=0),db=Depends(get_soporte_db)):
 filas=db.execute(select(recepciones).where(recepciones.c.sede==sede,recepciones.c.instalacion_id.is_(None)).order_by(recepciones.c.created_at,recepciones.c.id).offset(offset).limit(21)).mappings().all()
 return {"registros":[dict(x) for x in filas[:20]],"hay_mas":len(filas)>20}

from datetime import datetime
from app.core.auth import require_write_access
from app.db.session import get_db
from app.schemas.registro_instalacion import RegistroInstalacionCreate,PagoInput
from app.services.registro_instalacion import guardar_registro,RegistroConflictError
class ConfirmarValor(BaseModel):
 model_config=ConfigDict(extra='forbid')
 valor_confirmado:Literal[True]
 total_cop:int=Field(strict=True,gt=0,le=1000000000)
 fecha:datetime
 pagos:list[PagoInput]=Field(min_length=1,max_length=20)
 @field_validator('fecha')
 @classmethod
 def fecha_con_zona(cls,v):
  if v.tzinfo is None:raise ValueError('La fecha debe indicar la zona horaria de Colombia')
  return v

@router.post('/{ident}/confirmar',dependencies=[Depends(require_role_access),Depends(require_admin_identity),Depends(require_write_access)])
def confirmar_valor(ident:UUID,payload:ConfirmarValor,sede=Depends(require_sede),db=Depends(get_db)):
 fila=db.execute(select(recepciones).where(recepciones.c.id==str(ident),recepciones.c.sede==sede)).mappings().first()
 if not fila:raise HTTPException(404,'Recepción no encontrada en esta sede')
 d=fila['datos']
 try:
  registro=RegistroInstalacionCreate(recepcion_id=str(ident),cliente={'nombre':d['nombre'],'documento':d['documento'],'email':d['email'],'telefono':d.get('telefono')},vehiculo={'placa':d['placa'],'marca':d['vehiculo']},tipo_factura='normal',fecha=payload.fecha,total_acordado_cop=payload.total_cop,pagos=payload.pagos,detalles=[])
  return guardar_registro(db,registro,sede=sede)
 except RegistroConflictError as e:raise HTTPException(409,e.message)
 except ValueError as e:raise HTTPException(422,str(e))
