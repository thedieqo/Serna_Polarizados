from unittest import TestCase
from types import SimpleNamespace
from uuid import uuid4
from datetime import datetime,timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.api.v1 import operacion as op
from app.services.operacion import tabla,cupo
from app.core.privacidad import limitar
from app.db.registro_tables import metadata
from io import BytesIO
from openpyxl import load_workbook

class Operacion(TestCase):
 def setUp(self):
    engine=create_engine('sqlite://',execution_options={'schema_translate_map':{'public':None}})
    tabla.metadata.create_all(engine)
    op.equipo.create(engine)
    metadata.create_all(engine)
    self.addCleanup(engine.dispose)
    self.db=Session(engine)
    self.addCleanup(self.db.close)
    self.id=uuid4()
    self.user=SimpleNamespace(email='prueba@example.org',google=True,email_verified=True)
    self.db.execute(op.equipo.insert().values(id=str(self.id),nombre='Test',email='Prueba@example.org ',sede='cali',perfil='instalador'))
    self.db.commit()
    self.p=op.personal('cali',self.user,self.db)
    self.hoy=datetime.now(op.zona).date()
 def test_identidad(self):
    with self.assertRaises(HTTPException):op.personal('tunja',self.user,self.db)
    self.user.google=False
    with self.assertRaises(HTTPException):op.personal('cali',self.user,self.db)
    self.user.google=True
    self.user.email_verified=False
    with self.assertRaises(HTTPException):op.personal('cali',self.user,self.db)
 def test_asistencia(self):
    with self.assertRaises(HTTPException):op.marca('cali','salida',self.p,self.db)
    op.permiso(op.Permiso(empleado=self.id,inicio=self.hoy,fin=self.hoy,hora='11:30',dias=[self.hoy.weekday()]),'cali','administrador',self.db)
    with self.assertRaises(HTTPException):op.marca('cali','entrada',self.p,self.db)
    qr=op.qr_entrada(op.Response(),'cali','administrador',self.db)
    registro=op.EntradaQR(codigo=qr['codigo'],latitud=4.4,longitud=-75.2,precision=12)
    with self.assertRaises(HTTPException):op.marca('tunja','entrada',self.p,self.db,registro)
    op.marca('cali','entrada',self.p,self.db,registro)
    with self.assertRaises(HTTPException):op.marca('cali','entrada',self.p,self.db,registro)
    self.assertNotIn('ubicacion',op.ficha('cali',self.p,self.db)['entrada'])
    self.assertNotIn('ubicacion',op.estado(self.hoy,'cali','administrador',self.db)['equipo'][0]['entrada'])
    self.assertEqual(op.estado(self.hoy,'cali','gerencia',self.db)['equipo'][0]['entrada']['ubicacion'],registro.model_dump(exclude={'codigo'}))
    op.marca('cali','salida',self.p,self.db)
    self.assertEqual(op.ficha('cali',self.p,self.db)['entrada']['prevista'],'11:30')
 def test_qr_vencido(self):
    with self.assertRaises(HTTPException):op.qr_entrada(op.Response(),'cali','instalador',self.db)
    token=op.qr_entrada(op.Response(),'cali','administrador',self.db)['codigo']
    op.guardar(self.db,'cali','qr_entrada','vigentes',{token:1},True)
    r=op.EntradaQR(codigo=token,latitud=4,longitud=-75,precision=10)
    with self.assertRaises(HTTPException):op.marca('cali','entrada',self.p,self.db,r)
    self.assertIsNone(op.ficha('cali',self.p,self.db)['entrada'])
 def test_cuentas(self):
    c=op.Cuenta(inicio=self.hoy,fin=self.hoy,concepto='Trabajo',monto=50000)
    op.cuenta('cali',c,self.p,self.db)
    self.assertFalse(op.estado(self.hoy,'cali','administrador',self.db)['cuentas'])
    self.assertEqual(op.estado(self.hoy,'cali','gerencia',self.db)['cuentas'][0]['tipo'],'Instalaciones sin básico')
 def test_agenda(self):
    t=datetime.now()
    c=dict(intervalo=15,duracion=60,cupos=2)
    cupo([t],t,c)
    for minutos in [0,5,30]:
        with self.assertRaises(HTTPException):cupo([t,t],t+timedelta(minutes=minutos),c)
    cupo([t,t],t+timedelta(hours=1),c)
 def test_privacidad(self):
    self.assertEqual(limitar([dict(nombre='Test',email='a@b.co',documento='123',eps='abc')]),[dict(nombre='Test')])
 def test_informe(self):
    res=op.informe(self.hoy,self.hoy,True,'cali','gerencia',self.db)
    self.assertTrue(load_workbook(BytesIO(res.body)).sheetnames)
 def test_envio(self):
    self.db.execute(op.inventario.insert().values(sku='hd', tecnologia_id='hd',opacidad_id='20',material='polarizado'))
    caja=op.Despacho(id=uuid4(),sku='hd',cantidad=2,ancho_m='1.8')
    op.enviar(caja,'cali','gerencia',self.db,self.user)
    with self.assertRaises(HTTPException):op.recibir(caja.id,'tunja','administrador',self.db,self.user)
    from app.db.registro_tables import material_piezas
    from sqlalchemy import select
    def recibir(*partes):
        op.recibir(caja.id,'cali','administrador',self.db,self.user,op.RecepcionCaja(marca='ABC',largo_m=25,partes=list(partes)))
    with self.assertRaises(HTTPException):recibir('0.5','0.5')
    with self.assertRaises(HTTPException):op.recibir(caja.id,'cali','administrador',self.db,self.user)
    self.assertFalse(self.db.execute(select(material_piezas)).first())
    recibir('0.6','1.2')
    filas=self.db.execute(select(material_piezas)).mappings().all()
    self.assertEqual(sorted(x['ancho_mm'] for x in filas),[600,1200])
    self.assertEqual(sum(not x['recibido'] for x in op.envios('cali','administrador',self.db)),1)
    with self.assertRaises(HTTPException):op.recibir(caja.id,'cali','administrador',self.db,self.user)
