from unittest import TestCase
from uuid import uuid4
from sqlalchemy import insert,select
from app.api.v1.recepcion import SolicitudGarantia,recibir_garantia,AsignarGarantia,asignar_garantia
from app.api.v1.mi_trabajo import Confirmacion
from app.db.registro_tables import trabajadores,instalaciones
from app.services.trabajo import confirmar,TrabajoError
from app.services.registro_instalacion import guardar_registro
from app.schemas.registro_instalacion import RegistroInstalacionCreate
from test_registro_persistence import _payload
import test_recepcion

class GarantiaOperativaTests(TestCase):
 setUp=test_recepcion.RecepcionTests.setUp
 tearDown=test_recepcion.RecepcionTests.tearDown
 def preparar(self,motivo,mismo):
  original=guardar_registro(self.db,RegistroInstalacionCreate(**_payload())).instalacion_id
  uno,dos=str(uuid4()),str(uuid4())
  for ident,email in [(uno,'uno@example.com'),(dos,'dos@example.com')]:
   self.db.execute(insert(trabajadores).values(id=ident,nombre=email,email=email,activo=True,aprobado_por='gerencia'))
  self.db.commit()
  ident=uuid4()
  recibir_garantia(SolicitudGarantia(id=ident,sede='el-carmen',nombre='Cliente Prueba',telefono='3001234567',placa='ABC123',vidrio='Parabrisas',motivo=motivo),self.db)
  p=AsignarGarantia(instalacion_id=original,slot='0:unico',instalador_id=uno if mismo else dos,responsable_original=uno,motivo=motivo)
  nuevo=asignar_garantia(ident,p,'el-carmen','administracion@example.com',self.db)['id']
  self.assertEqual(asignar_garantia(ident,p,'el-carmen','administracion@example.com',self.db)['id'],nuevo)
  return nuevo,'uno@example.com' if mismo else 'dos@example.com'
 def cerrar(self,motivo,mismo,esperado):
  ident,email=self.preparar(motivo,mismo)
  solicitud=Confirmacion(id=uuid4(),instalacion_id=ident,vidrios=[{'slot':'0:unico','metros':'1.5'}])
  r=confirmar(self.db,email,solicitud);self.db.commit()
  self.assertEqual(r['ganado_cop'],esperado)
  fila=self.db.execute(select(instalaciones).where(instalaciones.c.id==ident)).mappings().one()
  self.assertEqual(fila['estado'],'finalizado')
  self.assertEqual(fila['precio_total_cop'],0)
  self.assertEqual(fila['desglose_precios']['cobro']['pagos'],[])
  self.assertTrue(confirmar(self.db,email,solicitud)['repetido'])
  from app.services.ventas import resumen_ventas
  from datetime import datetime
  from zoneinfo import ZoneInfo
  hoy=datetime.now(ZoneInfo('America/Bogota'))
  reporte=resumen_ventas(self.db,hoy.year,hoy.month,'mes')
  self.assertNotIn(ident,[r['id'] for r in reporte['registros']])
  from app.services.proceso import pendientes_orden
  self.assertEqual(pendientes_orden(self.db,fila),[])
 def test_correccion_propia_no_paga(self):self.cerrar('instalacion',True,0)
 def test_material_propio_si_paga(self):self.cerrar('material',True,25000)
 def test_otro_instalador_si_paga(self):self.cerrar('instalacion',False,25000)
 def test_no_puede_confirmar_otro_instalador(self):
  ident,_=self.preparar('material',False)
  with self.assertRaises(TrabajoError):confirmar(self.db,'uno@example.com',Confirmacion(id=uuid4(),instalacion_id=ident,vidrios=[{'slot':'0:unico','metros':'1.5'}]))
