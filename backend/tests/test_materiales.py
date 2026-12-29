from unittest import TestCase
from uuid import uuid4
from sqlalchemy import create_engine, insert, select, func
from sqlalchemy.orm import Session
from pydantic import ValidationError
from fastapi import HTTPException
from app.db.registro_tables import metadata, inventario, material_piezas as piezas, material_eventos as eventos, inventario_movimientos
from app.api.v1.materiales import Ingreso, Movimiento, administrador
from app.services.materiales import ingresar, mover, cortar

class MaterialTests(TestCase):
 def setUp(self):
  self.engine=create_engine('sqlite://');metadata.create_all(self.engine);self.db=Session(self.engine)
  self.db.execute(insert(inventario).values(sku='hd',tecnologia_id='hd',opacidad_id='20',material='polarizado'))
  self.data=dict(id=str(uuid4()),sku='hd',cantidad=2,ancho_m='1.8',tipo='partido',partes=['0.6']*3,largo_m='30')
 def tearDown(self):self.db.close();self.engine.dispose()
 def load(self,**kw):
  p=Ingreso(**(self.data|kw));ingresar(self.db,p,'admin');return self.db.execute(select(piezas)).mappings().first()
 def saldo(self,p):return self.db.execute(select(piezas.c.saldo_cm).where(piezas.c.id==p['id'])).scalar_one()
 def test_exhibidas_con_marca_y_caja(self):
  from app.services.materiales import piezas_exhibidas
  self.load(marca='Prueba',referencia_caja='C-09',abierto=True,partes_exhibidas=[2])
  filas=piezas_exhibidas(self.db)
  self.assertEqual([f['parte'] for f in filas],[2,2])
  self.assertIn('Prueba · C-09',filas[0]['etiqueta'])
  self.assertIn('30 m disponibles',filas[0]['etiqueta'])

 def test_exhibir_seleccion(self):
  from app.api.v1.materiales import exhibir,ParteExhibicion
  from app.services.materiales import piezas_exhibidas
  from types import SimpleNamespace
  self.load()
  self.db.commit()
  partes=[ParteExhibicion(id=k,revision=1) for k in self.db.scalars(select(piezas.c.id).order_by(piezas.c.caja,piezas.c.parte))]
  usuario=SimpleNamespace(email='test@example.org')
  with self.assertRaises(HTTPException):exhibir([partes[0],partes[3]],self.db,usuario)
  self.assertEqual(piezas_exhibidas(self.db),[])
  exhibir([partes[0],partes[2]],self.db,usuario)
  self.assertEqual([p['parte'] for p in piezas_exhibidas(self.db)],[1,3])
  self.assertTrue(all(p['saldo_cm']==3000 for p in piezas_exhibidas(self.db)))
  with self.assertRaises(HTTPException):exhibir([partes[0],partes[1]],self.db,usuario)
  self.assertEqual(len(piezas_exhibidas(self.db)),2)
  exhibir([partes[1]],self.db,usuario)
  self.assertEqual(len(piezas_exhibidas(self.db)),3)
 def test_medidas(self):
  for kw in [dict(partes=['0.5']*3),dict(tipo='entero'),dict(largo_m=None),dict(partes=['-0.6','1.2','1.2'])]:
   with self.subTest(kw=kw),self.assertRaises(ValidationError):Ingreso(**(self.data|kw))
 def test_ingreso_idempotente(self):
  self.load();self.assertTrue(ingresar(self.db,Ingreso(**self.data),'admin')['repetido'])
  self.assertEqual(self.db.scalar(select(func.count()).select_from(piezas)),6)
  with self.assertRaises(HTTPException):ingresar(self.db,Ingreso(**(self.data|dict(cantidad=3))),'admin')
 def test_exhibicion_consumo_correccion(self):
  p=self.load();mover(self.db,p['id'],Movimiento(revision=1,tipo='exhibir'),'admin');self.assertEqual(self.saldo(p),3000)
  with self.assertRaises(HTTPException):mover(self.db,p['id'],Movimiento(revision=1,tipo='exhibir'),'admin')
  mover(self.db,p['id'],Movimiento(revision=2,tipo='consumo',metros='1.25'),'admin');self.assertEqual(self.saldo(p),2875)
  self.assertEqual(self.db.scalar(select(inventario_movimientos.c.cantidad_cm)),-125)
  with self.assertRaises(HTTPException):mover(self.db,p['id'],Movimiento(revision=3,tipo='consumo',metros=30),'admin')
  mover(self.db,p['id'],Movimiento(revision=3,tipo='correccion',metros=27,motivo='Medición real'),'admin');self.assertEqual(self.saldo(p),2700)
  self.assertEqual(self.db.scalar(select(func.count()).select_from(eventos).where(eventos.c.pieza_id==p['id'])),4)
 def test_corte_elige_pieza_y_controla_stock(self):
  p=self.load(abierto=True)
  with self.assertRaises(ValueError):cortar(self.db,p['id'],'otro',100,'instalador','x','vidrio')
  cortar(self.db,p['id'],'hd',100,'instalador','x','vidrio');self.assertEqual(self.saldo(p),2900)
  with self.assertRaises(ValueError):cortar(self.db,p['id'],'hd',3000,'instalador','y','vidrio')
 def test_saldo_desconocido(self):
  p=self.load(abierto=True,largo_m=None);cortar(self.db,p['id'],'hd',100,'instalador','x','vidrio');self.assertIsNone(self.saldo(p))
  mover(self.db,p['id'],Movimiento(revision=2,tipo='correccion',metros=10,motivo='Medido'),'admin');self.assertEqual(self.saldo(p),1000)
 def test_solo_administrador_registra(self):
  administrador('administrador')
  for rol in ['gerente','instalador','call_center','propietario']:
   with self.assertRaises(HTTPException):administrador(rol)

 def test_exhibicion_independiente_por_parte(self):
  self.load(abierto=True,partes_exhibidas=[1,3])
  for p in self.db.execute(select(piezas)).mappings():
   self.assertEqual(p['estado'],'exhibido' if p['parte'] in (1,3) else 'bodega')
  with self.assertRaises(ValidationError):Ingreso(**(self.data|{'partes_exhibidas':[4]}))
