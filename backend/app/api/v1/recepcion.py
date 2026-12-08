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

class SolicitudGarantia(BaseModel):
 model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
 id:UUID
 sede:str
 nombre:str=Field(min_length=3,max_length=120)
 telefono:str=Field(pattern=r'^[0-9]{7,15}$')
 placa:str=Field(pattern=r'^[A-Z0-9]{6}$')
 vidrio:str=Field(min_length=3,max_length=120)
 motivo:Literal['instalacion','material']
 descripcion:str=Field(default='',max_length=1000)

@router.post('/garantia/publica',status_code=201)
def recibir_garantia(payload:SolicitudGarantia,db=Depends(get_soporte_db)):
 if payload.sede not in SEDES:raise HTTPException(422,'Sede no válida')
 datos=payload.model_dump(mode='json');datos.pop('id');datos['tipo']='garantia'
 try:
  db.execute(insert(recepciones).values(id=str(payload.id),sede=payload.sede,datos=datos));db.commit()
 except IntegrityError:
  db.rollback()
  if db.scalar(select(recepciones.c.datos).where(recepciones.c.id==str(payload.id)))!=datos:raise HTTPException(409,'El envío cambió.')
 return {'recibido':True}

@router.get('/garantia/opciones',dependencies=[Depends(require_role_access),Depends(require_admin_identity)])
def opciones_garantia(placa:str=Query(min_length=3,max_length=20),sede=Depends(require_sede),db=Depends(get_db)):
 from app.db.registro_tables import instalaciones,vehiculos,trabajadores
 from app.services.trabajo import opciones
 filas=db.execute(select(instalaciones).join(vehiculos,instalaciones.c.vehiculo_id==vehiculos.c.id).where(vehiculos.c.placa==placa.upper(),instalaciones.c.estado!='anulado').order_by(instalaciones.c.id.desc()).limit(30)).mappings()
 return {'instalaciones':[{'id':r['id'],'vidrios':opciones(r['desglose_precios'])} for r in filas if not (r['desglose_precios'] or {}).get('orden_garantia')],
 'instaladores':[dict(r) for r in db.execute(select(trabajadores.c.id,trabajadores.c.nombre,trabajadores.c.activo)).mappings()]}

class AsignarGarantia(BaseModel):
 model_config=ConfigDict(extra='forbid')
 instalacion_id:int=Field(gt=0)
 slot:str=Field(max_length=80)
 instalador_id:UUID
 responsable_original:UUID
 motivo:Literal['instalacion','material']

@router.post('/{ident}/garantia',dependencies=[Depends(require_role_access),Depends(require_admin_identity),Depends(require_write_access)])
def asignar_garantia(ident:UUID,payload:AsignarGarantia,sede=Depends(require_sede),identity=Depends(require_admin_identity),db=Depends(get_db)):
 from sqlalchemy import update
 from app.db.registro_tables import instalaciones,vehiculos,trabajadores,vidrios_realizados,confirmaciones_trabajo
 from app.services.trabajo import opciones
 r=db.execute(select(recepciones).where(recepciones.c.id==str(ident),recepciones.c.sede==sede).with_for_update()).mappings().first()
 if not r or r['datos'].get('tipo')!='garantia':raise HTTPException(404,'Garantía no encontrada')
 if r['instalacion_id']:return {'id':r['instalacion_id']}
 original=db.execute(select(instalaciones).join(vehiculos,vehiculos.c.id==instalaciones.c.vehiculo_id).where(instalaciones.c.id==payload.instalacion_id,vehiculos.c.placa==r['datos']['placa'],instalaciones.c.estado!='anulado')).mappings().first()
 if not original:raise HTTPException(422,'Selecciona la instalación original de esta placa.')
 vidrio=next((v for v in opciones(original['desglose_precios']) if v['slot']==payload.slot),None)
 if not vidrio or vidrio.get('material_pendiente'):raise HTTPException(422,'La instalación original debe tener el vidrio y material definidos.')
 ejecutor=db.execute(select(trabajadores).where(trabajadores.c.id==str(payload.instalador_id),trabajadores.c.activo.is_(True))).mappings().first()
 responsable=db.execute(select(trabajadores).where(trabajadores.c.id==str(payload.responsable_original))).mappings().first()
 if not ejecutor or not responsable:raise HTTPException(422,'Selecciona instaladores registrados; quien repara debe estar activo.')
 real=db.scalar(select(confirmaciones_trabajo.c.trabajador_id).join(vidrios_realizados,vidrios_realizados.c.confirmacion_id==confirmaciones_trabajo.c.id).where(vidrios_realizados.c.instalacion_id==original['id'],vidrios_realizados.c.slot==payload.slot))
 if real and real!=responsable['id']:raise HTTPException(422,'El responsable original no coincide con la orden registrada.')
 paga=payload.motivo=='material' or ejecutor['id']!=responsable['id']
 vidrio=dict(vidrio,opcional=False)
 garantia={'original_id':original['id'],'responsable_original':responsable['id'],'instalador_id':ejecutor['id'],'motivo':payload.motivo,'remunerada':paga,'autorizado_por':identity,'solicitud':r['datos'],'vidrios':[vidrio]}
 d={'ejecucion_version':1,'flujo_proceso':True,'orden_garantia':garantia,'mano_obra':[],'cobro':{'total_cop':0,'pagado_cop':0,'saldo_cop':0,'pagos':[],'comision_admin_cop':0}}
 nuevo=db.execute(insert(instalaciones).values(vehiculo_id=original['vehiculo_id'],tipo_servicio=original['tipo_servicio'],zonas=original['zonas'],asignaciones_instaladores=[{'vidrio':vidrio['vidrio'],'instalador':ejecutor['nombre']}],retiro_material_anterior=True,estado='en_proceso',desglose_precios=d,precio_total_cop=0,moneda='COP',observaciones='Garantía')).inserted_primary_key[0]
 db.execute(update(recepciones).where(recepciones.c.id==str(ident)).values(instalacion_id=nuevo));db.commit()
 return {'id':nuevo}
