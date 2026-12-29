from unittest import TestCase
from uuid import uuid4
from pydantic import ValidationError
from sqlalchemy import create_engine,select,insert,func
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.db.recepcion_tables import recepciones,metadata as recepcion_metadata
from app.db.registro_tables import metadata,instalaciones
from app.api.v1.recepcion import Recepcion,recibir,pendientes
from app.schemas.registro_instalacion import RegistroInstalacionCreate, DetalleVidrioInput
from app.services.registro_instalacion import guardar_registro,RegistroConflictError
from test_registro_persistence import _payload,_seed_catalogos,asignar_material
class RecepcionTests(TestCase):
 def setUp(self):
  self.engine=create_engine('sqlite://').execution_options(schema_translate_map={'public':None})
  metadata.create_all(self.engine);recepcion_metadata.create_all(self.engine)
  self.db=Session(self.engine);_seed_catalogos(self.db)
  self.datos=dict(id=str(uuid4()),sede='el-carmen',nombre='Cliente Prueba',tipo_documento='Cédula',documento='123456789',email='prueba@example.com',telefono='3001234567',vehiculo='Nissan Versa',placa='VGP76G',productos=['Polarizado Ultra Hd'],total_cop=300000,medios=['efectivo','transferencia'])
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
  p=_payload();p.update(detalles=[],recepcion_id=self.datos['id'],total_acordado_cop=320000,fecha='2026-12-01T10:30:00-05:00',pagos=[{'medio':'efectivo','monto_cop':120000},{'medio':'tarjeta_debito','monto_cop':200000}]);p['cliente'].update(nombre=self.datos['nombre'],documento=self.datos['documento'],email=self.datos['email'],telefono=self.datos.get('telefono'),contacto=None);p['vehiculo'].update(placa=self.datos['placa'],marca=self.datos['vehiculo'],descripcion=None);return RegistroInstalacionCreate(**p)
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
  guardar_registro(self.db,self.payload(),sede='el-carmen')
  row=self.db.execute(select(instalaciones)).mappings().one()
  self.assertEqual(row['tipo_servicio'],'otros')
  self.assertEqual(row['desglose_precios']['mano_obra'],[])

 def test_telefono_no_editable_en_servidor(self):
  recibir(Recepcion(**self.datos),self.db);p=self.payload();p.cliente.telefono='3009999999'
  with self.assertRaises(RegistroConflictError):guardar_registro(self.db,p,sede='el-carmen')
 def test_recepcion_mixta_conserva_ppf_sin_inventar_honorarios(self):
  self.datos['productos'].append('PPF');recibir(Recepcion(**self.datos),self.db)
  result=guardar_registro(self.db,self.payload(),sede='el-carmen')
  row=self.db.execute(select(instalaciones)).mappings().one()
  self.assertEqual(row['desglose_precios']['servicios_adicionales'],[{'producto':'PPF','estado':'pendiente_ejecucion','honorarios_cop':None,'consumo':None}])
  self.assertEqual(row['desglose_precios']['recepcion_cliente']['productos'],self.datos['productos'])
  self.assertEqual(result.desglose.cobro['total_cop'],320000)
 def test_recepcion_anterior_sin_telefono_se_conserva(self):
  self.datos.pop('telefono');recibir(Recepcion(**self.datos),self.db)
  guardar_registro(self.db,self.payload(),sede='el-carmen')

 def test_confirmacion_administrativa_no_acepta_datos_del_cliente(self):
  from app.api.v1.recepcion import ConfirmarValor,confirmar_valor
  recibir(Recepcion(**self.datos),self.db)
  pago=dict(valor_confirmado=True,total_cop=300000,fecha='2026-12-01T10:30:00-05:00',pagos=[{'medio':'efectivo','monto_cop':300000}])
  with self.assertRaises(ValidationError):ConfirmarValor(**pago,nombre='Otro')
  result=confirmar_valor(__import__('uuid').UUID(self.datos['id']),ConfirmarValor(**pago),'el-carmen',self.db)
  self.assertEqual(result.detalles_guardados,0)
  self.assertEqual(result.desglose.mano_obra,[])
 def test_orden_instalador_descuenta_solo_cortes_confirmados(self):
  from app.db.registro_tables import trabajadores,inventario,vidrios_realizados
  from app.services.trabajo import buscar,confirmar
  from app.api.v1.mi_trabajo import Confirmacion
  from uuid import uuid4
  recibir(Recepcion(**self.datos),self.db)
  result=guardar_registro(self.db,self.payload(),sede='el-carmen')
  self.db.execute(insert(trabajadores).values(id='uno',nombre='Instalador Prueba',email='uno@example.com',activo=True,aprobado_por='gerencia'));self.db.commit()
  self.assertEqual(buscar(self.db,'VGP76G'),[])  # Administración aún debe definir el trabajo.
  antes=self.db.scalar(select(inventario.c.disponible_cm).where(inventario.c.sku=='ultra_hd:20:polarizado'))
  c=Confirmacion(id=uuid4(),instalacion_id=result.instalacion_id,vidrios=[dict(slot='0:unico',metros='2.25',material_sku='ultra_hd:20:polarizado')])
  confirmar(self.db,'uno@example.com',c);self.db.commit()
  self.assertEqual(self.db.scalar(select(inventario.c.disponible_cm).where(inventario.c.sku=='ultra_hd:20:polarizado')),antes-225)
  self.assertEqual(self.db.scalar(select(vidrios_realizados.c.valor_cop)),25000)
  from app.crud.instalacion import get_detalle
  detalle=get_detalle(self.db,result.instalacion_id)
  self.assertEqual(detalle.detalles_vidrios[0].vidrio,'Parabrisas')
  self.assertEqual(detalle.detalles_vidrios[0].opacidad,'20')
  self.assertEqual(detalle.detalles_vidrios[0].instaladores,['Instalador Prueba'])
  confirmar(self.db,'uno@example.com',c);self.db.commit()
  self.assertEqual(self.db.scalar(select(func.count()).select_from(vidrios_realizados)),1)

 def test_instalador_no_puede_confirmar_valor_del_cliente(self):
  from app.core.roles import puede_usar_ruta
  ruta='/api/v1/recepcion/11111111-1111-4111-8111-111111111111/confirmar'
  self.assertTrue(puede_usar_ruta('administrador','POST',ruta))
  for rol in ['instalador','gerencia','propietario']:
   self.assertFalse(puede_usar_ruta(rol,'POST',ruta))

 def preparar_instalador(self):
  from app.db.gerencia_tables import metadata as central,equipo
  from app.db.personal_tables import fichas
  from app.db.registro_tables import trabajadores
  central.create_all(self.engine)
  worker=str(uuid4());person=str(uuid4())
  self.db.execute(insert(trabajadores).values(id=worker,nombre='Nuevo',email='nuevo@example.test',activo=True,aprobado_por='gerencia'))
  self.db.execute(insert(equipo).values(id=person,nombre='Nuevo',email='nuevo@example.test',perfil='instalador',sede='el-carmen',activo=True))
  self.db.execute(insert(fichas).values(empleado_id=person,estado='activo',datos={'capacidades':['Panorámicos']}));self.db.commit()
  return worker
 def test_qr_completa_formulario_y_queda_en_proceso_sin_pago(self):
  worker=self.preparar_instalador()
  recibir(Recepcion(**self.datos),self.db)
  d=_payload()['detalles'][:1]; asignar_material(self.db,{'detalles':d}); d[0]['instalador_id']=worker
  p=self.payload().model_copy(update={'iniciar_proceso':True,'pagos':[], 'detalles':[DetalleVidrioInput(**x) for x in d]})
  # Validar también la entrada pública del formulario administrativo.
  p=RegistroInstalacionCreate.model_validate(p.model_dump())
  r=guardar_registro(self.db,p,sede='el-carmen')
  row=self.db.execute(select(instalaciones).where(instalaciones.c.id==r.instalacion_id)).mappings().one()
  self.assertEqual(row['estado'],'en_proceso')
  self.assertEqual(row['desglose_precios']['cobro']['saldo_cop'],320000)
  self.assertFalse(row['desglose_precios']['orden_servicio'])
  self.assertEqual(pendientes('el-carmen',0,self.db)['registros'],[])
  with self.assertRaises(RegistroConflictError):guardar_registro(self.db,p,sede='el-carmen')

 def test_qr_admite_sede_valida_sin_mezclar_pendientes(self):
  recibir(Recepcion(**(self.datos|{'sede':'mirolindo'})),self.db)
  self.assertEqual(pendientes('el-carmen',0,self.db)['registros'],[])
  self.assertEqual(len(pendientes('mirolindo',0,self.db)['registros']),1)

