from uuid import uuid4
from sqlalchemy import select,insert,update
from fastapi import HTTPException
from app.db.registro_tables import inventario,inventario_movimientos,material_ingresos as ingresos,material_piezas as piezas,material_eventos as eventos

def evento(db,pieza,tipo,por,cantidad=0,datos=None,ident=None):
 db.execute(insert(eventos).values(id=ident or str(uuid4()),pieza_id=pieza,tipo=tipo,por=por,cantidad_cm=cantidad,datos=datos or {}))

def ingresar(db,p,por):
 datos=p.model_dump(mode='json');ident=str(p.id)
 previo=db.execute(select(ingresos).where(ingresos.c.id==ident)).mappings().first()
 if previo:
  if previo['datos']!=datos:raise HTTPException(409,'Este ingreso ya existe con otros datos.')
  return {'id':ident,'repetido':True}
 sku=p.sku
 if not db.execute(select(inventario.c.sku).where(inventario.c.sku==sku)).first():raise HTTPException(422,'Selecciona un material del catálogo.')
 db.execute(insert(ingresos).values(id=ident,datos=datos,creado_por=por))
 for caja in range(1,p.cantidad+1):
  for parte,ancho in enumerate(p.partes,1):
   pid=str(uuid4());largo=None if p.largo_m is None else int(p.largo_m*100)
   db.execute(insert(piezas).values(id=pid,ingreso_id=ident,sku=sku,caja=caja,parte=parte,ancho_mm=int(ancho*1000),inicial_cm=largo,saldo_cm=largo,estado='exhibido' if (parte in p.partes_exhibidas if p.partes_exhibidas is not None else p.abierto) else 'bodega',revision=1))
   evento(db,pid,'ingreso',por,largo or 0,{'ancho_mm':int(ancho*1000),'saldo_desconocido':largo is None})
 return {'id':ident}

def mover(db,ident,p,por):
 pieza=db.execute(select(piezas).where(piezas.c.id==str(ident)).with_for_update()).mappings().first()
 if not pieza:raise HTTPException(404,'No se encuentra esta pieza en la sede.')
 if pieza['revision']!=p.revision:raise HTTPException(409,'La pieza cambió. Actualiza antes de continuar.')
 cambios={'revision':pieza['revision']+1};datos={'motivo':p.motivo};cm=0
 if p.tipo=='exhibir':
  if pieza['estado']!='bodega':raise HTTPException(409,'Esta pieza ya salió de bodega.')
  cambios['estado']='exhibido'
 elif p.tipo=='consumo':
  if p.metros is None:raise HTTPException(422,'Indica los metros utilizados.')
  if pieza['estado']!='exhibido':raise HTTPException(409,'Primero pasa esta pieza a material en uso.')
  cm=-int(p.metros*100)
  if pieza['saldo_cm'] is not None:
   if pieza['saldo_cm']+cm<0:raise HTTPException(409,'No hay suficiente material en esta pieza.')
   cambios['saldo_cm']=pieza['saldo_cm']+cm
 else:
  if p.metros is None or not p.motivo.strip():raise HTTPException(422,'Indica el largo restante y el motivo de la corrección.')
  nuevo=int(p.metros*100);datos|={'saldo_anterior_cm':pieza['saldo_cm'],'saldo_nuevo_cm':nuevo}
  cambios['saldo_cm']=nuevo
  if pieza['inicial_cm'] is not None and pieza['saldo_cm'] is not None:cambios['inicial_cm']=pieza['inicial_cm']+nuevo-pieza['saldo_cm']
  cm=0 if pieza['saldo_cm'] is None else nuevo-pieza['saldo_cm']
 if p.tipo=='consumo':
  db.execute(insert(inventario_movimientos).values(sku=pieza['sku'],cantidad_cm=cm,motivo=f'Consumo de pieza {ident} · {p.motivo}'))
 db.execute(update(piezas).where(piezas.c.id==str(ident)).values(**cambios));evento(db,str(ident),p.tipo,por,cm,datos)
 return {'revision':cambios['revision']}

def cortar(db,pid,sku,cm,por,confirmacion,slot):
 p=db.execute(select(piezas).where(piezas.c.id==str(pid)).with_for_update()).mappings().first()
 if not p or p['sku']!=sku or p['estado']!='exhibido':raise ValueError('Selecciona la pieza en uso correspondiente al material.')
 if p['saldo_cm'] is not None and p['saldo_cm']<cm:raise ValueError('No hay suficiente material en la pieza seleccionada.')
 db.execute(update(piezas).where(piezas.c.id==p['id']).values(saldo_cm=None if p['saldo_cm'] is None else p['saldo_cm']-cm,revision=p['revision']+1))
 evento(db,p['id'],'consumo',por,-cm,{'confirmacion':confirmacion,'vidrio':slot})
