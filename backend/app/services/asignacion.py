"""Asignaciones tomadas de las fichas activas de la sede."""
from sqlalchemy import select, insert
from fastapi import HTTPException
from app.db.registro_tables import trabajadores, catalogo_instaladores
from app.db.gerencia_tables import equipo
from app.db.personal_tables import fichas
CAPACIDAD = {'parabrisas':'Panorámicos','luneta':'Panorámicos','laterales_delanteros':'Laterales','laterales_traseros':'Laterales','sunroof_simple':'Sunroof','sunroof_doble':'Sunroof'}
def disponibles(db,sede):
 rows=db.execute(select(trabajadores.c.id,equipo.c.nombre,fichas.c.datos).join(equipo,equipo.c.email==trabajadores.c.email).join(fichas,fichas.c.empleado_id==equipo.c.id).where(trabajadores.c.activo.is_(True),equipo.c.activo.is_(True),equipo.c.sede==sede,equipo.c.perfil.in_(['instalador','instalador_ppf']),fichas.c.estado=='activo').order_by(equipo.c.nombre)).mappings()
 return [{'id':r['id'],'label':r['nombre'],'vidrios':[v for v,c in CAPACIDAD.items() if c in (r['datos'] or {}).get('capacidades',[])]} for r in rows]
def validar(db,sede,detalles,persistir=False):
 if not detalles:return {}
 if persistir:db.execute(select(trabajadores.c.id).where(trabajadores.c.id.in_([d.instalador_id for d in detalles])).with_for_update()).all()
 personas={p['id']:p for p in disponibles(db,sede)}
 for d in detalles:
  p=personas.get(d.instalador_id)
  if not p or d.vidrio_id not in p['vidrios']:raise HTTPException(422,'Selecciona un instalador activo de esta sede con capacidad para ese vidrio. Actualiza los instaladores si acabas de modificar la ficha.')
 if persistir:
  for ident in {d.instalador_id for d in detalles}:
   if not db.scalar(select(catalogo_instaladores.c.id).where(catalogo_instaladores.c.id==ident)):
    db.execute(insert(catalogo_instaladores).values(id=ident,label=personas[ident]['label']))
 return {i:p['label'] for i,p in personas.items()}
