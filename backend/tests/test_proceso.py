from unittest import TestCase
from uuid import uuid4
from sqlalchemy import create_engine, insert, select
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.db.registro_tables import metadata, instalaciones, trabajadores
from app.schemas.registro_instalacion import RegistroInstalacionCreate
from app.services.registro_instalacion import guardar_registro
from app.services.trabajo import confirmar
from app.api.v1.mi_trabajo import Confirmacion
from app.api.v1.instalaciones import en_proceso, guardar_pago_operacion, PagosOperacion
from app.crud.instalacion import get_historial
from app.core.roles import puede_usar_ruta
from test_registro_persistence import _payload, _seed_catalogos, asignar_material
class ProcesoTests(TestCase):
 def setUp(self):
  self.engine=create_engine('sqlite://');metadata.create_all(self.engine);self.db=Session(self.engine);_seed_catalogos(self.db)
  self.db.execute(insert(trabajadores).values(id='uno',nombre='Instalador',email='uno@example.com',activo=True,aprobado_por='gerente'));self.db.commit()
  p=_payload();p.update(iniciar_proceso=True,pagos=[],detalles=p['detalles'][:1]);p=asignar_material(self.db,p);self.id=guardar_registro(self.db,RegistroInstalacionCreate(**p)).instalacion_id
 def tearDown(self):self.db.close();self.engine.dispose()
 def venta(self):return self.db.execute(select(instalaciones).where(instalaciones.c.id==self.id)).mappings().one()
 def pagar(self,revision=0,monto=None):
  total=self.venta()['desglose_precios']['cobro']['total_cop']
  return guardar_pago_operacion(self.id,PagosOperacion(revision=revision,pagos=[dict(medio='efectivo',monto_cop=monto or total)]),self.db,'admin@example.com')
 def instalar(self):
  confirmar(self.db,'uno@example.com',Confirmacion(id=uuid4(),instalacion_id=self.id,vidrios=[dict(slot='0:unico',metros='1.5')]));self.db.commit()
 def test_pagar_sin_orden_no_cierra(self):
  self.assertEqual(self.pagar()['estado'],'en_proceso');self.assertEqual(len(en_proceso(0,self.db)['registros']),1)
  self.assertEqual(get_historial(self.db,solo_completadas=True).total,0)
  self.instalar();self.assertEqual(self.venta()['estado'],'finalizado')
  self.assertEqual(get_historial(self.db,solo_completadas=True).total,1);self.assertEqual(en_proceso(0,self.db)['registros'],[])
 def test_orden_sin_pago_no_cierra(self):
  self.instalar();self.assertEqual(self.venta()['estado'],'en_proceso');self.assertEqual(self.pagar()['estado'],'finalizado')
 def test_abonos_sin_duplicacion_ni_exceso(self):
  self.pagar(monto=1000)
  with self.assertRaises(HTTPException):self.pagar(revision=0,monto=1000)
  total=self.venta()['desglose_precios']['cobro']['total_cop']
  with self.assertRaises(HTTPException):self.pagar(revision=1,monto=total)
  self.pagar(revision=1,monto=total-1000)
  c=self.venta()['desglose_precios']['cobro'];self.assertEqual(c['saldo_cop'],0);self.assertEqual(len(c['pagos']),2)
 def test_rol_limita_pagos(self):
  ruta='/api/v1/instalaciones/operacion/1/pagos'
  self.assertTrue(puede_usar_ruta('administrador','PUT',ruta))
  for rol in ['gerencia','instalador','call_center','propietario']:self.assertFalse(puede_usar_ruta(rol,'PUT',ruta))
