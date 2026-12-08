from datetime import date
from uuid import UUID
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import select,insert,update
from app.core.auth import require_sede,require_role_access,require_write_access,get_current_identity
from app.db.session import get_db
from app.db.caja_tables import config,gastos,cierres,accesos
from app.services import caja
router=APIRouter(prefix='/caja',tags=['Caja por sede'])
def admin(rol=Depends(require_role_access)):
 if rol!='administrador':raise HTTPException(403,'Solo el administrador registra la caja.')
def gerente(rol=Depends(require_role_access)):
 if rol!='gerencia':raise HTTPException(403,'Solo Gerencia revisa la apertura.')
class Apertura(BaseModel):
 model_config=ConfigDict(extra='forbid')
 fecha:date
 efectivo_cop:int=Field(strict=True,ge=0,le=1000000000000)
class Gasto(BaseModel):
 model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
 id:UUID
 fecha:date
 detalle:str=Field(min_length=3,max_length=500)
 medio:Literal['efectivo','transferencia','tarjeta_debito','tarjeta_credito','sistecredito','bold']='efectivo'
 monto_cop:int=Field(strict=True,gt=0,le=1000000000)
class Cierre(BaseModel):
 fecha:date
@router.get('')
def ver(desde:date,hasta:date,sede=Depends(require_sede),db=Depends(get_db)):
 if (hasta-desde).days>366:raise HTTPException(422,'El periodo máximo es un año.')
 r=caja.reporte(db,sede,desde,hasta)
 r['cierres']=[{'fecha':x['fecha'].isoformat(),'por':x['por'],'datos':x['datos']} for x in db.execute(select(cierres).where(cierres.c.sede==sede,cierres.c.fecha>=desde,cierres.c.fecha<=hasta)).mappings()]
 return r
@router.post('/apertura',dependencies=[Depends(admin),Depends(require_write_access)])
def abrir(p:Apertura,sede=Depends(require_sede),db=Depends(get_db),identity=Depends(get_current_identity)):
 caja.bloquear(db,sede)
 if p.fecha>caja.hoy():raise HTTPException(422,'La apertura no puede ser futura.')
 if db.execute(select(config).where(config.c.sede==sede)).first():raise HTTPException(409,'La apertura ya fue registrada.')
 db.execute(insert(config).values(sede=sede,fecha=p.fecha,efectivo_cop=p.efectivo_cop,por=identity.email));db.commit()
 return {'registrado':True}
@router.put('/apertura/revisar',dependencies=[Depends(gerente),Depends(require_write_access)])
def revisar(sede=Depends(require_sede),db=Depends(get_db),identity=Depends(get_current_identity)):
 caja.bloquear(db,sede)
 if not db.execute(select(config).where(config.c.sede==sede)).first():raise HTTPException(404,'No existe apertura.')
 db.execute(update(config).where(config.c.sede==sede).values(revisado_por=identity.email));db.commit()
 return {'revisado':True}
@router.post('/gastos',dependencies=[Depends(admin),Depends(require_write_access)])
def gastar(p:Gasto,sede=Depends(require_sede),db=Depends(get_db),identity=Depends(get_current_identity)):
 caja.bloquear(db,sede)
 anterior=db.execute(select(gastos).where(gastos.c.id==str(p.id))).mappings().first()
 if anterior:
  if anterior['sede']!=sede or any(anterior[k]!=getattr(p,k) for k in ('fecha','detalle','medio','monto_cop')):raise HTTPException(409,'El gasto ya existe con otros datos.')
  return {'registrado':True}
 if p.fecha!=caja.hoy():raise HTTPException(422,'Registra los gastos en el día actual.')
 caja.exigir_abierto(db,sede,p.fecha)
 r=caja.reporte(db,sede,p.fecha,p.fecha)
 if not r.get('apertura'):raise HTTPException(422,'Registra primero el saldo inicial.')
 if p.medio=='efectivo' and p.monto_cop>r['efectivo_final_cop']:raise HTTPException(422,'El gasto supera el efectivo disponible.')
 db.execute(insert(gastos).values(**p.model_dump(exclude={'id'}),id=str(p.id),sede=sede,por=identity.email));db.commit()
 return {'registrado':True}
@router.post('/cerrar',dependencies=[Depends(admin),Depends(require_write_access)])
def cerrar(p:Cierre,sede=Depends(require_sede),db=Depends(get_db),identity=Depends(get_current_identity)):
 caja.bloquear(db,sede)
 if p.fecha>caja.hoy():raise HTTPException(422,'No puedes cerrar un día futuro.')
 anterior=db.execute(select(cierres).where(cierres.c.sede==sede,cierres.c.fecha==p.fecha)).mappings().first()
 if anterior:return {'cerrado':True}
 r=caja.reporte(db,sede,p.fecha,p.fecha)
 if not r.get('apertura'):raise HTTPException(422,'Registra primero el saldo inicial.')
 db.execute(insert(cierres).values(sede=sede,fecha=p.fecha,datos=r,por=identity.email));db.commit()
 return {'cerrado':True}

class CorreoSede(BaseModel):
 model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
 email:str=Field(min_length=5,max_length=254,pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
 revision:int=Field(ge=0)
@router.get('/acceso',dependencies=[Depends(gerente)])
def ver_acceso(sede=Depends(require_sede),db=Depends(get_db)):
 r=db.execute(select(accesos).where(accesos.c.sede==sede)).mappings().first()
 from app.core.sedes import SEDES
 return {'email':r['email'] if r else SEDES[sede]['correo'] or '', 'revision':r['revision'] if r else 0}
@router.put('/acceso',dependencies=[Depends(gerente),Depends(require_write_access)])
def guardar_acceso(p:CorreoSede,sede=Depends(require_sede),db=Depends(get_db),identity=Depends(get_current_identity)):
 caja.bloquear(db,sede)
 r=db.execute(select(accesos).where(accesos.c.sede==sede).with_for_update()).mappings().first()
 if (r['revision'] if r else 0)!=p.revision:raise HTTPException(409,'El correo cambió. Actualiza la sede.')
 valores={'email':p.email.lower(),'revision':p.revision+1,'por':identity.email}
 if r:db.execute(update(accesos).where(accesos.c.sede==sede).values(**valores))
 else:db.execute(insert(accesos).values(sede=sede,**valores))
 db.commit()
 return {'guardado':True,'revision':p.revision+1}
