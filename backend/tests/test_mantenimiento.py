from unittest import TestCase
from uuid import uuid4
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_identity,require_write_access
from app.core.roles import CUENTA_PRUEBAS
from app.core.token_verifier import VerifiedIdentity
from app.api.v1.soporte import get_soporte_db
from app.api.v1.mantenimiento import autorizar
from app.db.mantenimiento_tables import metadata,gerencia_config
class MantenimientoTests(TestCase):
 def setUp(self):
  self.engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
  self.bind=self.engine.execution_options(schema_translate_map={'public':None});metadata.create_all(self.bind)
  from sqlalchemy import insert
  with Session(self.bind) as s:
   s.execute(insert(gerencia_config).values(id='blackpol_direccion',email=None,revision=1,updated_by='configuracion'));s.commit()
  self.email=CUENTA_PRUEBAS;self.verificada=True
  def db():
   with Session(self.bind) as s:yield s
  app.dependency_overrides[get_soporte_db]=db
  app.dependency_overrides[get_current_identity]=lambda:VerifiedIdentity(email=self.email,email_verified=self.verificada,subject='qa',role='authenticated')
  app.dependency_overrides[require_write_access]=lambda:None
  self.c=TestClient(app);self.url='/api/v1/mantenimiento/pendientes'
 def tearDown(self):self.c.close();app.dependency_overrides.clear();self.engine.dispose()
 def test_crud_historial_y_conflicto(self):
  p={'id':str(uuid4()),'titulo':'Pago de PPF','detalle':'Definir por sede','estado':'pendiente'}
  self.assertEqual(self.c.post(self.url,json=p).status_code,200)
  data={k:v for k,v in p.items() if k!='id'};data.update(revision=1,estado='resuelto')
  self.assertEqual(self.c.put(self.url+'/'+p['id'],json=data).status_code,200)
  self.assertEqual(self.c.put(self.url+'/'+p['id'],json=data).status_code,409)
  row=self.c.get(self.url).json()['pendientes'][0]
  self.assertEqual(row['revision'],2);self.assertEqual(len(row['historial']),2)
  self.assertEqual(row['historial'][0]['estado'],'pendiente');self.assertEqual(row['estado'],'resuelto')
 def test_solo_cuenta_privada_verificada(self):
  for email,verified in [('otra@example.test',True),(CUENTA_PRUEBAS,False)]:
   self.email=email;self.verificada=verified
   for method,path,data in [('get',self.url,None),('post',self.url,{}),('put',self.url+'/'+str(uuid4()),{}),('get','/api/v1/mantenimiento/gerencia',None),('put','/api/v1/mantenimiento/gerencia',{'email':'nuevo@example.com','motivo':'Motivo suficientemente largo','revision':1})]:
    r=getattr(self.c,method)(path,**({'json':data} if data is not None else {}));self.assertEqual(r.status_code,403)
 def test_todas_las_rutas_exigen_autorizacion_privada(self):
  routes=[r for r in app.routes if getattr(r,'path','').startswith('/api/v1/mantenimiento/')]
  self.assertEqual(len(routes),5)
  for r in routes:self.assertIn(autorizar,[d.call for d in r.dependant.dependencies])
 def test_gerencia_lee_y_cambia_con_historial(self):
  r=self.c.get('/api/v1/mantenimiento/gerencia');self.assertEqual(r.status_code,200)
  self.assertIsNone(r.json()['email']);self.assertFalse(r.json()['asignado']);self.assertEqual(r.json()['revision'],1)
  r=self.c.put('/api/v1/mantenimiento/gerencia',json={'email':'Gerente.Nueva@Example.com','motivo':'Cambio de responsable de Gerencia','revision':1})
  self.assertEqual(r.status_code,200);data=r.json()
  self.assertEqual(data['email'],'gerente.nueva@example.com');self.assertTrue(data['asignado']);self.assertEqual(data['revision'],2)
  self.assertEqual(len(data['historial']),1);h=data['historial'][0]
  self.assertIsNone(h['email_anterior']);self.assertEqual(h['email_nuevo'],'gerente.nueva@example.com')
  self.assertEqual(h['motivo'],'Cambio de responsable de Gerencia');self.assertEqual(h['actor'],CUENTA_PRUEBAS)
  r=self.c.put('/api/v1/mantenimiento/gerencia',json={'email':'otra@example.com','motivo':'Segundo cambio de responsable','revision':2})
  self.assertEqual(r.status_code,200);data=r.json()
  self.assertEqual(data['revision'],3);self.assertEqual(data['historial'][0]['email_anterior'],'gerente.nueva@example.com')
 def test_asignacion_inicial_sin_fila(self):
  from sqlalchemy import delete
  with Session(self.bind) as s:s.execute(delete(gerencia_config));s.commit()
  r=self.c.get('/api/v1/mantenimiento/gerencia');self.assertEqual(r.status_code,200)
  self.assertIsNone(r.json()['email']);self.assertEqual(r.json()['revision'],0)
  r=self.c.put('/api/v1/mantenimiento/gerencia',json={'email':'inicial@example.com','motivo':'Asignación inicial de Gerencia','revision':0})
  self.assertEqual(r.status_code,200);data=r.json()
  self.assertEqual(data['email'],'inicial@example.com');self.assertEqual(data['revision'],1)
  self.assertIsNone(data['historial'][0]['email_anterior'])
 def test_gerencia_rechaza_motivo_correo_y_revision(self):
  url='/api/v1/mantenimiento/gerencia'
  self.assertEqual(self.c.put(url,json={'email':'sin-arroba','motivo':'Motivo suficientemente largo','revision':1}).status_code,422)
  self.assertEqual(self.c.put(url,json={'email':'nuevo@example.com','motivo':'corto','revision':1}).status_code,422)
  self.assertEqual(self.c.put(url,json={'email':CUENTA_PRUEBAS,'motivo':'Correo reservado de mantenimiento','revision':1}).status_code,409)
  self.assertEqual(self.c.put(url,json={'email':'nuevo@example.com','motivo':'Motivo suficientemente largo','revision':9}).status_code,409)
  self.assertEqual(self.c.put(url,json={'email':'nuevo@example.com','motivo':'Motivo suficientemente largo','revision':1}).status_code,200)
  self.assertEqual(self.c.put(url,json={'email':'nuevo@example.com','motivo':'Mismo correo actual','revision':2}).status_code,409)
 def test_correo_reservado_no_concede_gerencia(self):
  from unittest.mock import patch
  from sqlalchemy import update
  from app.core.roles import correo_gerencia,roles_permitidos
  from app.core.config import Settings
  with Session(self.bind) as s:s.execute(update(gerencia_config).where(gerencia_config.c.id=='blackpol_direccion').values(email=CUENTA_PRUEBAS,revision=2));s.commit()
  ajustes=Settings(ADMIN_EMAILS='')
  with patch('app.db.session.engine',self.bind):
   self.assertEqual(correo_gerencia(),'')
   self.assertNotIn('gerencia',roles_permitidos('otra@example.com',ajustes))
   self.assertNotIn('gerencia',roles_permitidos('',ajustes))
   self.assertEqual(roles_permitidos(CUENTA_PRUEBAS,ajustes),['gerencia','propietario','administrador','instalador','call_center','mantenimiento'])
 def test_nuevo_correo_obtiene_gerencia_y_anterior_la_pierde(self):
  from unittest.mock import patch
  from sqlalchemy import update
  from app.core.roles import roles_permitidos
  from app.core.config import Settings
  with Session(self.bind) as s:s.execute(update(gerencia_config).where(gerencia_config.c.id=='blackpol_direccion').values(email='vieja@example.com',revision=2,updated_by=CUENTA_PRUEBAS));s.commit()
  ajustes=Settings(ADMIN_EMAILS='')
  with patch('app.db.session.engine',self.bind):
   self.assertEqual(roles_permitidos('vieja@example.com',ajustes),['gerencia'])
   with Session(self.bind) as s:s.execute(update(gerencia_config).where(gerencia_config.c.id=='blackpol_direccion').values(email='nueva@example.com',revision=3));s.commit()
   self.assertEqual(roles_permitidos('nueva@example.com',ajustes),['gerencia'])
   self.assertNotIn('gerencia',roles_permitidos('vieja@example.com',ajustes))
   self.assertNotIn('mantenimiento',roles_permitidos('nueva@example.com',ajustes))
