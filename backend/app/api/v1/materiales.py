from decimal import Decimal
from uuid import UUID
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,model_validator
from fastapi import APIRouter,Depends,HTTPException
from sqlalchemy import select,insert
from sqlalchemy.exc import IntegrityError
from app.core.auth import get_current_identity,require_role_access,require_write_access
from app.db.session import get_db
from app.db.registro_tables import material_ingresos,material_piezas,material_eventos,inventario
from app.services import materiales
router=APIRouter(prefix='/inventario/cajas',tags=['Cajas'])
def administrador(rol=Depends(require_role_access)):
 if rol!='administrador':raise HTTPException(403,'El administrador de sede registra el material.')
class Ingreso(BaseModel):
 model_config=ConfigDict(extra='forbid')
 marca:str|None=Field(None,min_length=1,max_length=60)
 referencia_caja:str|None=Field(None,min_length=1,max_length=50)
 id:UUID
 sku:str=Field(min_length=1,max_length=160)
 cantidad:int=Field(ge=1,le=100)
 ancho_m:Decimal=Field(gt=0,le=5,max_digits=4,decimal_places=3)
 tipo:Literal['entero','partido']
 partes:list[Decimal]=Field(min_length=1,max_length=12)
 largo_m:Decimal|None=Field(default=None,gt=0,le=1000,max_digits=6,decimal_places=2)
 abierto:bool=False
 partes_exhibidas:list[int]|None=None
 @model_validator(mode='after')
 def medidas(self):
  if any(not n.is_finite() or n<=0 or n>5 or n*1000!=(n*1000).to_integral_value() for n in self.partes):raise ValueError('Indica anchos positivos con máximo tres decimales.')
  if sum(self.partes)!=self.ancho_m:raise ValueError('Los anchos de las partes deben sumar el ancho de la caja.')
  if (self.tipo=='entero' and len(self.partes)!=1) or (self.tipo=='partido' and len(self.partes)<2):raise ValueError('Revisa la cantidad de partes.')
  if not self.abierto and self.largo_m is None:raise ValueError('Las cajas nuevas necesitan su largo.')
  if self.partes_exhibidas is not None and (len(set(self.partes_exhibidas))!=len(self.partes_exhibidas) or any(i<1 or i>len(self.partes) for i in self.partes_exhibidas)):raise ValueError('Selecciona partes válidas para exhibir.')
  return self
class Movimiento(BaseModel):
 model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
 revision:int=Field(ge=1)
 tipo:Literal['exhibir','consumo','correccion']
 metros:Decimal|None=Field(default=None,ge=0,le=1000,max_digits=6,decimal_places=2)
 motivo:str=Field(default='',max_length=300)
 @model_validator(mode='after')
 def consumo(self):
  if self.tipo=='consumo' and (self.metros is None or self.metros<=0):raise ValueError('El consumo debe ser mayor que cero.')
  return self
class Material(BaseModel):
 model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
 nombre:str=Field(min_length=2,max_length=80)
 opacidad:int=Field(ge=0,le=100)
 material:Literal['polarizado','pelicula_seguridad']
@router.post('/catalogo',dependencies=[Depends(require_write_access)])
def catalogo(p:Material,db=Depends(get_db)):
 import hashlib
 nombre=' '.join(p.nombre.split())
 sku='material-'+hashlib.sha256(f'{nombre.casefold()}:{p.opacidad}:{p.material}'.encode()).hexdigest()[:32]
 if not db.execute(select(inventario.c.sku).where(inventario.c.sku==sku)).first():
  try:
   db.execute(insert(inventario).values(sku=sku,tecnologia_id=nombre,opacidad_id=str(p.opacidad),material=p.material,disponible_cm=None));db.commit()
  except IntegrityError:
   db.rollback()
   if not db.execute(select(inventario.c.sku).where(inventario.c.sku==sku)).first():raise HTTPException(409,'No se pudo crear el material. Actualiza e intenta de nuevo.')
 return {'sku':sku}
@router.get('')
def listar(db=Depends(get_db)):
 return {'ingresos':[dict(r) for r in db.execute(select(material_ingresos).order_by(material_ingresos.c.created_at.desc())).mappings()], 'piezas':[dict(r) for r in db.execute(select(material_piezas).order_by(material_piezas.c.ingreso_id,material_piezas.c.caja,material_piezas.c.parte)).mappings()]}
@router.get('/{ident}/historial')
def historial(ident:UUID,db=Depends(get_db)):
 return [dict(r) for r in db.execute(select(material_eventos).where(material_eventos.c.pieza_id==str(ident)).order_by(material_eventos.c.created_at,material_eventos.c.id)).mappings()]
@router.post('',dependencies=[Depends(administrador),Depends(require_write_access)])
def ingresar(p:Ingreso,db=Depends(get_db),identity=Depends(get_current_identity)):
 try:r=materiales.ingresar(db,p,identity.email);db.commit();return r
 except IntegrityError:db.rollback();raise HTTPException(409,'El ingreso ya fue registrado. Actualiza el inventario.')
@router.put('/{ident}',dependencies=[Depends(administrador),Depends(require_write_access)])
def mover(ident:UUID,p:Movimiento,db=Depends(get_db),identity=Depends(get_current_identity)):
 r=materiales.mover(db,ident,p,identity.email);db.commit();return r

class ParteExhibicion(BaseModel):
    id: UUID
    revision: int = Field(ge=1)

@router.post('/exhibir', dependencies=[Depends(administrador), Depends(require_write_access)])
def exhibir(partes: list[ParteExhibicion], db=Depends(get_db), identity=Depends(get_current_identity)):
    if not 1 <= len(partes) <= 12 or len({p.id for p in partes}) != len(partes):
        raise HTTPException(422, 'Selecciona entre una y doce partes distintas.')
    try:
        caja = None
        for parte in sorted(partes, key=lambda p: p.id):
            pieza = db.execute(select(material_piezas).where(
                material_piezas.c.id == str(parte.id)).with_for_update()).mappings().first()
            if not pieza or pieza['saldo_cm'] == 0:
                raise HTTPException(409, 'Pieza no disponible. Actualiza el inventario.')
            origen = (pieza['ingreso_id'], pieza['caja'])
            if caja is not None and origen != caja:
                raise HTTPException(422, 'Selecciona partes de una misma caja.')
            caja = origen
            materiales.mover(db, parte.id, Movimiento(revision=parte.revision, tipo='exhibir'), identity.email)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {'exhibidas': len(partes)}
