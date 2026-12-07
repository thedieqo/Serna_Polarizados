from unittest import TestCase
from unittest.mock import patch
from sqlalchemy import create_engine,MetaData,insert,select,text
from sqlalchemy.orm import Session
from app.db.registro_tables import trabajadores,trabajador_auditoria
from app.services.personal import sincronizar_instalador

class AsignacionTests(TestCase):
 def test_activacion_crea_acceso_traslado_preserva_ids_y_desactivacion_revoca(self):
  engine=create_engine('sqlite://')
  with engine.connect() as c:
   c.execute(text("ATTACH DATABASE ':memory:' AS origen"));c.execute(text("ATTACH DATABASE ':memory:' AS destino"))
   tablas={}
   for schema in ('origen','destino'):
    meta=MetaData();t=trabajadores.to_metadata(meta,schema=schema);audit=trabajador_auditoria.to_metadata(meta,schema=schema);meta.create_all(c);tablas[schema]=t
   c.commit()
   with Session(c) as db,patch('app.services.personal.SEDES',{'a':{'schema':'origen'},'b':{'schema':'destino'}}):
    p={'nombre':'Trabajador QA','email':'qa@example.test','perfil':'instalador'}
    sincronizar_instalador(db,p,'b',False,'gerencia@example.test')
    self.assertEqual(list(db.execute(select(tablas['destino']))),[])
    sincronizar_instalador(db,p|{'perfil':'administrador'},'b',True,'gerencia@example.test')
    self.assertEqual(list(db.execute(select(tablas['destino']))),[])
    sincronizar_instalador(db,p,'b',True,'gerencia@example.test')
    self.assertTrue(db.execute(select(tablas['destino'].c.activo)).scalar_one())
    ident=db.execute(select(tablas['destino'].c.id)).scalar_one()
    sincronizar_instalador(db,p,'b',True,'gerencia@example.test')
    self.assertEqual(db.execute(select(tablas['destino'].c.id)).scalar_one(),ident)
    db.execute(insert(tablas['origen']).values(id='original',nombre=p['nombre'],email=p['email'],activo=True,aprobado_por='gerencia'))
    sincronizar_instalador(db,p,'b',True,'gerencia@example.test')
    viejo=db.execute(select(tablas['origen'])).mappings().one();nuevo=db.execute(select(tablas['destino'])).mappings().one()
    self.assertEqual(viejo['id'],'original');self.assertFalse(viejo['activo']);self.assertTrue(nuevo['activo'])
    sincronizar_instalador(db,p,'a',True,'gerencia@example.test')
    self.assertEqual(db.execute(select(tablas['origen'])).mappings().one()['id'],'original')
    self.assertFalse(db.execute(select(tablas['destino'])).mappings().one()['activo'])
    sincronizar_instalador(db,p,'a',False,'gerencia@example.test')
    self.assertFalse(db.execute(select(tablas['origen'])).mappings().one()['activo'])
  engine.dispose()

class CambioCorreoTests(TestCase):
 def test_preserva_identidad_y_acceso_sin_crear_cuentas(self):
  from app.services.personal import cambiar_correo_instalador
  from fastapi import HTTPException
  engine=create_engine('sqlite://')
  with engine.connect() as c:
   c.execute(text("ATTACH DATABASE ':memory:' AS sede"))
   meta=MetaData();t=trabajadores.to_metadata(meta,schema='sede');audit=trabajador_auditoria.to_metadata(meta,schema='sede');meta.create_all(c);c.commit()
   with Session(c) as db,patch('app.services.personal.SEDES',{'a':{'schema':'sede'}}):
    db.execute(insert(t).values(id='original',nombre='Instalador',email='antes@example.test',activo=True,aprobado_por='gerencia'))
    cambiar_correo_instalador(db,'antes@example.test','nuevo@example.test','gerencia')
    row=db.execute(select(t)).mappings().one()
    self.assertEqual(row['id'],'original');self.assertTrue(row['activo']);self.assertEqual(row['email'],'nuevo@example.test')
    self.assertEqual(db.execute(select(audit.c.accion)).scalar_one(),'correo_actualizado')
    cambiar_correo_instalador(db,'sin-cuenta@example.test','otro@example.test','gerencia')
    self.assertEqual(len(db.execute(select(t)).all()),1)
    with self.assertRaises(HTTPException):cambiar_correo_instalador(db,'otro@example.test','nuevo@example.test','gerencia')
  engine.dispose()
