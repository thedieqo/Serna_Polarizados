"""Resumen compacto, sin exponer clientes ni detalles de instalaciones."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query, HTTPException, Response
from sqlalchemy import MetaData, literal, select, union_all
from app.api.v1.soporte import get_soporte_db
from app.core.sedes import SEDES
from app.models.instalacion import Instalacion
from app.services.ventas import BOGOTA

router = APIRouter(prefix='/finanzas', tags=['finanzas'])


def resumir(filas):
    sedes = {s: {'id': s, 'nombre': c['nombre'], 'vendido_cop': 0, 'recibido_cop': 0,
                 'medios': {}, 'incompletos': 0} for s, c in SEDES.items()}
    for fila in filas:
        sede = sedes[fila['sede']]
        cobro = (fila['desglose_precios'] or {}).get('cobro') or {}
        sede['vendido_cop'] += fila['precio_total_cop'] or 0
        sede['recibido_cop'] += cobro.get('pagado_cop') or 0
        if fila['precio_total_cop'] is None or not cobro:
            sede['incompletos'] += 1
        for pago in cobro.get('pagos', []):
            medio = pago['medio']
            sede['medios'][medio] = sede['medios'].get(medio, 0) + pago['monto_cop']
    return list(sedes.values())


@router.get('/resumen')
def resumen(response: Response, anio: int = Query(ge=2000, le=2100), mes: int = Query(ge=1, le=12), db=Depends(get_soporte_db)):
    response.headers['Cache-Control'] = 'private, no-store'
    inicio = datetime(anio, mes, 1, tzinfo=BOGOTA)
    fin = datetime(anio + (mes == 12), 1 if mes == 12 else mes + 1, 1, tzinfo=BOGOTA)
    ahora = datetime.now(timezone.utc)
    consultas = []
    for sede, config in SEDES.items():
        tabla = Instalacion.__table__.to_metadata(MetaData(), schema=config['schema'])
        consultas.append(select(literal(sede).label('sede'), tabla.c.precio_total_cop, tabla.c.desglose_precios).where(
            tabla.c.fecha >= inicio, tabla.c.fecha < fin, tabla.c.fecha <= ahora, tabla.c.estado != 'anulado'))
    return {'sedes': resumir(db.execute(union_all(*consultas)).mappings()), 'actualizado_en': ahora}
