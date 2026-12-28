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
from app.core.catalogo_productos import LABELS as PRODUCTOS, normalizar_producto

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
  normalizados=[]
  for x in v:
   p=normalizar_producto(x)
   if not p:raise ValueError("Selecciona productos válidos")
   normalizados.append(p["label"])
  if len(set(normalizados))!=len(normalizados):raise ValueError("Selecciona productos válidos")
  return normalizados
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
 filas=db.execute(select(recepciones).where(recepciones.c.sede==sede,recepciones.c.instalacion_id.is_(None)).order_by(recepciones.c.created_at.desc(),recepciones.c.id).offset(offset).limit(21)).mappings().all()
 permitidos={'tipo','nombre','vehiculo','placa','telefono','productos','total_cop','medios','motivo','vidrio','vidrios','descripcion'}
 return {"registros":[dict(x,datos={k:v for k,v in x['datos'].items() if k in permitidos}) for x in filas[:20]],"hay_mas":len(filas)>20}

@router.get('/catalogo-productos')
def catalogo_productos_publico():
 from app.core.catalogo_productos import catalogo_response
 return {'productos':catalogo_response()}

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
 vidrio:str|None=Field(default=None,min_length=3,max_length=120)
 vidrios:list[str]=Field(default_factory=list,max_length=20)
 motivo:Literal['instalacion','material']
 descripcion:str=Field(default='',max_length=1000)

@router.post('/garantia/publica',status_code=201)
def recibir_garantia(payload:SolicitudGarantia,db=Depends(get_soporte_db)):
 if payload.sede not in SEDES:raise HTTPException(422,'Sede no válida')
 if not payload.vidrio and not payload.vidrios:raise HTTPException(422,'Selecciona al menos un vidrio.')
 datos=payload.model_dump(mode='json');datos.pop('id');datos['tipo']='garantia'
 try:
  db.execute(insert(recepciones).values(id=str(payload.id),sede=payload.sede,datos=datos));db.commit()
 except IntegrityError:
  db.rollback()
  if db.scalar(select(recepciones.c.datos).where(recepciones.c.id==str(payload.id)))!=datos:raise HTTPException(409,'El envío cambió.')
 return {'recibido':True}


def catalogo_vidrios_garantia():
 from app.services.trabajo import opciones
 tipos=[('parabrisas',None),('laterales_delanteros',None),('laterales_traseros',None),('luneta',None),('sunroof_simple',None),('sunroof_doble','delantero'),('sunroof_doble','trasero')]
 plan=[{'vidrio_id':t,'panel':p,'tecnologia_id':'','opacidad_id':'','pelicula_seguridad':False} for t,p in tipos]
 return [dict(v,opcional=False) for v in opciones({'ejecucion_version':1,'plan_vidrios':plan})]

@router.get('/garantia/opciones',dependencies=[Depends(require_role_access),Depends(require_admin_identity)])
def opciones_garantia(placa:str=Query(min_length=3,max_length=20),sede=Depends(require_sede),db=Depends(get_db)):
 from app.db.registro_tables import instalaciones,vehiculos,trabajadores,inventario,vidrios_realizados,confirmaciones_trabajo
 from app.services.trabajo import opciones
 filas=db.execute(select(instalaciones).join(vehiculos,instalaciones.c.vehiculo_id==vehiculos.c.id).where(vehiculos.c.placa==placa.upper(),instalaciones.c.estado!='anulado').order_by(instalaciones.c.id.desc()).limit(30)).mappings()
 registros=[]
 for r in filas:
  if (r['desglose_precios'] or {}).get('orden_garantia'):continue
  hechos={h['slot']:h['trabajador_id'] for h in db.execute(select(vidrios_realizados.c.slot,confirmaciones_trabajo.c.trabajador_id).join(confirmaciones_trabajo,confirmaciones_trabajo.c.id==vidrios_realizados.c.confirmacion_id).where(vidrios_realizados.c.instalacion_id==r['id'])).mappings()}
  registros.append({'id':r['id'],'vidrios':[dict(v,responsable_original=hechos.get(v['slot'])) for v in opciones(r['desglose_precios'])]})
 return {'instalaciones':registros,'vidrios':catalogo_vidrios_garantia(),'materiales':[dict(r) for r in db.execute(select(inventario)).mappings()],
 'instaladores':[dict(r) for r in db.execute(select(trabajadores.c.id,trabajadores.c.nombre,trabajadores.c.activo)).mappings()]}

class VidrioGarantia(BaseModel):
 model_config=ConfigDict(extra='forbid')
 slot:str=Field(max_length=80)
 sku:str=Field(min_length=1,max_length=160)
 instalador_id:UUID
 responsable_original:UUID|None=None
 instalacion_id:int|None=Field(default=None,gt=0)
 source_slot:str|None=Field(default=None,max_length=80)

class AsignarGarantia(BaseModel):
 model_config=ConfigDict(extra='forbid')
 instalacion_id:int|None=Field(default=None,gt=0)
 slot:str|None=None
 instalador_id:UUID|None=None
 responsable_original:UUID|None=None
 motivo:Literal['instalacion','material']
 anterior_software:bool=False
 vidrios:list[VidrioGarantia]=Field(default_factory=list,max_length=20)

