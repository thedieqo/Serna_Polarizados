import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.api.v1 import mantenimiento as m
from app.core import auth, roles
from app.db.mantenimiento_tables import metadata, gerencia_config

class AccesoPrivado(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", execution_options={"schema_translate_map":{"public":None}})
        metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        mocked = patch("app.db.session.engine",engine)
        mocked.start()
        self.addCleanup(mocked.stop)
        self.owner = SimpleNamespace(email=roles.CUENTA_PRUEBAS,email_verified=True)
        self.other = SimpleNamespace(email="direccion@example.org",email_verified=True)
        self.settings = SimpleNamespace(admin_emails=[self.other.email])

    def test_global(self):
        data = auth.accesos_identidad(self.owner,self.settings)
        self.assertEqual(len(data["perfiles"]),6)
        for perfil in data["perfiles"]:
            self.assertEqual(len(perfil["sedes"]),len(roles.SEDES))

    def test_legacy(self):
        self.db.execute(gerencia_config.insert().values(id="actual",email=self.other.email,revision=1,updated_by="old"))
        self.db.commit()
        self.assertFalse(auth.accesos_identidad(self.other,self.settings)["perfiles"])
        for rol in roles.ROLES:
            self.assertFalse(auth.acceso_sede(self.other.email,rol,"el-carmen",self.settings))

    def test_delegate(self):
        def change(email,rev):
            return m.cambiar_gerencia(m.CambioGerencia(email=email,revision=rev,motivo="Prueba local de acceso"),self.owner,self.db)
        with self.assertRaises(HTTPException):
            m.autorizar(self.other)
        with self.assertRaises(HTTPException):
            change(self.owner.email,0)
        change(self.other.email.upper(),0)
        self.assertEqual(roles.roles_permitidos(self.other.email,self.settings),["gerencia"])
        self.assertFalse(auth.acceso_sede(self.other.email,"mantenimiento","el-carmen",self.settings))
        with self.assertRaises(HTTPException):
            change("otro@example.org",0)
        change("otro@example.org",1)
        self.assertFalse(roles.roles_permitidos(self.other.email,self.settings))
        self.assertFalse(change(None,2)["asignado"])
        self.assertFalse(roles.roles_permitidos("otro@example.org",self.settings))

    def test_denied(self):
        self.owner.email_verified=False
        with patch.object(auth,"auth_ready",return_value=True),patch.object(auth,"roles_permitidos",return_value=[]):
            for account in (self.owner,self.other):
                with self.assertRaises(HTTPException) as exc:
                    if account.email_verified:
                        asyncio.run(auth.get_current_identity(account,self.settings))
                    else:
                        asyncio.run(auth.identidad_verificada("Bearer test",SimpleNamespace(verify=lambda _:account),self.settings))
                self.assertEqual(exc.exception.status_code,403)
