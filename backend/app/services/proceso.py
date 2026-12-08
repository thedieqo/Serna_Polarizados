"""Estado operativo: el pago y la orden son condiciones independientes."""
from sqlalchemy import select
from app.db.registro_tables import vidrios_realizados
from app.services.trabajo import opciones

def pendientes_orden(db, venta):
 d=venta['desglose_precios'] or {}
 if d.get('ejecucion_version')!=1:return ['Orden de servicio sin confirmar']
 hechos=set(db.execute(select(vidrios_realizados.c.slot).where(vidrios_realizados.c.instalacion_id==venta['id'])).scalars())
 if d.get('orden_servicio'):
  return ['Orden abierta: falta definir su alcance']
 pendientes=[v['vidrio'] for v in opciones(d) if not v['opcional'] and v['slot'] not in hechos]
 pendientes += [x['producto'] for x in d.get('servicios_adicionales',[]) if x.get('estado')!='finalizado']
 if not d.get('orden_garantia') and not d.get('plan_vidrios') and not d.get('servicios_adicionales'):pendientes.append('Orden de servicio sin definir')
 return pendientes
