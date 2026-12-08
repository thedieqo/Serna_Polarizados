from calendar import monthrange
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.db.registro_tables import confirmaciones_trabajo as confirmaciones, vidrios_realizados as realizados, trabajadores
from app.models.instalacion import Instalacion

BOGOTA = ZoneInfo('America/Bogota')


def resumen_ventas(db: Session, anio: int, mes: int, corte: str, *, acumulado=False, ahora=None, intervalo=None, por_instalacion=False):
    ultimo = monthrange(anio, mes)[1]
    desde = 16 if corte == 'segunda' else 1
    hasta = 15 if corte == 'primera' else ultimo
    inicio = datetime(anio, mes, desde, tzinfo=BOGOTA)
    fin = datetime(anio + (mes == 12), 1 if mes == 12 else mes + 1, 1, tzinfo=BOGOTA) if hasta == ultimo else datetime(anio, mes, 16, tzinfo=BOGOTA)
    if intervalo:
        inicio=datetime.combine(intervalo[0],datetime.min.time(),tzinfo=BOGOTA)
        fin=datetime.combine(intervalo[1]+timedelta(days=1),datetime.min.time(),tzinfo=BOGOTA)
    ahora = ahora or datetime.now(timezone.utc)
    consulta = db.query(Instalacion).filter(Instalacion.fecha >= inicio.astimezone(timezone.utc), Instalacion.fecha < fin.astimezone(timezone.utc), Instalacion.estado != 'anulado').order_by(Instalacion.fecha, Instalacion.id)
    if acumulado:
        consulta = consulta.filter(Instalacion.fecha <= ahora.astimezone(timezone.utc))
    filas = consulta.all()
    totales = dict(ventas_cop=0, descuentos_cop=0, pagos_registrados_cop=0, saldo_cop=0, administrador_cop=0, instaladores_cop=0)
    instaladores = {}
    medios = {}
    registros = []
    sin_precio = sin_liquidacion = 0
    for fila in filas:
        desglose = fila.desglose_precios or {}
        if desglose.get('orden_garantia'):continue
        cobro = desglose.get('cobro') or {}
        mano_obra = desglose.get('mano_obra')
        if fila.precio_total_cop is None:
            sin_precio += 1
        else:
            totales['ventas_cop'] += fila.precio_total_cop
        if not cobro or mano_obra is None:
            sin_liquidacion += 1
        totales['descuentos_cop'] += cobro.get('descuento_cop') or 0
        totales['pagos_registrados_cop'] += cobro.get('pagado_cop') or 0
        totales['saldo_cop'] += cobro.get('saldo_cop') or 0
        totales['administrador_cop'] += cobro.get('comision_admin_cop') or 0
        for pago in cobro.get('pagos', []):
            medios[pago['medio']] = medios.get(pago['medio'], 0) + pago['monto_cop']
        for item in ([] if desglose.get('ejecucion_version') == 1 else mano_obra or []):
            persona = instaladores.setdefault(item['instalador_id'], {'nombre': item['instalador'], 'secciones': 0, 'total_cop': 0, 'trabajos': [], 'instalaciones': 0})
            if not any(t['codigo'] == f'SP{fila.id}' for t in persona['trabajos']):
                persona['instalaciones'] += 1
            persona['secciones'] += 1
            persona['total_cop'] += item['valor_cop']
            totales['instaladores_cop'] += item['valor_cop']
            persona['trabajos'].append({'codigo': f'SP{fila.id}', 'vidrio': item['vidrio'], 'panel': item['panel'], 'valor_cop': item['valor_cop']})
        from app.services.proceso import pendientes_orden
        cerrada=fila.estado == 'finalizado' and cobro.get('saldo_cop') == 0
        if cerrada and desglose.get('ejecucion_version')==1:cerrada=not pendientes_orden(db,{'id':fila.id,'desglose_precios':desglose})
        registros.append({'estado': 'cerrada' if cerrada else 'en_proceso', 'id': fila.id, 'pagos': cobro.get('pagos', []), 'pagado_cop': cobro.get('pagado_cop'), 'saldo_cop': cobro.get('saldo_cop'), 'codigo': f'SP{fila.id}', 'fecha': fila.fecha, 'valor_cop': fila.precio_total_cop, 'administrador_cop': cobro.get('comision_admin_cop')})
    # Nuevos trabajos se liquidan por fecha de confirmación, aunque la venta sea de otro mes.
    q = select(realizados, confirmaciones.c.trabajador_id, trabajadores.c.nombre).select_from(
        realizados.join(confirmaciones, realizados.c.confirmacion_id == confirmaciones.c.id).join(trabajadores, trabajadores.c.id == confirmaciones.c.trabajador_id)
    ).where(confirmaciones.c.created_at >= inicio.astimezone(timezone.utc), confirmaciones.c.created_at < fin.astimezone(timezone.utc))
    if por_instalacion:
        q = select(realizados, confirmaciones.c.trabajador_id, trabajadores.c.nombre).select_from(
            realizados.join(confirmaciones, realizados.c.confirmacion_id==confirmaciones.c.id).join(trabajadores, trabajadores.c.id==confirmaciones.c.trabajador_id).join(Instalacion, Instalacion.id==realizados.c.instalacion_id)
        ).where(Instalacion.fecha>=inicio.astimezone(timezone.utc),Instalacion.fecha<fin.astimezone(timezone.utc),Instalacion.estado!='anulado')
    if acumulado: q = q.where(confirmaciones.c.created_at <= ahora.astimezone(timezone.utc))
    for item in db.execute(q).mappings():
        persona = instaladores.setdefault(item['trabajador_id'], {'nombre':item['nombre'],'secciones':0,'total_cop':0,'trabajos':[],'instalaciones':0})
        codigo = f"SP{item['instalacion_id']}"
        if not any(t['codigo'] == codigo for t in persona['trabajos']): persona['instalaciones'] += 1
        persona['secciones'] += 1
        persona['total_cop'] += item['valor_cop']
        totales['instaladores_cop'] += item['valor_cop']
        persona['trabajos'].append({'codigo':codigo,'vidrio':item['vidrio'],'panel':None,'valor_cop':item['valor_cop']})
    fecha_hasta = min(datetime(anio, mes, hasta).date(), ahora.astimezone(BOGOTA).date()) if acumulado else datetime(anio, mes, hasta).date()
    return {'actualizado_en': ahora, 'desde': inicio.date(), 'hasta': intervalo[1] if intervalo else fecha_hasta, 'cantidad': len(registros), 'totales': totales, 'instaladores': list(instaladores.values()), 'medios': medios, 'registros': registros, 'sin_precio': sin_precio, 'sin_liquidacion': sin_liquidacion}