@router.post('/{ident}/garantia',dependencies=[Depends(require_role_access),Depends(require_admin_identity),Depends(require_write_access)])
def asignar_garantia(ident:UUID,payload:AsignarGarantia,sede=Depends(require_sede),identity=Depends(require_admin_identity),db=Depends(get_db)):
 from sqlalchemy import update
 from app.db.registro_tables import instalaciones,vehiculos,clientes,trabajadores,inventario,vidrios_realizados,confirmaciones_trabajo
 from app.services.trabajo import opciones
 r=db.execute(select(recepciones).where(recepciones.c.id==str(ident),recepciones.c.sede==sede).with_for_update()).mappings().first()
 if not r or r['datos'].get('tipo')!='garantia':raise HTTPException(404,'Garantía no encontrada')
 if r['instalacion_id']:return {'id':r['instalacion_id']}
 vehiculo=db.execute(select(vehiculos).where(vehiculos.c.placa==r['datos']['placa']).with_for_update()).mappings().first()
 trabajos=list(payload.vidrios);original=None
 if not trabajos and payload.instalacion_id and payload.slot and payload.instalador_id:
  original=db.execute(select(instalaciones).where(instalaciones.c.id==payload.instalacion_id)).mappings().first()
  v=next((v for v in opciones(original['desglose_precios']) if v['slot']==payload.slot),None) if original else None
  if v:trabajos=[VidrioGarantia(slot=payload.slot,sku=v['sku'],instalador_id=payload.instalador_id,responsable_original=payload.responsable_original,instalacion_id=payload.instalacion_id,source_slot=payload.slot)]
 if not trabajos or len({v.slot for v in trabajos})!=len(trabajos):raise HTTPException(422,'Selecciona uno o varios vidrios sin repetir.')
 if not payload.anterior_software and (not vehiculo or any(not v.instalacion_id for v in trabajos)):raise HTTPException(422,'Vincula el registro del vehículo o marca anterior al software.')
 catalogo={v['slot']:v for v in catalogo_vidrios_garantia()}
 slots=[];asignaciones={}
 for item in trabajos:
  vidrio=catalogo.get(item.slot)
  if not vidrio:raise HTTPException(422,'Vidrio no válido.')
  material=db.execute(select(inventario).where(inventario.c.sku==item.sku)).mappings().first()
  ejecutor=db.execute(select(trabajadores).where(trabajadores.c.id==str(item.instalador_id),trabajadores.c.activo.is_(True))).mappings().first()
  if not material or not ejecutor:raise HTTPException(422,'Selecciona material e instalador activo de la sede.')
  responsable=str(item.responsable_original) if item.responsable_original else None
  if item.instalacion_id:
   fuente=db.execute(select(instalaciones).where(instalaciones.c.id==item.instalacion_id,instalaciones.c.vehiculo_id==vehiculo['id'] if vehiculo else False,instalaciones.c.estado!='anulado')).mappings().first()
   if not fuente:raise HTTPException(422,'El registro no corresponde al vehículo de esta sede.')
   original=fuente
   source=next((v for v in opciones(fuente['desglose_precios']) if v['slot']==item.source_slot),None)
   if not source or source['vidrio']!=vidrio['vidrio']:raise HTTPException(422,'El vidrio no coincide con el trabajo original.')
   real=db.scalar(select(confirmaciones_trabajo.c.trabajador_id).join(vidrios_realizados,vidrios_realizados.c.confirmacion_id==confirmaciones_trabajo.c.id).where(vidrios_realizados.c.instalacion_id==fuente['id'],vidrios_realizados.c.slot==item.source_slot))
   if real:responsable=real
  if responsable and not db.execute(select(trabajadores.c.id).where(trabajadores.c.id==responsable)).first():raise HTTPException(422,'Responsable original no válido.')
  remunerada=payload.motivo=='material' or ejecutor['id']!=responsable
  slots.append(dict(vidrio,sku=material['sku'],tecnologia_id=material['tecnologia_id'],opacidad=material['opacidad_id'],material=material['material'],instalador_id=ejecutor['id'],responsable_original=responsable,remunerada=remunerada))
  asignaciones[item.slot]=ejecutor['nombre']
 if not vehiculo:
  if not payload.anterior_software:raise HTTPException(422,'Vehículo no encontrado.')
  # Referencia interna explícita, no un documento de identidad inventado.
  cid=db.execute(insert(clientes).values(nombre=r['datos']['nombre'],documento='SIN-DOCUMENTO-GARANTIA:'+str(ident),contacto=r['datos']['telefono'],telefono=r['datos']['telefono'])).inserted_primary_key[0]
  vid=db.execute(insert(vehiculos).values(placa=r['datos']['placa'],cliente_id=cid,marca='Vehículo anterior al software')).inserted_primary_key[0]
 else:vid=vehiculo['id']
 garantia={'version':2,'original_id':original['id'] if original else None,'anterior_software':payload.anterior_software,'motivo':payload.motivo,'autorizado_por':identity,'solicitud':r['datos'],'vidrios':slots}
 d={'ejecucion_version':1,'flujo_proceso':True,'orden_garantia':garantia,'mano_obra':[],'cobro':{'total_cop':0,'pagado_cop':0,'saldo_cop':0,'pagos':[],'comision_admin_cop':0}}
 nuevo=db.execute(insert(instalaciones).values(vehiculo_id=vid,tipo_servicio='polarizado',zonas=[{'vidrio':v['vidrio'],'tecnologia':v['tecnologia_id'],'opacidad':v['opacidad']} for v in slots],asignaciones_instaladores=[{'vidrio':v['vidrio'],'instalador':asignaciones[v['slot']]} for v in slots],retiro_material_anterior=True,estado='en_proceso',desglose_precios=d,precio_total_cop=0,moneda='COP',observaciones='Garantía anterior al software' if payload.anterior_software else 'Garantía')).inserted_primary_key[0]
 db.execute(update(recepciones).where(recepciones.c.id==str(ident)).values(instalacion_id=nuevo));db.commit()
 return {'id':nuevo}
