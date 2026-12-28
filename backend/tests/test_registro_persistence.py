from unittest import TestCase
from uuid import uuid4
from unittest.mock import patch

import app.api.v1.instalaciones as instalaciones_api
from pydantic import ValidationError
from fastapi import HTTPException
from sqlalchemy import create_engine, event, func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.instalaciones import create_registro
from app.db.registro_tables import (
    catalogo_instaladores,
    catalogo_opacidades_polarizado,
    catalogo_tecnologias_polarizado,
    catalogo_tipos_factura,
    catalogo_vidrios_polarizado,
    clientes,
    instalacion_detalles,
    instalaciones,
    metadata,
    vehiculos,
)
from app.schemas.registro_instalacion import RegistroInstalacionCreate
from app.services.registro_instalacion import (
    RegistroConflictError,
    _map_integrity_error,
    guardar_registro,
)


def _payload() -> dict:
    return {
        "cliente": {
            "documento": "CC-100",
            "nombre": "Propietario Ejemplo",
            "contacto": "3001234567",
            "telefono": "3001234567",
            "email": "prop@example.com",
        },
        "vehiculo": {
            "vehiculo_id": None,
            "placa": "ABC123",
            "marca": "Toyota",
            "descripcion": "Corolla 2020",
        },
        "tipo_factura": "electronica",
        "fecha": None,
        "retiro_material_anterior": True,
        "observaciones": "Instalación de prueba",
        "estado": "programado",
        "pagos": [{"medio": "efectivo", "monto_cop": 1450000}],
        "detalles": [
            {
                "vidrio_id": "parabrisas",
                "panel": None,
                "tecnologia_id": "ultra_hd",
                "opacidad_id": "35",
                "instalador_id": "daniel_mira",
            },
            {
                "vidrio_id": "laterales_delanteros",
                "panel": None,
                "tecnologia_id": "ceramic_ir",
                "opacidad_id": "20",
                "instalador_id": "joseth_mora",
            },
            {
                "vidrio_id": "laterales_traseros",
                "panel": None,
                "tecnologia_id": "ceramic_ir",
                "opacidad_id": "20",
                "instalador_id": "joseth_mora",
            },
        ],
    }



def asignar_material(db: Session, data: dict) -> dict:
    from app.db.registro_tables import material_piezas
    for d in data.get('detalles', []):
        sku = f"{d['tecnologia_id']}:{d['opacidad_id']}:{'pelicula_seguridad' if d.get('pelicula_seguridad') else 'polarizado'}"
        d.setdefault('material_sku', sku)
        if not d.get('pieza_id'):
            pieza = db.execute(select(material_piezas.c.id).where(material_piezas.c.sku==sku, material_piezas.c.estado.in_(['exhibida','exhibido']))).scalar()
            if pieza: d['pieza_id'] = pieza
    return data
def _pieza_id(db: Session, sku: str) -> str:
    from app.db.registro_tables import material_piezas
    return db.execute(select(material_piezas.c.id).where(material_piezas.c.sku == sku, material_piezas.c.estado.in_(['exhibida','exhibido']))).scalar_one()


