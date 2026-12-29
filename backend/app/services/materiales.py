from uuid import uuid4
from sqlalchemy import select,insert,update,or_
from fastapi import HTTPException
from app.db.registro_tables import inventario,inventario_movimientos,material_ingresos as ingresos,material_piezas as piezas,material_eventos as eventos
from app.core.catalogs import label_for

def normalizar_sku(sku):
 return sku.strip().lower() if isinstance(sku,str) and sku.strip() else None

def evento(db,pieza,tipo,por,cantidad=0,datos=None,ident=None):
 db.execute(insert(eventos).values(id=ident or str(uuid4()),pieza_id=pieza,tipo=tipo,por=por,cantidad_cm=cantidad,datos=datos or {}))

def ingresar(db,p,por):
 datos=p.model_dump(mode='json');ident=str(p.id)
 previo=db.execute(select(ingresos).where(ingresos.c.id==ident)).mappings().first()
 if previo:
  if {'marca':None,'referencia_caja':None,**previo['datos']}!=datos:raise HTTPException(409,'Este ingreso ya existe con otros datos.')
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

def piezas_exhibidas(db,sku=None):
 q=select(piezas,ingresos.c.datos,inventario.c.tecnologia_id,inventario.c.opacidad_id,inventario.c.material).select_from(piezas).outerjoin(ingresos,ingresos.c.id==piezas.c.ingreso_id).join(inventario,inventario.c.sku==piezas.c.sku).where(piezas.c.estado.in_(['exhibido','exhibida']),or_(piezas.c.saldo_cm.is_(None),piezas.c.saldo_cm>0)).order_by(piezas.c.sku,piezas.c.caja,piezas.c.parte)
 if sku:q=q.where(piezas.c.sku==sku)
 filas=[]
 for r in db.execute(q).mappings():
  datos=r['datos'] or {}
  ref=' · '.join(filter(None,[datos.get('marca'),datos.get('referencia_caja')]))
  ancho=r['ancho_mm']/1000
  saldo='Saldo desconocido' if r['saldo_cm'] is None else f"{r['saldo_cm']/100:g} m disponibles"
  try: tecnologia=label_for('tecnologias',r['tecnologia_id'])
  except Exception: tecnologia=r['tecnologia_id']
  if r['material']=='pelicula_seguridad':
   tecnologia='Seguridad HD' if r['tecnologia_id']=='high_definition_premium' else 'Seguridad · '+tecnologia
  filas.append({'id':r['id'],'sku':r['sku'],'caja':r['caja'],'parte':r['parte'],'ancho_mm':r['ancho_mm'],'saldo_cm':r['saldo_cm'],'estado':r['estado'],'tecnologia_id':r['tecnologia_id'],'opacidad_id':r['opacidad_id'],'material':r['material'],'etiqueta':(ref+" · " if ref else "")+f"Caja {r['caja']} · Parte {r['parte']} · {ancho:g} m ancho · {saldo} · {tecnologia} {r['opacidad_id']}%"})
 return filas

def validar_pieza_exhibida(db,pieza_id,sku,cm,bloquear=False):
 q=select(piezas,inventario.c.tecnologia_id,inventario.c.opacidad_id,inventario.c.material).join(inventario,inventario.c.sku==piezas.c.sku).where(piezas.c.id==str(pieza_id))
 if bloquear:q=q.with_for_update()
 p=db.execute(q).mappings().first()
 if not p or p['sku']!=sku:raise ValueError('Selecciona una pieza exhibida de la sede para este material.')
 if p['estado'] not in ('exhibido','exhibida'):raise ValueError('La pieza seleccionada no está exhibida en esta sede.')
 if p['saldo_cm'] is not None and p['saldo_cm']<=0:raise ValueError('La pieza seleccionada no tiene material disponible.')
 if p['saldo_cm'] is not None and p['saldo_cm']<cm:raise ValueError('No hay suficiente material en la pieza seleccionada.')
 return p

def cortar(db,pid,sku,cm,por,confirmacion,slot):
 p=validar_pieza_exhibida(db,pid,sku,cm,bloquear=True)
 db.execute(update(piezas).where(piezas.c.id==p['id']).values(saldo_cm=None if p['saldo_cm'] is None else p['saldo_cm']-cm,revision=p['revision']+1))
 saldo=db.execute(select(inventario.c.disponible_cm).where(inventario.c.sku==sku).with_for_update()).scalar_one_or_none()
 if saldo is not None:
  if saldo < cm:
   raise ValueError('Inventario insuficiente para este vidrio')
  db.execute(update(inventario).where(inventario.c.sku==sku).values(disponible_cm=saldo-cm))
 db.execute(insert(inventario_movimientos).values(sku=sku, cantidad_cm=-cm, motivo=f'Corte real instalación {slot}'))
 evento(db,p['id'],'consumo',por,-cm,{'confirmacion':confirmacion,'vidrio':slot})