class FlujoQRTests(TestCase):
 def test_ingreso_con_material_distinto_y_datos_reservados(self):
  caso=RecepcionTests()
  caso.setUp()
  self.addCleanup(caso.tearDown)
  worker=caso.preparar_instalador()
  recibir(Recepcion(**caso.datos),caso.db)
  p=caso.payload().model_dump(mode='json')
  p.update(pagos=[],iniciar_proceso=True,detalles=_payload()['detalles'][:1])
  p['cliente'].update(documento='RESERVADO',email=None)
  p['detalles'][0]['instalador_id']=worker
  p['detalles'][0]['producto_solicitado']=caso.datos['productos'][0]
  p['detalles'][0].update(producto_factura='Polarizado High definition',opacidad_factura_id='20',ancho_cm=50,largo_cm=120)
  p=asignar_material(caso.db,p)
  for ancho,largo in [(153,100),(50,1000)]:
   mal=dict(p,detalles=[dict(p['detalles'][0],ancho_cm=ancho,largo_cm=largo)])
   if largo==1000:
    mal['detalles'].append(dict(mal['detalles'][0],vidrio_id='luneta'))
   with self.assertRaisesRegex(RegistroConflictError,'ancho|suficiente'):
    guardar_registro(caso.db,RegistroInstalacionCreate(**mal),sede='el-carmen')
  r=guardar_registro(caso.db,RegistroInstalacionCreate(**p),sede='el-carmen')
  d=caso.db.scalar(select(instalaciones.c.desglose_precios).where(instalaciones.c.id==r.instalacion_id))
  self.assertEqual(d['cobro']['saldo_cop'],320000)
  self.assertEqual(d['plan_vidrios'][0]['producto_solicitado'],caso.datos['productos'][0])
  self.assertTrue(d['plan_vidrios'][0]['pieza_id'])
  self.assertEqual(d['plan_vidrios'][0]['producto_factura'],'Polarizado High definition')
  self.assertEqual(d['plan_vidrios'][0]['opacidad_factura_id'],'20')
  self.assertEqual(d['plan_vidrios'][0]['largo_cm'],120)
  self.assertEqual(pendientes('el-carmen',0,caso.db)['registros'],[])