def _seed_catalogos(db: Session) -> None:
    from app.services.inventario import inicializar
    from app.services import materiales
    inicializar(db)
    from app.db.registro_tables import inventario, material_piezas
    from sqlalchemy import update, insert
    db.execute(update(inventario).values(disponible_cm=20000))
    from app.db.registro_tables import material_ingresos
    db.execute(insert(material_ingresos).values(id='seed',datos={'seed':True},creado_por='test'))
    db.flush()
    for row in db.execute(select(inventario.c.sku)).scalars().all():
        existente = db.execute(select(material_piezas.c.id).where(material_piezas.c.sku==row, material_piezas.c.estado.in_(['exhibida','exhibido']))).first()
        if not existente:
            db.execute(insert(material_piezas).values(id=str(uuid4()),ingreso_id='seed',sku=row,caja=1,parte=1,ancho_mm=1524,inicial_cm=1828,saldo_cm=1828,estado='exhibido',revision=1))
    db.execute(
        insert(catalogo_tecnologias_polarizado),
        [
            {"id": "high_definition_premium", "label": "High Definition Premium"},
            {"id": "ultra_hd", "label": "Ultra HD"},
            {"id": "color_stable", "label": "Color Stable"},
            {"id": "ceramic_ir", "label": "Ceramic IR"},
        ],
    )
    db.execute(
        insert(catalogo_opacidades_polarizado),
        [
            {"id": "5", "label": "5 %"},
            {"id": "20", "label": "20 %"},
            {"id": "35", "label": "35 %"},
        ],
    )
    db.execute(
        insert(catalogo_instaladores),
        [
            {"id": "daniel_mira", "label": "Daniel Mira"},
            {"id": "joseth_mora", "label": "Joseth Mora"},
        ],
    )
    db.execute(
        insert(catalogo_tipos_factura),
        [
            {"id": "normal", "label": "Normal"},
            {"id": "electronica", "label": "Electrónica"},
        ],
    )
    db.execute(
        insert(catalogo_vidrios_polarizado),
        [
            {"id": "parabrisas", "label": "Parabrisas"},
            {"id": "sunroof_doble", "label": "Techo solar doble"},
            {"id": "laterales_delanteros", "label": "Laterales delanteros"},
            {"id": "laterales_traseros", "label": "Laterales traseros"},
        ],
    )
    db.commit()


