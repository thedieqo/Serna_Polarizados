from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4
from datetime import date
from types import SimpleNamespace
from sqlalchemy import create_engine, insert, select, func
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient
from fastapi import HTTPException
from app.main import app
from app.db.agenda_tables import metadata, agentes, citas
from app.api.v1.agenda import Nueva, Cambio, crear, cambiar, listar, crear_agente, Agente
from app.core.auth import get_current_identity, require_write_access, call_center_aprobado, acceso_sede
from app.core.config import Settings, get_settings
from app.core.roles import CUENTA_PRUEBAS
from app.core.token_verifier import VerifiedIdentity
from app.api.v1.soporte import get_soporte_db
class AgendaTests(TestCase):
 def setUp(self):
  self.engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool).execution_options(schema_translate_map={'public':None})
  metadata.create_all(self.engine);self.db=Session(self.engine)
  self.db.execute(insert(agentes),[dict(id='prueba-1',nombre='Asesor Uno',email=None,activo=True),dict(id='real',nombre='Asesor Real',email='cc@example.com',activo=True)]);self.db.commit()
  self.identity=VerifiedIdentity(email=CUENTA_PRUEBAS,email_verified=True,subject='test',role='authenticated')
  self.payload=Nueva(id=uuid4(),agente_id='prueba-1',fecha='2026-12-03T10:00:00-05:00',datos=dict(nombre='Cliente Prueba',telefono='3001234567',servicio='PPF',vehiculo='Nissan Versa'))
 def tearDown(self):
  app.dependency_overrides.clear();self.db.close();self.engine.dispose()
 def test_idempotencia_y_sede(self):
  for _ in range(2):crear(self.payload,'el-carmen',self.identity,self.db)
  self.assertEqual(self.db.scalar(select(func.count()).select_from(citas)),1)
  self.assertEqual(listar(date(2026,12,3),date(2026,12,3),'cali',0,self.db)['citas'],[])
  self.assertEqual(listar(date(2026,12,3),date(2026,12,3),'el-carmen',0,self.db)['resumen'][0]['cantidad'],1)
  with self.assertRaises(HTTPException):crear(self.payload.model_copy(update={'agente_id':'real'}),'el-carmen',self.identity,self.db)
 def test_asesor_no_suplanta_otro(self):
  real=SimpleNamespace(email='cc@example.com')
  with self.assertRaises(HTTPException):crear(self.payload,'el-carmen',real,self.db)
  crear(self.payload.model_copy(update={'agente_id':'real'}),'el-carmen',real,self.db)
  with patch('app.db.session.engine',self.engine):
   self.assertTrue(call_center_aprobado(real.email));self.assertFalse(call_center_aprobado('nadie@example.com'))
   self.assertFalse(acceso_sede(real.email,'call_center','cali',Settings()))
 def test_reprogramacion_trazabilidad_conflicto(self):
  crear(self.payload,'el-carmen',self.identity,self.db)
  cambio=Cambio(version=1,estado='agendada',fecha='2026-12-04T11:00:00-05:00')
  for sede,rol in [('cali','call_center')]:
   with self.assertRaises(HTTPException):cambiar(self.payload.id,cambio,sede,self.identity,rol,self.db)
  cambiar(self.payload.id,cambio,'el-carmen',self.identity,'call_center',self.db)
  with self.assertRaises(HTTPException):cambiar(self.payload.id,cambio,'el-carmen',self.identity,'call_center',self.db)
  row=self.db.execute(select(citas)).mappings().one();self.assertEqual(row['agente_id'],'prueba-1');self.assertEqual(len(row['historial']),2)
  cambiar(self.payload.id,Cambio(version=2,estado='llego'),'el-carmen',self.identity,'administrador',self.db)
  self.assertEqual(listar(date(2026,12,4),date(2026,12,4),'el-carmen',0,self.db)['resumen'][0]['estado'],'llego')
 def test_correo_unico(self):
  crear_agente(Agente(nombre='Nuevo Asesor',email='Nuevo@Example.com'),self.db)
  with self.assertRaises(HTTPException):crear_agente(Agente(nombre='Duplicado',email='nuevo@example.com'),self.db)
 def test_http_permisos(self):
  app.dependency_overrides[get_current_identity]=lambda:self.identity
  app.dependency_overrides[get_settings]=lambda:Settings(ADMIN_EMAILS=CUENTA_PRUEBAS)
  app.dependency_overrides[get_soporte_db]=lambda:self.db
  app.dependency_overrides[require_write_access]=lambda:None
  with TestClient(app) as client:
   for rol in ['instalador','propietario']:
    h={'X-Rol':rol,'X-Sede':'el-carmen'}
    self.assertEqual(client.post('/api/v1/agenda',headers=h,json=self.payload.model_dump(mode='json')).status_code,403)
    self.assertEqual(client.post('/api/v1/agenda/agentes',headers=h,json={'nombre':'Otro Asesor','email':'otro@example.com'}).status_code,403)
   h={'X-Rol':'call_center','X-Sede':'el-carmen'}
   self.assertEqual(client.post('/api/v1/agenda',headers=h,json=self.payload.model_dump(mode='json')).status_code,200)
   self.assertEqual(client.post('/api/v1/agenda/agentes',headers=h,json={'nombre':'Otro Asesor','email':'otro@example.com'}).status_code,403)
   self.assertEqual(client.get('/api/v1/clientes/',headers=h).status_code,403)
 def test_admin_registra_presencial_sin_crear_perfil_callcenter(self):
  p=self.payload.model_copy(update={'agente_id':None})
  crear(p,'el-carmen',self.identity,self.db,'administrador')
  row=self.db.execute(select(citas)).mappings().one()
  self.assertTrue(row['agente_id'].startswith('admin:'))
  self.assertEqual(self.db.scalar(select(func.count()).select_from(agentes)),2)
  self.assertEqual(listar(date(2026,12,3),date(2026,12,3),'el-carmen',0,self.db)['citas'][0]['asesor'],'Administración de sede')
 def test_quince_minutos_cambios_sede_y_contacto_compartido(self):
  from datetime import timedelta
  crear(self.payload,'el-carmen',self.identity,self.db)
  for minutos in [-14,0,14]:
   with self.assertRaises(HTTPException):crear(self.payload.model_copy(update={'id':uuid4(),'fecha':self.payload.fecha+timedelta(minutes=minutos)}),'el-carmen',self.identity,self.db)
  crear(self.payload.model_copy(update={'id':uuid4(),'fecha':self.payload.fecha+timedelta(minutes=15)}),'el-carmen',self.identity,self.db)
  cambiar(self.payload.id,Cambio(version=1,estado='agendada',contacto='enviado'),'el-carmen',self.identity,'call_center',self.db)
  row=self.db.execute(select(citas).where(citas.c.id==str(self.payload.id))).mappings().one()
  self.assertEqual(row['estado'],'agendada');self.assertEqual(row['historial'][-1]['contacto'],'enviado')
  cambiar(self.payload.id,Cambio(version=2,estado='agendada',sede_destino='cali'),'el-carmen',self.identity,'call_center',self.db,Settings())
  self.assertEqual(listar(date(2026,12,3),date(2026,12,3),'cali',0,self.db)['citas'][0]['agente_id'],'prueba-1')
 def test_datos_minimos_y_opcionales(self):
  from app.api.v1.agenda import Datos
  from pydantic import ValidationError
  Datos(nombre='Cliente',telefono='3001234567',vehiculo='Vehículo nuevo')
  for extra in [{'email':'incorrecto'},{'documento':'1.234'},{'vehiculo':''}]:
   with self.assertRaises(ValidationError):Datos(**(dict(nombre='Cliente',telefono='3001234567',vehiculo='Nuevo')|extra))

 def test_equipo_global_por_creacion_y_acceso(self):
  from datetime import datetime, timezone
  from sqlalchemy import update
  from app.api.v1.agenda import estadisticas_equipo
  crear(self.payload,'el-carmen',self.identity,self.db)
  self.db.execute(update(citas).values(created_at=datetime(2026,11,30,23,0,tzinfo=timezone.utc)));self.db.commit()
  self.assertEqual(sum(a['total'] for a in estadisticas_equipo(date(2026,12,1),date(2026,12,31),self.db,'gerencia')['asesores']),0)
  self.db.execute(update(citas).values(created_at=datetime(2026,12,2,12,0,tzinfo=timezone.utc),sede='cali'));self.db.commit()
  resultado=estadisticas_equipo(date(2026,12,1),date(2026,12,31),self.db,'gerencia')['asesores']
  self.assertEqual(next(a for a in resultado if a['id']=='prueba-1')['total'],1)
  self.assertEqual(next(a for a in resultado if a['id']=='real')['total'],0)
  with self.assertRaises(HTTPException):estadisticas_equipo(date(2026,12,1),date(2026,12,31),self.db,'call_center')
