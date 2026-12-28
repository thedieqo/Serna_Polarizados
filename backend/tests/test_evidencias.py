from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4
from base64 import b64encode
from io import BytesIO
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from fastapi import HTTPException,Response
from app.api.v1 import evidencias as ev
from app.api.v1.recepcion import pendientes
from app.api.v1.instalaciones import guardar_pago_operacion,PagosOperacion
from app.services.operacion import tabla
from app.db.recepcion_tables import recepciones
from app.db.registro_tables import metadata, trabajadores
from app.schemas.registro_instalacion import RegistroInstalacionCreate
from app.services.registro_instalacion import guardar_registro
from test_registro_persistence import _payload,_seed_catalogos,asignar_material


class Evidencias(TestCase):
    def setUp(self):
        engine=create_engine('sqlite://',execution_options={'schema_translate_map':{'public':None}})
        self.addCleanup(engine.dispose)
        tabla.create(engine)
        recepciones.create(engine)
        metadata.create_all(engine)
        self.db=Session(engine)
        self.addCleanup(self.db.close)
        self.ident=str(uuid4())
        self.db.execute(recepciones.insert().values(id=self.ident,sede='cali',
            datos={'nombre':'Prueba','email':'test@example.org','documento':'123','telefono':'321'}))
        self.db.commit()
        t=ev.autorizar(self.ident,'cali',self.db)['token']
        b=BytesIO()
        Image.new('RGB',(20,20)).save(b,'PNG')
        self.c=ev.Captura(token=t,foto=b64encode(b.getvalue()).decode())

    def test_privacidad(self):
        d=pendientes('cali',0,self.db)['registros'][0]['datos']
        self.assertEqual(d,dict(nombre='Prueba',telefono='321'))
        with self.assertRaises(HTTPException):ev.acceso('instalador')

    def test_foto(self):
        for _ in range(2):ev.adjuntar(self.db,'cali',self.ident,self.c)
        self.assertEqual(len(ev.fotos(self.ident,Response(),-1,'cali',self.db)['fotos']),1)
        self.db.execute(recepciones.update().values(instalacion_id=10))
        with self.assertRaises(HTTPException):ev.adjuntar(self.db,'cali',self.ident,self.c)

    def test_limites_qr(self):
        with self.assertRaises(HTTPException):ev.adjuntar(self.db,'tunja',self.ident,self.c)
        with patch.object(ev,'time',return_value=10**11),self.assertRaises(HTTPException):
            ev.adjuntar(self.db,'cali',self.ident,self.c)
        with self.assertRaises(HTTPException):ev.imagen('archivo')
        ev.autorizar(self.ident,'cali',self.db)
        with self.assertRaises(HTTPException):ev.adjuntar(self.db,'cali',self.ident,self.c)

    def test_soporte(self):
        _seed_catalogos(self.db)
        self.db.execute(trabajadores.insert().values(id='uno',nombre='Instalador',email='uno@example.com',activo=True,aprobado_por='gerente'))
        self.db.commit()
        p=_payload()
        p.update(iniciar_proceso=True,pagos=[],detalles=p['detalles'][:1])
        result=guardar_registro(self.db,RegistroInstalacionCreate(**asignar_material(self.db,p)))
        ident=result.instalacion_id
        def pagar(medio):
            payload=PagosOperacion(revision=0,comprobante=self.c.foto,pagos=[dict(medio=medio,monto_cop=1000)])
            return guardar_pago_operacion(ident,payload,self.db,'test@example.org','cali')
        with self.assertRaises(HTTPException):pagar('efectivo')
        self.assertEqual(pagar('transferencia')['estado'],'en_proceso')
        with self.assertRaises(HTTPException):pagar('transferencia')
        self.assertEqual(ev.adjuntos(ident,Response(),'cali',self.db)['comprobantes'][0]['monto'],1000)
