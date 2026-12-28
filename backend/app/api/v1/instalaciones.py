from datetime import date
"""
Endpoints API v1 para Instalaciones - T-008.2.6
===============================================

Endpoints para gestión de instalaciones
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from typing import List, Optional

from app.core.auth import require_admin_identity, require_write_access, require_sede
from app.core.catalogs import catalogos_response
from app.core.config import settings
from app.db.schema_status import get_schema_status
from app.db.session import get_db
from app.schemas.garantia import NovedadGarantiaCreate, NovedadGarantiaRead
from app.schemas.instalacion import (
    HistorialResponse,
    InstalacionCreate,
    InstalacionDetalleRead,
    InstalacionRead,
)
from app.schemas.registro_instalacion import (
    CatalogosResponse,
    RegistroInstalacionCreate,
    RegistroInstalacionPreview,
    RegistroInstalacionResult,
    SchemaStatusResponse,
    build_preview,
)
from app.services.garantias import GarantiaError, guardar_novedad
from app.services.registro_instalacion import (
    RegistroConflictError,
    guardar_registro,
)
from app import crud

router = APIRouter(prefix="/instalaciones", tags=["Instalaciones"])


@router.get("/catalogos", response_model=CatalogosResponse)
def read_catalogos(db: Session = Depends(get_db), sede: str = Depends(require_sede)):
    from app.services.asignacion import disponibles
    from app.services.materiales import piezas_exhibidas
    return dict(catalogos_response(), instaladores=disponibles(db,sede), piezas_exhibidas=piezas_exhibidas(db))


@router.get("/schema-status", response_model=SchemaStatusResponse)
def read_schema_status():
    return get_schema_status()


@router.post("/preview", response_model=RegistroInstalacionPreview)
def preview_registro(payload: RegistroInstalacionCreate, db: Session = Depends(get_db), sede: str = Depends(require_sede)):
    from app.services.asignacion import validar
    nombres=validar(db,sede,payload.detalles) if isinstance(sede,str) else None
    preview = build_preview(payload,nombres)
    estado = get_schema_status()
    preview.guardado_habilitado = estado["save_enabled"]
    preview.motivos = list(estado["reasons"])
    cobro = preview.desglose.cobro
    if cobro['total_cop'] is None:
        preview.guardado_habilitado = False
        preview.motivos.append('Hay precios pendientes de definir')
    elif cobro['saldo_cop'] != 0 and not payload.iniciar_proceso:
        preview.guardado_habilitado = False
        preview.motivos.append(f"Falta registrar ${cobro['saldo_cop']:,} COP en medios de pago")
    if payload.tipo_descuento == 'referido':
        from app.services.referidos import consultar_referido
        referido = consultar_referido(db, payload.referido_placa, documento_receptor=payload.cliente.documento)
        preview.desglose.cobro['referido'] = referido
        if not referido['disponible']:
            preview.guardado_habilitado = False
            preview.motivos.append(referido['motivo'])
    return preview


@router.post(
    "/registro",
    response_model=RegistroInstalacionResult,
    status_code=status.HTTP_201_CREATED,
)
def create_registro(
    payload: RegistroInstalacionCreate,
    db: Session = Depends(get_db),
    administrador: str = Depends(require_admin_identity),
    sede: str = Depends(require_sede),
):
    require_write_access(settings)
    try:
        db.info["vendedor"]=administrador
        return guardar_registro(db, payload, sede=sede)
    except RegistroConflictError as exc:
        detail = {"code": exc.code, "message": exc.message}
        if exc.fields:
            detail["fields"] = exc.fields
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail) from exc


@router.get("/historial", response_model=HistorialResponse)
def read_historial(
    solo_completadas: bool = False,
    q: Optional[str] = Query(default=None, max_length=100),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return crud.instalacion.get_historial(db, q=q, skip=skip, limit=limit, solo_completadas=solo_completadas)


@router.get("/referidos/{placa}")
def read_referido(placa: str, db: Session = Depends(get_db)):
    from app.services.referidos import consultar_referido
    return consultar_referido(db, placa)


@router.get("/ventas/resumen")
def read_ventas(anio: int = Query(ge=2000, le=2100), mes: int = Query(ge=1, le=12), corte: str = Query(default="mes", pattern="^(mes|primera|segunda)$"), db: Session = Depends(get_db), sede: str = Depends(require_sede), instaladores_desde: date | None = None, instaladores_hasta: date | None = None):
    from app.services.ventas import resumen_ventas
    reporte = resumen_ventas(db, anio, mes, corte)
    if (instaladores_desde is None) != (instaladores_hasta is None):
        raise HTTPException(422,'Indica ambas fechas del corte de instaladores')
    if instaladores_desde is None and sede=='el-carmen' and (anio,mes)==(2026,12):
        instaladores_desde,instaladores_hasta=date(2026,11,30),date(2026,12,14)
    if instaladores_desde is not None:
        if instaladores_hasta < instaladores_desde or (instaladores_hasta-instaladores_desde).days>366:
            raise HTTPException(422,'El corte debe ser de hasta un año y terminar después de su inicio')
        honorarios=resumen_ventas(db,anio,mes,'mes',intervalo=(instaladores_desde,instaladores_hasta),por_instalacion=True)
        reporte['instaladores']=honorarios['instaladores']
        reporte['totales']['instaladores_cop']=honorarios['totales']['instaladores_cop']
        reporte['corte_instaladores']={'desde':instaladores_desde,'hasta':instaladores_hasta,'por_instalacion':True}
    reporte['acumulado_mes'] = resumen_ventas(db, anio, mes, 'mes', acumulado=True)
    return reporte


@router.get("/{instalacion_id}/detalle", response_model=InstalacionDetalleRead)
def read_detalle(instalacion_id: int, db: Session = Depends(get_db)):
    detalle = crud.instalacion.get_detalle(db, instalacion_id=instalacion_id)
    if detalle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Instalación no encontrada",
        )
    return detalle


@router.post(
    "/{instalacion_id}/novedades",
    response_model=NovedadGarantiaRead,
    status_code=status.HTTP_201_CREATED,
)
def create_novedad_garantia(
    instalacion_id: int,
    payload: NovedadGarantiaCreate,
    db: Session = Depends(get_db),
    administrador: str = Depends(require_admin_identity),
    sede: str = Depends(require_sede),
):
    require_write_access(settings)
    if payload.instalacion_id != instalacion_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La instalación del cuerpo no coincide con la ruta",
        )
    try:
        return guardar_novedad(db, payload, administrador)
    except GarantiaError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


@router.post("/", response_model=InstalacionRead, status_code=status.HTTP_201_CREATED)
def create_instalacion(instalacion: InstalacionCreate, db: Session = Depends(get_db)):
    raise HTTPException(status_code=410, detail='Utiliza el formulario de nueva instalación para registrar pagos y consumo de material.')


@router.get("/", response_model=List[InstalacionRead])
def read_instalaciones(
    skip: int = 0,
    limit: int = 100,
    vehiculo_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    if vehiculo_id is not None:
        return crud.instalacion.get_instalaciones_by_vehiculo(db, vehiculo_id=vehiculo_id)
    return crud.instalacion.get_instalaciones(db, skip=skip, limit=limit)


@router.get("/{instalacion_id}", response_model=InstalacionRead)
def read_instalacion(instalacion_id: int, db: Session = Depends(get_db)):
    db_instalacion = crud.instalacion.get_instalacion(db, instalacion_id=instalacion_id)
    if db_instalacion is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Instalación no encontrada",
        )
    return db_instalacion

# Operación diaria: no se ocultan los trabajos pendientes por falta de pago.
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, update, and_, not_, or_
from app.db.registro_tables import instalaciones as tabla_instalaciones, vehiculos as tabla_vehiculos, clientes as tabla_clientes
from app.services.proceso import pendientes_orden
from app.schemas.registro_instalacion import PagoInput
from app.core.cobros import calcular_cobro
from datetime import datetime, timezone

@router.get('/operacion/en-proceso', dependencies=[Depends(require_admin_identity)])
def en_proceso(offset:int=Query(0,ge=0),db:Session=Depends(get_db)):
 completa=and_(tabla_instalaciones.c.estado=='finalizado',tabla_instalaciones.c.desglose_precios['cobro']['saldo_cop'].as_integer()==0)
 q=select(tabla_instalaciones,tabla_vehiculos.c.placa,tabla_clientes.c.nombre).join(tabla_vehiculos,tabla_vehiculos.c.id==tabla_instalaciones.c.vehiculo_id).join(tabla_clientes,tabla_clientes.c.id==tabla_vehiculos.c.cliente_id).where(tabla_instalaciones.c.estado!='anulado',or_(not_(completa),tabla_instalaciones.c.desglose_precios['cobro']['saldo_cop'].as_integer().is_(None))).order_by(tabla_instalaciones.c.fecha.desc(),tabla_instalaciones.c.id.desc()).offset(offset).limit(21)
 filas=db.execute(q).mappings().all()
 return {'hay_mas':len(filas)>20,'registros':[{'garantia':bool((v['desglose_precios'] or {}).get('orden_garantia')),'id':v['id'],'placa':v['placa'],'nombre':v['nombre'],'cobro':(v['desglose_precios'] or {}).get('cobro',{}),'revision':(v['desglose_precios'] or {}).get('revision_pagos',0),'pendientes':pendientes_orden(db,v)} for v in filas[:20]]}

class PagosOperacion(BaseModel):
 comprobante:str|None=Field(default=None,max_length=1200000)
 model_config=ConfigDict(extra='forbid')
 revision:int=Field(ge=0)
 pagos:list[PagoInput]=Field(min_length=1,max_length=20)

@router.put('/operacion/{ident}/pagos',dependencies=[Depends(require_write_access)])
def guardar_pago_operacion(ident:int,payload:PagosOperacion,db:Session=Depends(get_db),actor:str=Depends(require_admin_identity),sede=Depends(require_sede)):
 v=db.execute(select(tabla_instalaciones).where(tabla_instalaciones.c.id==ident).with_for_update()).mappings().first()
 if not v:raise HTTPException(404,'Instalación no encontrada en esta sede.')
 if v['estado'] in ('anulado','finalizado'):raise HTTPException(409,'La instalación ya está cerrada.')
 d=dict(v['desglose_precios'] or {});c=d.get('cobro',{})
 if d.get('orden_garantia'):raise HTTPException(422,'Una garantía no registra pagos del cliente.')
 if payload.revision!=d.get('revision_pagos',0):raise HTTPException(409,'Los pagos cambiaron. Actualiza antes de continuar.')
 if c.get('total_cop') is None:raise HTTPException(409,'Falta definir el valor de esta instalación.')
 try:nuevo=calcular_cobro(c['subtotal_cop'],c['descuento_cop'],c.get('motivo_descuento'),payload.pagos)
 except ValueError as e:raise HTTPException(422,str(e))
 # Son abonos nuevos: nunca reemplazan pagos anteriores.
 anteriores=[PagoInput(**p) for p in c.get('pagos',[])]
 try:nuevo=calcular_cobro(c['subtotal_cop'],c['descuento_cop'],c.get('motivo_descuento'),anteriores+payload.pagos)
 except ValueError as e:raise HTTPException(422,str(e))
 d['cobro']=dict(c,**nuevo);d['revision_pagos']=payload.revision+1
 d['historial_pagos']=d.get('historial_pagos',[])+[{'por':actor,'fecha':datetime.now(timezone.utc).isoformat(),'pagos':[p.model_dump() for p in payload.pagos]}]
 if payload.comprobante:
  if len(payload.pagos)!=1 or payload.pagos[0].medio!='transferencia':
   raise HTTPException(422,'El comprobante requiere una transferencia individual.')
  from app.api.v1.evidencias import imagen
  from app.services.operacion import guardar
  registro=d['historial_pagos'][-1]
  guardar(db,sede,'soporte_pago',f"{ident}:{len(d['historial_pagos'])-1}",dict(
      foto=imagen(payload.comprobante),monto=payload.pagos[0].monto_cop,fecha=registro['fecha']))
  registro['soporte']=True
 from app.services.proceso import estado_por_condiciones
 estado=estado_por_condiciones(db,dict(v,desglose_precios=d))
 db.execute(update(tabla_instalaciones).where(tabla_instalaciones.c.id==ident).values(desglose_precios=d,estado=estado));db.commit()
 return {'estado':estado}