class RegistroPersistenceTests(TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(self.engine, "connect")
        def _enable_foreign_keys(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        metadata.create_all(self.engine)
        self.Session = sessionmaker(
            bind=self.engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
        with self.Session() as db:
            _seed_catalogos(db)

    def tearDown(self):
        self.engine.dispose()

    def _guardar(self, data=None):
        raw = data or _payload()
        with self.Session() as db:
            for d in raw['detalles']:
                sku = f"{d['tecnologia_id']}:{d['opacidad_id']}:{'pelicula_seguridad' if d.get('pelicula_seguridad') else 'polarizado'}"
                d.setdefault('pieza_id', _pieza_id(db, sku))
                d.setdefault('material_sku', sku)
        payload = RegistroInstalacionCreate(**raw)
        with self.Session() as db:
            return guardar_registro(db, payload)

    def _count(self, tabla) -> int:
        with self.Session() as db:
            return db.execute(select(func.count()).select_from(tabla)).scalar_one()

    def test_venta_no_descontara_material_ni_devenga_mano_obra(self):
        from sqlalchemy import update
        from app.db.registro_tables import inventario
        with self.Session() as db:
            db.execute(update(inventario).values(disponible_cm=1))
            db.commit()
        resultado = self._guardar()
        self.assertEqual(resultado.desglose.mano_obra, [])
        with self.Session() as db:
            self.assertEqual(set(db.execute(select(inventario.c.disponible_cm)).scalars()), {1})

    def test_pago_y_detalle_se_conservan_al_volver_a_consultar(self):
        from app.crud.instalacion import get_detalle
        from app.services.ventas import resumen_ventas
        data = _payload()
        data.update(fecha='2026-11-20T15:00:00Z', tipo_descuento='agenda',
                    motivo_descuento='Convenio', pagos=[
                        {'medio':'efectivo','monto_cop':305000},
                        {'medio':'transferencia','monto_cop':1000000}])
        resultado = self._guardar(data)
        with self.Session() as db:
            detalle = get_detalle(db, resultado.instalacion_id)
            self.assertEqual(detalle.cliente_telefono, '3001234567')
            self.assertEqual(detalle.cliente_email, 'prop@example.com')
            self.assertEqual(detalle.vehiculo_marca, 'Toyota')
            self.assertEqual(detalle.precio_total_cop, 1305000)
            self.assertEqual(detalle.desglose_precios['cobro']['pagado_cop'], 1305000)
            self.assertEqual(detalle.desglose_precios['garantia']['anos'], 15)
            reporte = resumen_ventas(db, 2026, 11, 'segunda')
            self.assertEqual(reporte['totales']['ventas_cop'], 1305000)
            self.assertEqual(reporte['totales']['administrador_cop'], 26100)
            self.assertEqual(reporte['totales']['instaladores_cop'], 0)

    def test_pago_parcial_en_proceso_se_guarda_con_saldo(self):
        data = _payload()
        data['iniciar_proceso'] = True
        data['pagos'][0]['monto_cop'] = 100000
        resultado = self._guardar(data)
        self.assertGreater(resultado.desglose.cobro['saldo_cop'], 0)
        self.assertLess(resultado.desglose.cobro['pagado_cop'], resultado.desglose.cobro['total_cop'])

    def test_sunroof_doble_pagado_guarda_dos_paneles_y_dos_honorarios(self):
        data = _payload()
        data['pagos'] = [{'medio':'tarjeta_credito','monto_cop':700000}]
        data['detalles'] = [dict(data['detalles'][0], vidrio_id='sunroof_doble', panel=panel)
                            for panel in ('delantero','trasero')]
        resultado = self._guardar(data)
        self.assertEqual(resultado.desglose.total_cop, 700000)
        self.assertEqual(resultado.detalles_guardados, 2)
        self.assertEqual(sum(m['valor_cop'] for m in resultado.desglose.mano_obra),0)

    def test_guarda_registro_completo_y_respeta_columnas_historicas(self):
        resultado = self._guardar()

        self.assertEqual(resultado.cliente_reutilizado, False)
        self.assertEqual(resultado.vehiculo_reutilizado, False)
        self.assertEqual(resultado.detalles_guardados, 3)
        self.assertEqual(resultado.desglose.estado, "definido")
        self.assertEqual(resultado.desglose.total_cop, 1450000)
        self.assertEqual(self._count(clientes), 1)
        self.assertEqual(self._count(vehiculos), 1)
        self.assertEqual(self._count(instalaciones), 1)
        self.assertEqual(self._count(instalacion_detalles), 3)

        with self.Session() as db:
            instalacion = db.execute(select(instalaciones)).mappings().one()
            self.assertEqual(instalacion["tipo_servicio"], "polarizado")
            self.assertEqual(instalacion["tipo_factura"], "electronica")
            self.assertEqual(instalacion["estado"], "programado")
            self.assertEqual(instalacion["zonas"][0]["vidrio"], "Parabrisas")
            self.assertEqual(instalacion["zonas"][2]["vidrio"], "Laterales traseros")
            self.assertEqual(
                instalacion["asignaciones_instaladores"][0]["instalador"],
                "Daniel Mira",
            )
            self.assertEqual(instalacion["moneda"], "COP")
            self.assertEqual(instalacion["precio_estado"], "definido")
            self.assertEqual(instalacion["precio_total_cop"], 1450000)
            self.assertEqual(instalacion["desglose_precios"]["estado"], "definido")
            self.assertEqual(
                instalacion["tarifas_aplicadas"]["version"], "2026-11-20"
            )

    def test_reutiliza_cliente_y_vehiculo_por_documento_y_placa(self):
        with self.Session() as db:
            cliente = db.execute(
                insert(clientes).values(
                    documento="CC-100",
                    nombre="  PROPIETARIO EJEMPLO ",
                    contacto="3001234567",
                    telefono="3001234567",
                    email="PROP@EXAMPLE.COM",
                )
            ).inserted_primary_key[0]
            db.execute(
                insert(vehiculos).values(
                    placa="ABC123",
                    descripcion="Corolla 2020",
                    cliente_id=cliente,
                    marca="  Toyota ",
                )
            )
            db.commit()

        resultado = self._guardar()

        self.assertEqual(resultado.cliente_reutilizado, True)
        self.assertEqual(resultado.vehiculo_reutilizado, True)
        self.assertEqual(self._count(clientes), 1)
        self.assertEqual(self._count(vehiculos), 1)
        self.assertEqual(self._count(instalaciones), 1)

    def test_conflicto_cuando_vehiculo_pertenece_a_otro_propietario(self):
        with self.Session() as db:
            cliente_uno = db.execute(
                insert(clientes).values(
                    documento="CC-100",
                    nombre="Propietario Ejemplo",
                    contacto="3001234567",
                    telefono="3001234567",
                    email="prop@example.com",
                )
            ).inserted_primary_key[0]
            cliente_dos = db.execute(
                insert(clientes).values(
                    documento="CC-200",
                    nombre="Otro Propietario",
                    contacto="3009999999",
                    telefono="3009999999",
                    email="otro@example.com",
                )
            ).inserted_primary_key[0]
            db.execute(
                insert(vehiculos).values(
                    placa="ABC123",
                    descripcion="Corolla 2020",
                    cliente_id=cliente_dos,
                    marca="Toyota",
                )
            )
            db.commit()
            self.assertIsNotNone(cliente_uno)

        with self.assertRaises(RegistroConflictError) as contexto:
            self._guardar()

        self.assertEqual(contexto.exception.code, "VEHICULO_PERTENECE_A_OTRO_CLIENTE")
        self.assertEqual(self._count(instalaciones), 0)

    def test_conflicto_cuanto_cliente_tiene_datos_diferentes(self):
        with self.Session() as db:
            db.execute(
                insert(clientes).values(
                    documento="CC-100",
                    nombre="Nombre Distinto",
                    contacto="3001234567",
                    telefono="3001234567",
                    email="prop@example.com",
                )
            )
            db.commit()

        with self.assertRaises(RegistroConflictError) as contexto:
            self._guardar()

        self.assertEqual(contexto.exception.code, "DATOS_CLIENTE_DIFERENTES")
        self.assertIn("nombre del propietario", contexto.exception.fields)
        self.assertEqual(self._count(instalaciones), 0)

    def test_conflicto_cuando_vehiculo_tiene_datos_diferentes(self):
        with self.Session() as db:
            cliente = db.execute(
                insert(clientes).values(
                    documento="CC-100",
                    nombre="Propietario Ejemplo",
                    contacto="3001234567",
                    telefono="3001234567",
                    email="prop@example.com",
                )
            ).inserted_primary_key[0]
            db.execute(
                insert(vehiculos).values(
                    placa="ABC123",
                    descripcion="Corolla 2020",
                    cliente_id=cliente,
                    marca="Mazda",
                )
            )
            db.commit()

        with self.assertRaises(RegistroConflictError) as contexto:
            self._guardar()

        self.assertEqual(contexto.exception.code, "DATOS_VEHICULO_DIFERENTES")
        self.assertIn("marca del vehículo", contexto.exception.fields)
        self.assertEqual(self._count(instalaciones), 0)

    def test_rollback_completo_si_falla_detalle(self):
        with patch(
            "app.services.registro_instalacion._insert_detalles",
            side_effect=RuntimeError("fallo controlado"),
        ):
            with self.assertRaises(RuntimeError):
                self._guardar()

        self.assertEqual(self._count(clientes), 0)
        self.assertEqual(self._count(vehiculos), 0)
        self.assertEqual(self._count(instalaciones), 0)
        self.assertEqual(self._count(instalacion_detalles), 0)

    def test_duplicado_concurrente_se_mapea_a_conflicto(self):
        class FakeDiag:
            constraint_name = "clientes_documento_key"

        class FakeOriginal:
            pgcode = "23505"
            diag = FakeDiag()

        def __str__(self):
            return "duplicate key value violates unique constraint"

        original = FakeOriginal()
        error = IntegrityError("INSERT", {}, original)
        error.orig = original

        mapeado = _map_integrity_error(error)

        self.assertEqual(mapeado.code, "DUPLICADO_CONCURRENTE")
        self.assertIn("documento", mapeado.message)

    def test_endpoint_escritura_cerrado_por_defecto(self):
        payload = RegistroInstalacionCreate(**_payload())

        with self.assertRaises(HTTPException) as contexto, patch.object(
            instalaciones_api.settings, "REGISTRO_WRITE_ENABLED", False
        ):
            create_registro(payload, db=None, administrador="admin@example.com")

        self.assertEqual(contexto.exception.status_code, 503)
        self.assertEqual(
            contexto.exception.detail["code"], "ESCRITURA_NO_HABILITADA"
        )

    def test_no_acepta_identidad_ni_correo_del_frontend(self):
        data = _payload()
        data["admin_email"] = "atacante@example.com"
        data["cliente"]["user_id"] = "auth0|123"

        with self.assertRaises(ValidationError):
            RegistroInstalacionCreate(**data)
