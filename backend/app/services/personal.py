"""Sincroniza el acceso autorizado por Gerencia desde la ficha activa."""
from uuid import uuid4
from sqlalchemy import MetaData,select,insert,update
from app.core.sedes import SEDES
from app.db.registro_tables import trabajadores,trabajador_auditoria

def sincronizar_instalador(db,persona,sede,activo,actor):
 # El llamador valida la aprobación de Gerencia y el estado de la ficha.
 if activo and sede not in SEDES:raise ValueError("La sede no tiene configuración operativa.")
 tablas=[]
 for clave,config in SEDES.items():
  meta=MetaData();t=trabajadores.to_metadata(meta,schema=config['schema'])
  audit=trabajador_auditoria.to_metadata(meta,schema=config['schema'])
  r=db.execute(select(t).where(t.c.email==persona['email']).with_for_update()).mappings().first()
  tablas.append((clave,t,audit,r))
 for clave,t,audit,r in tablas:
  activar=activo and clave==sede and persona['perfil'] in ('instalador','instalador_ppf')
  if r:
   if r['activo']==activar and (not activar or r['nombre']==persona['nombre']):continue
   db.execute(update(t).where(t.c.id==r['id']).values(activo=activar,nombre=persona['nombre'] if activar else r['nombre'],aprobado_por=actor))
   db.execute(insert(audit).values(trabajador_id=r['id'],actor=actor,accion='personal_activado' if activar else 'personal_desactivado'))
  elif activar:
   ident=str(uuid4());db.execute(insert(t).values(id=ident,nombre=persona['nombre'],email=persona['email'],activo=True,aprobado_por=actor))
   db.execute(insert(audit).values(trabajador_id=ident,actor=actor,accion='personal_autorizado'))


def cambiar_correo_instalador(db,anterior,nuevo,actor):
 from fastapi import HTTPException
 tablas=[]
 for config in SEDES.values():
  meta=MetaData();t=trabajadores.to_metadata(meta,schema=config['schema'])
  audit=trabajador_auditoria.to_metadata(meta,schema=config['schema'])
  filas=db.execute(select(t).where(t.c.email.in_([anterior,nuevo])).with_for_update()).mappings().all()
  if any(r['email']==nuevo for r in filas):
   raise HTTPException(409,'El nuevo correo ya pertenece a una cuenta de instalador.')
  tablas.extend((t,audit,r) for r in filas if r['email']==anterior)
 # Keep worker IDs, assignments and previous work; do not create new permissions.
 for t,audit,r in tablas:
  db.execute(update(t).where(t.c.id==r['id']).values(email=nuevo))
  db.execute(insert(audit).values(trabajador_id=r['id'],actor=actor,accion='correo_actualizado'))
