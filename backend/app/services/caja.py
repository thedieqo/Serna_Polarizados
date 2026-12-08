from datetime import datetime,time,timedelta
from zoneinfo import ZoneInfo
from collections import defaultdict
from sqlalchemy import select,text
from fastapi import HTTPException
from app.db.caja_tables import config,gastos,cierres
from app.db.registro_tables import instalaciones
BOGOTA=ZoneInfo('America/Bogota')
def hoy():return datetime.now(BOGOTA).date()
def bloquear(db,sede):
 if db.bind.dialect.name=='postgresql':db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:clave))'),{'clave':'caja:'+sede})
def exigir_abierto(db,sede,fecha):
 bloquear(db,sede)
 if db.execute(select(cierres.c.fecha).where(cierres.c.sede==sede,cierres.c.fecha==fecha)).first():raise HTTPException(409,'La caja de este día ya está cerrada.')
def movimientos(db):
 """Distribuye cobros iniciales y abonos por su fecha, sin contar dos veces."""
 for r in db.execute(select(instalaciones.c.fecha,instalaciones.c.desglose_precios,instalaciones.c.precio_total_cop).where(instalaciones.c.estado!='anulado')).mappings():
  d=r['desglose_precios'] or {}
  if d.get('orden_garantia'):continue
  fecha=r['fecha'];fecha=fecha.replace(tzinfo=BOGOTA) if fecha.tzinfo is None else fecha
  fecha=fecha.astimezone(BOGOTA).date()
  inicial=defaultdict(int)
  for p in d.get('cobro',{}).get('pagos',[]):inicial[p['medio']]+=p['monto_cop']
  for abono in d.get('historial_pagos',[]):
   dia=datetime.fromisoformat(abono['fecha']).astimezone(BOGOTA).date()
   for p in abono['pagos']:
    inicial[p['medio']]-=p['monto_cop']
    yield dia,p['medio'],p['monto_cop'],0
  for medio,monto in inicial.items():
   if monto:yield fecha,medio,monto,0
  yield fecha,None,0,r['precio_total_cop'] or 0
def reporte(db,sede,desde,hasta):
 c=db.execute(select(config).where(config.c.sede==sede)).mappings().first()
 if not c:return {'apertura':None}
 if hasta<desde or hasta<c['fecha']:raise HTTPException(422,'Selecciona un periodo desde la apertura de caja.')
 desde=max(desde,c['fecha'])
 entradas=defaultdict(int);previo=c['efectivo_cop'];ventas=0
 for dia,medio,monto,venta in movimientos(db):
  if c['fecha']<=dia<desde and medio=='efectivo':previo+=monto
  if desde<=dia<=hasta:
   ventas+=venta
   if medio:entradas[medio]+=monto
 salidas=defaultdict(int);detalle=[]
 for g in db.execute(select(gastos).where(gastos.c.sede==sede,gastos.c.fecha>=c['fecha'],gastos.c.fecha<=hasta).order_by(gastos.c.fecha,gastos.c.created_at)).mappings():
  if g['fecha']<desde:
   if g['medio']=='efectivo':previo-=g['monto_cop']
  else:
   salidas[g['medio']]+=g['monto_cop'];detalle.append(dict(g)|{'fecha':g['fecha'].isoformat(),'created_at':g['created_at'].isoformat()})
 return {'apertura':{'fecha':c['fecha'].isoformat(),'efectivo_cop':c['efectivo_cop'],'por':c['por'],'revisado_por':c['revisado_por']},'desde':desde.isoformat(),'hasta':hasta.isoformat(),'efectivo_inicial_cop':previo,'entradas':dict(entradas),'ventas_cop':ventas,'gastos':detalle,'salidas':dict(salidas),'gastos_cop':sum(salidas.values()),'ingresos_cop':sum(entradas.values()),'neto_cop':sum(entradas.values())-sum(salidas.values()),'efectivo_final_cop':previo+entradas['efectivo']-salidas['efectivo']}
