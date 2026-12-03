from unittest import TestCase
from unittest.mock import patch
from datetime import datetime,timezone,timedelta
from sqlalchemy import create_engine,insert,select,update,func
from sqlalchemy.orm import Session
from pydantic import ValidationError
from fastapi import HTTPException
from app.db.agenda_tables import metadata,citas
from app.db.agenda_push_tables import metadata as pm,config,suscripciones,envios
from app.api.v1.agenda_push import despachar,procesar,Suscripcion
from app.core.config import Settings
class AvisosTests(TestCase):
 def setUp(self):
  self.engine=create_engine('sqlite://').execution_options(schema_translate_map={'public':None})
  metadata.create_all(self.engine);pm.create_all(self.engine);self.db=Session(self.engine)
  self.now=datetime(2026,12,3,10,tzinfo=timezone.utc)
  self.db.execute(insert(config).values(id='principal',datos={'privada':'test','cron_token':'test'}))
  self.db.execute(insert(suscripciones).values(id='s',email='qa@example.com',rol='call_center',sede='el-carmen',datos={}))
  self.db.execute(insert(citas).values(id='c',sede='el-carmen',agente_id='a',datos={},fecha=self.now+timedelta(minutes=59),estado='agendada',historial=[]));self.db.commit()
 def tearDown(self):self.db.close();self.engine.dispose()
 def test_recordatorio_una_vez_sin_cliente_en_notificacion(self):
  enviados=[]
  with patch('app.api.v1.agenda_push.acceso_sede',return_value=True):
   for _ in range(2):despachar(self.db,Settings(),self.now,lambda **kw:enviados.append(kw))
  self.assertEqual(len(enviados),1);self.assertNotIn('telefono',enviados[0]['data'])
  self.assertEqual(self.db.scalar(select(func.count()).select_from(envios)),1)
 def test_no_avisa_confirmadas_fuera_de_hora_o_sin_permiso(self):
  for estado,fecha,permiso in [('confirmada',self.now+timedelta(minutes=59),True),('agendada',self.now+timedelta(minutes=61),True),('agendada',self.now-timedelta(minutes=1),True),('agendada',self.now+timedelta(minutes=59),False)]:
   self.db.execute(update(citas).values(estado=estado,fecha=fecha));self.db.commit()
   with patch('app.api.v1.agenda_push.acceso_sede',return_value=permiso):
    self.assertEqual(despachar(self.db,Settings(),self.now,lambda **kw:self.fail('No debe enviar')),0)
 def test_scheduler_secreto_y_destinos_controlados(self):
  for token in [None,'Bearer incorrecto']:
   with self.assertRaises(HTTPException):procesar(token,self.db,Settings())
  for endpoint in ['http://fcm.googleapis.com/a','https://localhost/a','https://fcm.googleapis.com.evil.test/a','https://127.0.0.1/a']:
   with self.assertRaises(ValidationError):Suscripcion(endpoint=endpoint,keys={})
