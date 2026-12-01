from unittest import TestCase
from uuid import uuid4
from pydantic import ValidationError
from sqlalchemy import create_engine,select,insert,func
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.db.recepcion_tables import recepciones,metadata as recepcion_metadata
from app.db.registro_tables import metadata,instalaciones
from app.api.v1.recepcion import Recepcion,recibir,pendientes
from app.schemas.registro_instalacion import RegistroInstalacionCreate
from app.services.registro_instalacion import guardar_registro,RegistroConflictError
from test_registro_persistence import _payload,_seed_catalogos
class RecepcionTests(TestCase):
 def setUp(self):
  self.engine=create_engine('sqlite://').execution_options(schema_translate_map={'public':None})
  metadata.create_all(self.engine);recepcion_metadata.create_all(self.engine)
  self.db=Session(self.engine);_seed_catalogos(self.db)
  self.datos=dict(id=str(uuid4()),sede='el-carmen',nombre='Cliente Prueba',tipo_documento='Cédula',documento='123456789',email='prueba@example.com',vehiculo='Nissan Versa',placa='VGP76G',productos=['Polarizado Ultra Hd'],total_cop=300000,medios=['efectivo','transferencia'])
 def tearDown(self):self.db.close();self.engine.dispose()
 def test_validacion_publica(self):
  for campo,valor in [('email','mal'),('placa','AB 123'),('documento','1.234'),('total_cop','300000'),('productos',['inventado']),('sede','otra')]:
   with self.assertRaises(ValidationError):Recepcion(**(self.datos|{campo:valor}))
 def test_idempotencia_privacidad_y_sede(self):
  for _ in range(2):self.assertEqual(recibir(Recepcion(**self.datos),self.db),{'recibido':True})
  self.assertEqual(self.db.scalar(select(func.count()).select_from(recepciones)),1)
  self.assertEqual(pendientes('otra',0,self.db)['registros'],[])
  with self.assertRaises(HTTPException):recibir(Recepcion(**(self.datos|{'nombre':'Otro Nombre'})),self.db)
 def payload(self):
  p=_payload();p.update(recepcion_id=self.datos['id'],total_acordado_cop=320000,fecha='2026-12-01T10:30:00-05:00',pagos=[{'medio':'efectivo','monto_cop':120000},{'medio':'tarjeta_debito','monto_cop':200000}]);p['cliente'].update(nombre=self.datos['nombre'],documento=self.datos['documento'],email=self.datos['email']);p['vehiculo'].update(placa=self.datos['placa'],marca=self.datos['vehiculo']);return RegistroInstalacionCreate(**p)
 def test_conversion_atomica_conserva_original_y_cobro_real(self):
  recibir(Recepcion(**self.datos),self.db);p=self.payload()
  result=guardar_registro(self.db,p,sede='el-carmen')
  self.assertEqual(result.desglose.cobro['comision_admin_cop'],6400)
  self.assertEqual(result.desglose.cobro['pagado_cop'],320000)
  row=self.db.execute(select(instalaciones)).mappings().one()
  self.assertEqual(row['desglose_precios']['recepcion_cliente']['total_cop'],300000)
  self.assertEqual(pendientes('el-carmen',0,self.db)['registros'],[])
  with self.assertRaises(RegistroConflictError):guardar_registro(self.db,p,sede='el-carmen')
  self.assertEqual(self.db.scalar(select(func.count()).select_from(instalaciones)),1)
 def test_no_alterar_identidad_ni_usar_otra_sede(self):
  recibir(Recepcion(**self.datos),self.db);p=self.payload()
  with self.assertRaises(RegistroConflictError):guardar_registro(self.db,p,sede='otra')
  p.cliente.nombre='Cambiado'
  with self.assertRaises(RegistroConflictError):guardar_registro(self.db,p,sede='el-carmen')
  self.assertEqual(self.db.scalar(select(func.count()).select_from(instalaciones)),0)

 def test_servicio_no_configurado_no_se_guarda_como_polarizado(self):
  self.datos['productos']=['PPF'];recibir(Recepcion(**self.datos),self.db)
  with self.assertRaises(RegistroConflictError):guardar_registro(self.db,self.payload(),sede='el-carmen')
  self.assertEqual(self.db.scalar(select(func.count()).select_from(instalaciones)),0)
