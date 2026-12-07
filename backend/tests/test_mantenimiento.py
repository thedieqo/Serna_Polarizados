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
from app.db.mantenimiento_tables import metadata
class MantenimientoTests(TestCase):
 def setUp(self):
  self.engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
  self.bind=self.engine.execution_options(schema_translate_map={'public':None});metadata.create_all(self.bind)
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
   for method,path,data in [('get',self.url,None),('post',self.url,{}),('put',self.url+'/'+str(uuid4()),{})]:
    r=getattr(self.c,method)(path,**({'json':data} if data is not None else {}));self.assertEqual(r.status_code,403)
 def test_todas_las_rutas_exigen_autorizacion_privada(self):
  routes=[r for r in app.routes if getattr(r,'path','').startswith('/api/v1/mantenimiento/')]
  self.assertEqual(len(routes),3)
  for r in routes:self.assertIn(autorizar,[d.call for d in r.dependant.dependencies])
