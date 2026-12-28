from unittest import TestCase
from uuid import uuid4
from sqlalchemy import create_engine,insert,select,update
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.db.registro_tables import metadata,trabajadores,instalaciones
from app.db.gerencia_tables import metadata as central,equipo
from app.db.personal_tables import fichas
from app.services.asignacion import disponibles,validar
from app.services.registro_instalacion import guardar_registro
from app.schemas.registro_instalacion import RegistroInstalacionCreate,build_preview
from app.services.trabajo import opciones,confirmar,TrabajoError
from app.api.v1.mi_trabajo import Confirmacion
from test_registro_persistence import _payload,_seed_catalogos,asignar_material
class AsignacionDinamicaTests(TestCase):
 def setUp(self):
  self.engine=create_engine('sqlite://').execution_options(schema_translate_map={'public':None})
  metadata.create_all(self.engine);central.create_all(self.engine)
  self.db=Session(self.engine);_seed_catalogos(self.db)
  self.worker=str(uuid4());self.persona=str(uuid4())
  self.db.execute(insert(trabajadores).values(id=self.worker,nombre='Nuevo Instalador',email='nuevo@example.com',activo=True,aprobado_por='gerencia'))
  self.db.execute(insert(equipo).values(id=self.persona,nombre='Nuevo Instalador',email='nuevo@example.com',perfil='instalador',sede='el-carmen',activo=True))
  self.db.execute(insert(fichas).values(empleado_id=self.persona,estado='activo',datos={'capacidades':['Laterales','Panorámicos']}));self.db.commit()
 def tearDown(self):self.db.close();self.engine.dispose()
 def payload(self):
  p=_payload()
  for d in p['detalles']:d['instalador_id']=self.worker
  asignar_material(self.db,p)
  return RegistroInstalacionCreate(**p)
 def test_ficha_activa_aparece_y_se_guarda_con_nombre_y_asignacion(self):
  p=self.payload();lista=disponibles(self.db,'el-carmen')
  self.assertEqual(lista[0]['id'],self.worker);self.assertIn('laterales_delanteros',lista[0]['vidrios']);self.assertIn('luneta',lista[0]['vidrios']);self.assertNotIn('sunroof_simple',lista[0]['vidrios'])
  nombres=validar(self.db,'el-carmen',p.detalles)
  self.assertEqual(build_preview(p,nombres).detalles[0].instalador,'Nuevo Instalador')
  result=guardar_registro(self.db,p,sede='el-carmen')
  row=self.db.execute(select(instalaciones).where(instalaciones.c.id==result.instalacion_id)).mappings().one()
  self.assertEqual(row['asignaciones_instaladores'][0]['instalador'],'Nuevo Instalador')
  self.assertEqual(opciones(row['desglose_precios'])[0]['asignado_id'],self.worker)
  self.db.execute(insert(trabajadores).values(id=str(uuid4()),nombre='Otro',email='otro@example.com',activo=True,aprobado_por='gerencia'));self.db.commit()
  with self.assertRaises(TrabajoError):confirmar(self.db,'otro@example.com',Confirmacion(id=uuid4(),instalacion_id=result.instalacion_id,vidrios=[{'slot':'0:unico','metros':'1'}]))
 def test_cambios_de_capacidad_estado_y_sede_se_reflejan(self):
  self.assertEqual(disponibles(self.db,'cali'),[])
  self.db.execute(update(fichas).values(datos={'capacidades':['Sunroof']}))
  self.assertEqual(disponibles(self.db,'el-carmen')[0]['vidrios'],['sunroof_simple','sunroof_doble'])
  with self.assertRaises(HTTPException):validar(self.db,'el-carmen',self.payload().detalles)
  self.db.execute(update(fichas).values(estado='inactivo'))
  self.assertEqual(disponibles(self.db,'el-carmen'),[])
