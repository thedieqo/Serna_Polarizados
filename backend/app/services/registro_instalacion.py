from sqlalchemy import insert, select, update
from app.db.recepcion_tables import recepciones
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.catalogs import label_for
from datetime import datetime
from app.core.cobros import BOGOTA
from app.core.pricing import tarifas_aplicadas
from app.db.registro_tables import (
    clientes,
    instalacion_detalles,
    instalaciones,
    vehiculos,
)
from app.schemas.registro_instalacion import (
    DetalleVidrioInput,
    desglose_registro,
    RegistroInstalacionCreate,
    RegistroInstalacionResult,
)

CAMPO_LABELS = {
    "nombre": "nombre del propietario",
    "contacto": "contacto del propietario",
    "telefono": "teléfono del propietario",
    "email": "correo del propietario",
    "marca": "marca del vehículo",
    "descripcion": "descripción del vehículo",
}


class RegistroConflictError(Exception):
    def __init__(self, code: str, message: str, fields: list[str] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.fields = fields or []


def _normal(value: object) -> str | None:
    if value is None:
        return None
    normalized = str(value).strip().casefold()
    return normalized or None


def _same(existing: object, incoming: object) -> bool:
    return _normal(existing) == _normal(incoming)


def _resolve_cliente(db: Session, payload: RegistroInstalacionCreate) -> tuple[int, bool]:
    fila = db.execute(
        select(clientes).where(clientes.c.documento == payload.cliente.documento)
    ).mappings().first()
    if fila is None:
        resultado = db.execute(
            insert(clientes).values(
                documento=payload.cliente.documento,
                nombre=payload.cliente.nombre,
                contacto=payload.cliente.contacto or "",
                telefono=payload.cliente.telefono,
                email=payload.cliente.email,
            )
        )
        return resultado.inserted_primary_key[0], False

    conflictos = []
    if not _same(fila["nombre"], payload.cliente.nombre):
        conflictos.append(CAMPO_LABELS["nombre"])
    if not _same(fila["email"], payload.cliente.email):
        conflictos.append(CAMPO_LABELS["email"])

    telefono = _normal(payload.cliente.telefono or payload.cliente.contacto)
    telefonos_existentes = {
        _normal(fila["telefono"]),
        _normal(fila["contacto"]),
    }
    if telefono is not None and telefono not in telefonos_existentes:
        conflictos.append(CAMPO_LABELS["telefono"])
    if telefono is None and any(item is not None for item in telefonos_existentes):
        conflictos.append(CAMPO_LABELS["telefono"])
    if conflictos:
        raise RegistroConflictError(
            "DATOS_CLIENTE_DIFERENTES",
            "El documento pertenece a un registro con datos diferentes",
            conflictos,
        )
    return fila["id"], True


def _resolve_vehiculo(
    db: Session, payload: RegistroInstalacionCreate, cliente_id: int
) -> tuple[int, bool]:
    fila = db.execute(
        select(vehiculos).where(vehiculos.c.placa == payload.vehiculo.placa)
    ).mappings().first()
    if fila is None:
        resultado = db.execute(
            insert(vehiculos).values(
                placa=payload.vehiculo.placa,
                descripcion=payload.vehiculo.descripcion,
                cliente_id=cliente_id,
                marca=payload.vehiculo.marca,
            )
        )
        return resultado.inserted_primary_key[0], False

    documento_previo = db.scalar(select(clientes.c.documento).where(clientes.c.id == fila["cliente_id"]))
    if (documento_previo or "").startswith("SIN-DOCUMENTO-GARANTIA:"):
        # Completa la identidad pendiente de una garantía histórica al registrar una venta real.
        db.execute(update(vehiculos).where(vehiculos.c.id == fila["id"]).values(
            cliente_id=cliente_id, marca=payload.vehiculo.marca,
            descripcion=payload.vehiculo.descripcion,
        ))
        return fila["id"], True

    if fila["cliente_id"] != cliente_id:
        raise RegistroConflictError(
            "VEHICULO_PERTENECE_A_OTRO_CLIENTE",
            "La placa pertenece a un propietario diferente",
            ["propietario del vehículo"],
        )

    conflictos = []
    for campo, valor in (
        ("marca", payload.vehiculo.marca),
        ("descripcion", payload.vehiculo.descripcion),
    ):
        if not _same(fila[campo], valor):
            conflictos.append(CAMPO_LABELS[campo])
    if conflictos:
        raise RegistroConflictError(
            "DATOS_VEHICULO_DIFERENTES",
            "La placa pertenece a un registro con datos diferentes",
            conflictos,
        )
    return fila["id"], True


def _zonas(detalles: list[DetalleVidrioInput]) -> list[dict[str, str | None]]:
    return [
        {
            "vidrio": label_for("vidrios", detalle.vidrio_id),
            "panel": detalle.panel.title() if detalle.panel else None,
            "tecnologia": label_for("tecnologias", detalle.tecnologia_id) + (" + película de seguridad" if detalle.pelicula_seguridad else ""),
            "opacidad": label_for("opacidades", detalle.opacidad_id),
        }
        for detalle in detalles
    ]


def _asignaciones(detalles: list[DetalleVidrioInput], nombres=None) -> list[dict[str, str | None]]:
    return [
        {
            "vidrio": label_for("vidrios", detalle.vidrio_id),
            "panel": detalle.panel.title() if detalle.panel else None,
            "instalador": label_for("instaladores", detalle.instalador_id, nombres),
        }
        for detalle in detalles
    ]


def _insert_instalacion(
    db: Session, payload: RegistroInstalacionCreate, vehiculo_id: int, referido=None, nombres=None
) -> tuple[int, dict]:
    desglose = desglose_registro(payload, nombres)
    desglose['ejecucion_version'] = 1
    desglose['flujo_proceso'] = payload.iniciar_proceso
    desglose['revision_pagos'] = 0
    desglose['plan_vidrios'] = [d.model_dump() for d in payload.detalles]
    desglose['mano_obra_estimada'] = desglose.get('mano_obra', [])
    desglose['mano_obra'] = []
    if referido:
        desglose['cobro']['referido'] = referido
    valores = {
        "vehiculo_id": vehiculo_id,
        "tipo_servicio": "ambos" if any(d.pelicula_seguridad for d in payload.detalles) else "polarizado",
        "opacidad": None,
        "zonas": _zonas(payload.detalles),
        "asignaciones_instaladores": _asignaciones(payload.detalles, nombres),
        "retiro_material_anterior": payload.retiro_material_anterior,
        "observaciones": payload.observaciones,
        "estado": "en_proceso" if payload.iniciar_proceso else payload.estado,
        "tipo_factura": payload.tipo_factura,
        "desglose_precios": desglose,
        "tarifas_aplicadas": tarifas_aplicadas(desglose, payload.detalles),
        "moneda": desglose["moneda"],
        "precio_estado": desglose["estado"],
        "precio_total_cop": desglose["total_cop"],
    }
    if payload.fecha is not None:
        valores["fecha"] = payload.fecha
    resultado = db.execute(insert(instalaciones).values(**valores))
    return resultado.inserted_primary_key[0], desglose


def _insert_detalles(
    db: Session, instalacion_id: int, detalles: list[DetalleVidrioInput]
) -> int:
    valores = [
        {
            "instalacion_id": instalacion_id,
            "vidrio_id": detalle.vidrio_id,
            "panel": detalle.panel,
            "tecnologia_id": detalle.tecnologia_id,
            "opacidad_id": detalle.opacidad_id,
            "instalador_id": detalle.instalador_id,
        }
        for detalle in detalles
    ]
    if valores:
        db.execute(insert(instalacion_detalles), valores)
    return len(valores)


def _map_integrity_error(exc: IntegrityError) -> RegistroConflictError:
    original = exc.orig
    pgcode = getattr(original, "pgcode", None)
    diag = getattr(original, "diag", None)
    constraint = getattr(diag, "constraint_name", None) or ""
    mensaje = str(original).casefold()

    if pgcode == "23505" or "unique" in mensaje or "duplicate" in mensaje:
        if "cliente" in constraint or "documento" in constraint:
            detalle = "Otro registro creó el documento del propietario"
        elif "vehiculo" in constraint or "placa" in constraint:
            detalle = "Otro registro creó la placa del vehículo"
        elif "vidrio" in constraint or "panel" in constraint:
            detalle = "Otro registro guardó un vidrio o panel de esta instalación"
        else:
            detalle = "Otro registro creó un valor único"
        return RegistroConflictError("DUPLICADO_CONCURRENTE", detalle)
    if pgcode in ("23503", "23514") or "foreign key" in mensaje or "check" in mensaje:
        return RegistroConflictError(
            "RESTRICCION_NO_CUMPLIDA",
            "Los datos no cumplen una restricción de la base de datos",
        )
    return RegistroConflictError(
        "ERROR_DE_INTEGRIDAD", "No fue posible guardar la instalación"
    )


def guardar_registro(
    db: Session, payload: RegistroInstalacionCreate, *, sede=None
) -> RegistroInstalacionResult:
    if payload.fecha is None:
        payload = payload.model_copy(update={'fecha': datetime.now(BOGOTA)})
    from app.services.asignacion import validar
    nombres = validar(db,sede,payload.detalles,persistir=True) if sede else None
    cobro = desglose_registro(payload, nombres)['cobro']
    if cobro['total_cop'] is None or (cobro['saldo_cop'] != 0 and not payload.iniciar_proceso):
        raise RegistroConflictError('PAGO_INCOMPLETO', 'Registra el pago completo del valor final antes de guardar')
    try:
        recepcion = None
        if payload.recepcion_id:
            recepcion = db.execute(select(recepciones).where(recepciones.c.id == payload.recepcion_id, recepciones.c.sede == sede).with_for_update()).mappings().first()
            if not recepcion or recepcion['instalacion_id'] is not None:
                raise RegistroConflictError('RECEPCION_NO_DISPONIBLE','La recepción ya fue registrada o no pertenece a esta sede')
            original = recepcion['datos']
            if original.get('tipo')=='garantia':raise RegistroConflictError('RECEPCION_GARANTIA','Asigna esta solicitud desde el formulario de garantías.')
            soportados = {'Polarizado High definition','Película High definition','Polarizado Ultra Hd','Película Ultra Hd','Polarizado Color Stable 3M','Película Color Stable 3M','Polarizado Ceramic IR 3M','Película Ceramic IR 3M'}
            if (payload.cliente.nombre != original['nombre'] or payload.cliente.documento != original['documento'] or not _same(payload.cliente.email, original['email']) or not _same(payload.cliente.telefono, original.get('telefono')) or (payload.cliente.contacto is not None and not _same(payload.cliente.contacto, original.get('telefono'))) or bool(payload.vehiculo.descripcion) or payload.vehiculo.placa != original['placa'] or payload.vehiculo.marca != original['vehiculo']):
                raise RegistroConflictError('DATOS_CLIENTE','Los datos enviados por el cliente deben conservarse')
        referido = None
        if payload.tipo_descuento == 'referido':
            from app.services.referidos import consultar_referido
            referido = consultar_referido(db, payload.referido_placa, bloquear=True,
                                          documento_receptor=payload.cliente.documento)
            if not referido['disponible']:
                raise RegistroConflictError('REFERIDO_NO_DISPONIBLE', referido['motivo'])
        cliente_id, cliente_reutilizado = _resolve_cliente(db, payload)
        vehiculo_id, vehiculo_reutilizado = _resolve_vehiculo(db, payload, cliente_id)
        instalacion_id, desglose = _insert_instalacion(db, payload, vehiculo_id, referido, nombres)
        detalles_guardados = _insert_detalles(db, instalacion_id, payload.detalles)
        if recepcion:
            desglose['recepcion_cliente'] = recepcion['datos']
            desglose['orden_servicio'] = not bool(payload.detalles)
            productos = original['productos']
            tiene_polarizado = any(p.startswith('Polarizado ') for p in productos)
            tiene_pelicula = any(p.startswith('Película ') for p in productos)
            tipo = 'ambos' if tiene_polarizado and tiene_pelicula else 'polarizado' if tiene_polarizado else 'pelicula_seguridad' if tiene_pelicula else 'otros'
            db.execute(update(instalaciones).where(instalaciones.c.id==instalacion_id).values(tipo_servicio=tipo))
            desglose['servicios_adicionales'] = [{'producto':p,'estado':'pendiente_ejecucion','honorarios_cop':None,'consumo':None} for p in original['productos'] if p not in soportados]
            db.execute(update(instalaciones).where(instalaciones.c.id==instalacion_id).values(desglose_precios=desglose))
            db.execute(update(recepciones).where(recepciones.c.id==payload.recepcion_id).values(instalacion_id=instalacion_id))
        db.flush()
    except RegistroConflictError:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        raise _map_integrity_error(exc) from exc
    except Exception:
        db.rollback()
        raise

    db.commit()
    return RegistroInstalacionResult(
        instalacion_id=instalacion_id,
        cliente_id=cliente_id,
        vehiculo_id=vehiculo_id,
        cliente_reutilizado=cliente_reutilizado,
        vehiculo_reutilizado=vehiculo_reutilizado,
        detalles_guardados=detalles_guardados,
        desglose=desglose,
    )
