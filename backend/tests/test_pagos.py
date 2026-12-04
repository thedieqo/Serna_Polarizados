from unittest import TestCase
from unittest.mock import patch
from datetime import datetime,date
from uuid import uuid4
import base64
from sqlalchemy import insert,select
from sqlalchemy.orm import Session
from test_gerencia import GerenciaTests
from app.db.registro_tables import metadata as trabajo_metadata, instalaciones,vehiculos,clientes,trabajadores,confirmaciones_trabajo,vidrios_realizados,inventario
from app.db.pagos_tables import items,tarifas
from app.api.v1.finanzas import resumir

class PagosTests(TestCase):
 def setUp(self):
  GerenciaTests.setUp(self)
  self.h['X-Sede']='el-carmen';self.owner={'X-Rol':'propietario','X-Sede':'el-carmen'};self.admin={'X-Rol':'administrador','X-Sede':'el-carmen'}
  trabajo_metadata.create_all(self.bind)
  self.payload['perfil']='instalador';self.p=GerenciaTests.crear(self);self.id=self.p['id']
  self.url='/api/v1/pagos';self.cfg=f'{self.url}/configuracion/{self.id}'
  cuenta={'banco':'Banco de prueba','tipo':'ahorros','numero':'0012345678','titular':'Empleado QA','documento':'12345678','revision':0}
  self.assertEqual(self.c.put(self.cfg+'/cuenta',headers=self.h,json=cuenta).status_code,200)
  self.tarifa={'desde':'2026-01-01','diario_cop':33333,'trabajo_cop':25000,'fijo_corte_cop':0,'comision_porcentaje':'0','motivo':'Condición acordada'}
  self.assertEqual(self.c.post(self.cfg+'/tarifas',headers=self.h,json=self.tarifa).status_code,200)
 def tearDown(self):GerenciaTests.tearDown(self)
 def dia(self,fecha='2026-01-02',tipo='asistencia'):
  r=self.c.put(self.url+'/asistencias',headers=self.admin,json={'empleado_id':self.id,'fecha':fecha,'tipo':tipo,'revision':0});self.assertEqual(r.status_code,200,r.text)
 def corte(self,desde='2026-01-01',hasta='2026-01-14'):
  r=self.c.post(self.url+'/cortes',headers=self.h,json={'sede':'el-carmen','desde':desde,'hasta':hasta,'empleados':[self.id]});self.assertEqual(r.status_code,200,r.text);return r.json()['id']
 def lista(self,headers=None):return self.c.get(self.url+'/cortes',headers=headers or self.h).json()['cortes']
 def aprobar(self,id):
  r=self.c.post(self.url+f'/cortes/{id}/aprobar',headers=self.h);self.assertEqual(r.status_code,200,r.text)
 def test_festivos_asistencia_y_fechas_de_tarifa(self):
  self.dia();self.dia('2026-01-03','festivo')
  self.assertEqual(self.c.post(self.cfg+'/tarifas',headers=self.h,json=self.tarifa|{'desde':'2026-01-03','diario_cop':40000}).status_code,200)
  self.corte();p=self.lista()[0]['pagos'][0];self.assertEqual(p['total_cop'],73333)
  self.assertEqual(p['detalle']['lineas'][1]['concepto'],'Festivo remunerado')
 def test_owner_solo_recibe_aprobados_y_pago_unico(self):
  self.dia();id=self.corte();self.assertEqual(self.lista(self.owner),[])
  item=self.lista()[0]['pagos'][0]['id'];ruta=self.url+f'/items/{item}/pagar'
  pago={'fecha':'2026-01-15','referencia':'TEST123','comprobante':base64.b64encode(b'%PDF-test').decode()}
  self.assertEqual(self.c.post(ruta,headers=self.owner,json=pago).status_code,409)
  self.assertEqual(self.c.post(self.url+f'/cortes/{id}/aprobar',headers=self.owner).status_code,403)
  self.aprobar(id);self.assertEqual(len(self.lista(self.owner)),1)
  self.assertEqual(self.c.post(ruta,headers=self.h,json=pago).status_code,403)
  self.assertEqual(self.c.post(ruta,headers=self.owner,json=pago|{'comprobante':base64.b64encode(b'<html>bad').decode()}).status_code,422)
  self.assertEqual(self.c.post(ruta,headers=self.owner,json=pago).status_code,200)
  self.assertEqual(self.c.post(ruta,headers=self.owner,json=pago).status_code,409)
  proof=self.c.get(self.url+f'/items/{item}/comprobante',headers=self.h);self.assertEqual(proof.content,b'%PDF-test');self.assertEqual(proof.headers['cache-control'],'no-store')
  self.assertEqual(self.c.get(self.url+f'/items/{item}/comprobante',headers=self.admin).status_code,403)
 def test_solapamiento_y_cancelacion(self):
  self.dia();id=self.corte()
  datos={'sede':'el-carmen','desde':'2026-01-02','hasta':'2026-01-20','empleados':[self.id]}
  self.assertEqual(self.c.post(self.url+'/cortes',headers=self.h,json=datos).status_code,409)
  self.assertEqual(self.c.post(self.url+f'/cortes/{id}/cancelar',headers=self.h).status_code,200)
  self.corte()
 def test_aprobacion_detecta_datos_cambiados_y_tarifa_no_afecta_aprobados(self):
  self.dia();id=self.corte()
  self.assertEqual(self.c.post(self.cfg+'/tarifas',headers=self.h,json=self.tarifa|{'desde':'2026-01-02','diario_cop':40000}).status_code,200)
  self.assertEqual(self.c.post(self.url+f'/cortes/{id}/aprobar',headers=self.h).status_code,409)
  self.c.post(self.url+f'/cortes/{id}/cancelar',headers=self.h);id=self.corte();self.aprobar(id)
  self.assertEqual(self.c.post(self.cfg+'/tarifas',headers=self.h,json=self.tarifa|{'desde':'2026-01-03'}).status_code,409)
 def test_limites_roles_y_asistencia(self):
  for rol in ['propietario','instalador','call_center']:
   self.assertEqual(self.c.get(self.cfg,headers=self.owner|{'X-Rol':rol}).status_code,403)
  self.assertEqual(self.c.get(self.url+'/cortes',headers=self.admin).status_code,403)
  self.assertEqual(self.c.get(self.url+'/asistencias?sede=cali&desde=2026-01-01&hasta=2026-01-10',headers=self.admin).status_code,403)
  self.dia();self.assertEqual(self.c.put(self.url+'/asistencias',headers=self.admin,json={'empleado_id':self.id,'fecha':'2026-01-02','tipo':'festivo','revision':0}).status_code,409)
  self.corte();self.assertEqual(self.c.put(self.url+'/asistencias',headers=self.admin,json={'empleado_id':self.id,'fecha':'2026-01-02','tipo':'festivo','revision':1}).status_code,409)
 def test_resumen_no_expone_clientes_y_separa_medios(self):
  filas=[{'sede':'el-carmen','precio_total_cop':100000,'desglose_precios':{'cobro':{'pagado_cop':80000,'pagos':[{'medio':'efectivo','monto_cop':30000},{'medio':'transferencia','monto_cop':50000}]}}}]
  r=resumir(filas)[0];self.assertEqual(r['vendido_cop'],100000);self.assertEqual(r['recibido_cop'],80000);self.assertEqual(r['medios']['transferencia'],50000)
 def trabajo(self,slot,fecha='2026-01-02T15:00:00',estado='finalizado'):
  with Session(self.bind) as db:
   if not db.execute(select(clientes.c.id)).first():
    db.execute(insert(clientes).values(id=1,nombre='Prueba',documento='123',contacto='3000000000'))
    db.execute(insert(vehiculos).values(id=1,placa='TEST01',cliente_id=1))
    db.execute(insert(trabajadores).values(id='qa',nombre='Empleado QA',email=self.payload['email'],activo=True,aprobado_por='qa'))
   venta=db.execute(insert(instalaciones).values(vehiculo_id=1,fecha=datetime.fromisoformat(fecha),tipo_servicio='polarizado',zonas=[],asignaciones_instaladores=[],estado=estado,precio_total_cop=100000)).inserted_primary_key[0]
   confirmacion=str(uuid4());db.execute(insert(confirmaciones_trabajo).values(id=confirmacion,instalacion_id=venta,trabajador_id='qa',solicitud_hash='qa'))
   db.execute(insert(vidrios_realizados).values(confirmacion_id=confirmacion,instalacion_id=venta,slot=slot,vidrio=slot,sku='qa',cortado_cm=150,valor_cop=25000));db.commit()
 def test_dia_mas_dos_trabajos_y_excluye_anulados(self):
  self.dia();self.trabajo('lado izquierdo');self.trabajo('lado derecho');self.trabajo('anulado',estado='anulado')
  self.corte();p=self.lista()[0]['pagos'][0];self.assertEqual(p['total_cop'],83333);self.assertEqual(len(p['detalle']['lineas']),3)
 def test_salario_fijo_y_comision_explicitos(self):
  self.assertEqual(self.c.post(self.cfg+'/tarifas',headers=self.h,json=self.tarifa|{'desde':'2026-01-02','diario_cop':0,'trabajo_cop':0,'fijo_corte_cop':600000,'comision_porcentaje':'2'}).status_code,200)
  self.dia('2026-02-02');self.trabajo('lado','2026-02-02T15:00:00');self.corte('2026-02-01','2026-02-28')
  self.assertEqual(self.lista()[0]['pagos'][0]['total_cop'],602000)
 def test_tarifa_cambia_trabajos_por_fecha_real(self):
  self.c.post(self.cfg+'/tarifas',headers=self.h,json=self.tarifa|{'desde':'2026-01-03','trabajo_cop':30000})
  self.trabajo('antes');self.trabajo('despues','2026-01-03T15:00:00');self.corte()
  self.assertEqual(self.lista()[0]['pagos'][0]['total_cop'],55000)
 def test_ausencia_no_se_paga_y_cuenta_conserva_ceros(self):
  self.dia();self.c.put(self.url+'/asistencias',headers=self.admin,json={'empleado_id':self.id,'fecha':'2026-01-02','tipo':'ausencia','revision':1})
  self.dia('2026-01-03');self.corte();p=self.lista()[0]['pagos'][0]
  self.assertEqual(p['total_cop'],33333);self.assertEqual(p['detalle']['cuenta']['numero'],'0012345678')
 def test_fijo_con_cambio_en_medio_requiere_dividir(self):
  self.c.post(self.cfg+'/tarifas',headers=self.h,json=self.tarifa|{'desde':'2026-01-03','fijo_corte_cop':500000})
  self.dia();r=self.c.post(self.url+'/cortes',headers=self.h,json={'sede':'el-carmen','desde':'2026-01-01','hasta':'2026-01-14','empleados':[self.id]})
  self.assertEqual(r.status_code,422)
