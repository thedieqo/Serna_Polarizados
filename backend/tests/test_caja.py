from unittest import TestCase
from unittest.mock import patch
from datetime import date,datetime,timezone
from types import SimpleNamespace
from uuid import uuid4
from sqlalchemy import create_engine,insert,select
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.db.registro_tables import metadata
from app.db.caja_tables import config,gastos,cierres
from app.services.caja import reporte
from app.api.v1.caja import gastar,Gasto,cerrar,Cierre
class CajaTests(TestCase):
 def setUp(self):
  self.engine=create_engine('sqlite://');metadata.create_all(self.engine);self.db=Session(self.engine)
  self.dia=date(2026,12,8)
  self.db.execute(insert(config).values(sede='el-carmen',fecha=date(2026,12,1),efectivo_cop=5000000,por='admin'))
  self.db.commit()
 def tearDown(self):self.db.close();self.engine.dispose()
 def test_arrastre_y_gastos_por_medio(self):
  self.db.execute(insert(gastos).values(id='a',sede='el-carmen',fecha=self.dia,detalle='Escoba',medio='efectivo',monto_cop=50000,por='admin'))
  self.db.execute(insert(gastos).values(id='b',sede='el-carmen',fecha=self.dia,detalle='Servicio',medio='transferencia',monto_cop=100000,por='admin'))
  with patch('app.services.caja.movimientos',return_value=iter([(date(2026,12,7),'efectivo',1000000,0),(self.dia,'efectivo',2000000,0),(self.dia,'transferencia',3000000,0),(self.dia,None,0,5000000)])):
   r=reporte(self.db,'el-carmen',self.dia,self.dia)
  self.assertEqual(r['efectivo_inicial_cop'],6000000);self.assertEqual(r['efectivo_final_cop'],7950000);self.assertEqual(r['neto_cop'],4850000)
  with patch('app.services.caja.movimientos',return_value=iter([(date(2026,12,7),'efectivo',1000000,0),(self.dia,'efectivo',2000000,0)])):
   self.assertEqual(reporte(self.db,'el-carmen',date(2026,12,9),date(2026,12,9))['efectivo_inicial_cop'],7950000)
 def test_gasto_idempotente_y_cierre(self):
  p=Gasto(id=uuid4(),fecha=self.dia,detalle='Escoba',monto_cop=50000)
  identity=SimpleNamespace(email='admin')
  with patch('app.services.caja.hoy',return_value=self.dia):
   gastar(p,'el-carmen',self.db,identity);gastar(p,'el-carmen',self.db,identity)
   self.assertEqual(len(self.db.execute(select(gastos)).all()),1)
   cerrar(Cierre(fecha=self.dia),'el-carmen',self.db,identity)
   with self.assertRaises(HTTPException):gastar(p.model_copy(update={'id':uuid4()}),'el-carmen',self.db,identity)
 def test_periodo_mes_comienza_en_apertura(self):
  with patch('app.services.caja.movimientos',return_value=iter([])):
   self.assertEqual(reporte(self.db,'el-carmen',date(2026,11,1),self.dia)['desde'],'2026-12-01')
 def test_correo_designado_reemplaza_acceso_anterior(self):
  from app.core.auth import acceso_sede,sedes_admin_configuradas
  from app.core.config import Settings
  with patch('app.core.auth.correos_administrador_configurados',return_value={'cali':'nuevo@example.com'}),patch('app.core.auth.sedes_administrativas_aprobadas',return_value=[]):
   self.assertFalse(acceso_sede('nuevo@example.com','administrador','cali',Settings()))
   self.assertFalse(acceso_sede('calisp@gmail.com','administrador','cali',Settings()))
   self.assertFalse(acceso_sede('nuevo@example.com','gerencia','cali',Settings()))
 def test_abono_se_cuenta_en_su_dia_sin_duplicarse(self):
  from app.db.registro_tables import instalaciones,clientes,vehiculos
  from app.services.caja import movimientos
  cid=self.db.execute(insert(clientes).values(nombre='Prueba',documento='12345',contacto='3001234567')).inserted_primary_key[0]
  vid=self.db.execute(insert(vehiculos).values(placa='TST123',marca='Prueba',cliente_id=cid)).inserted_primary_key[0]
  self.db.execute(insert(instalaciones).values(vehiculo_id=vid,fecha=datetime(2026,12,7,12),tipo_servicio='polarizado',zonas=[],asignaciones_instaladores=[],estado='en_proceso',precio_total_cop=300000,desglose_precios={'cobro':{'pagos':[{'medio':'efectivo','monto_cop':300000}]},'historial_pagos':[{'fecha':'2026-12-08T17:00:00+00:00','pagos':[{'medio':'efectivo','monto_cop':200000}]}]}))
  rows=list(movimientos(self.db))
  self.assertEqual(sum(r[2] for r in rows),300000)
  self.assertEqual(sum(r[2] for r in rows if r[0]==date(2026,12,7)),100000)
  self.assertEqual(sum(r[2] for r in rows if r[0]==self.dia),200000)
