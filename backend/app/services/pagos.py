from datetime import datetime, timezone, timedelta
from calendar import monthrange
from decimal import Decimal, ROUND_HALF_UP
from fastapi import HTTPException
from sqlalchemy import select, MetaData, and_, func, text
from app.core.sedes import SEDES
from app.db.gerencia_tables import equipo
from app.db.personal_tables import fichas
from app.db.pagos_tables import cuentas, tarifas, asistencias, cortes, items
from app.db.registro_tables import vidrios_realizados, confirmaciones_trabajo, trabajadores
from app.models.instalacion import Instalacion
from app.services.ventas import BOGOTA


def bloquear(db):
    # Serializa aprobación, asistencia, tarifas y registro de pago, incluso entre sedes.
    if db.bind.dialect.name == 'postgresql':
        db.execute(text('SELECT pg_advisory_xact_lock(7421998)'))


def sin_corte(db, empleado, desde, hasta):
    existe = db.execute(select(items.c.id).join(cortes, cortes.c.id == items.c.corte_id).where(
        items.c.empleado_id == empleado, cortes.c.estado != 'cancelado', cortes.c.desde <= hasta, cortes.c.hasta >= desde)).first()
    if existe:
        raise HTTPException(409,'Este empleado ya tiene un corte en esas fechas. Consulta el existente o cancela su borrador.')


def persona(db, ident):
    row = db.execute(select(equipo).where(equipo.c.id == ident)).mappings().first()
    if not row: raise HTTPException(404,'No encontramos al empleado.')
    return row


def calcular(db, empleado, sede, desde, hasta):
    p = persona(db,empleado)
    if p['sede'] != sede: raise HTTPException(422,'El empleado no pertenece a esta sede.')
    cuenta = db.execute(select(cuentas.c.datos).where(cuentas.c.empleado_id == empleado)).scalar()
    if not cuenta: raise HTTPException(422,f"Completa los datos bancarios de {p['nombre']}.")
    planes = db.execute(select(tarifas).where(tarifas.c.empleado_id == empleado,tarifas.c.desde <= hasta).order_by(tarifas.c.desde)).mappings().all()
    def plan(fecha):
        aplicables = [t for t in planes if t['desde'] <= fecha]
        if not aplicables: raise HTTPException(422,f"Falta una tarifa vigente para {p['nombre']} el {fecha}.")
        return aplicables[-1]['datos']
    inicial = plan(desde)
    lineas = []
    dias = db.execute(select(asistencias).where(asistencias.c.empleado_id==empleado,asistencias.c.sede==sede,asistencias.c.fecha>=desde,asistencias.c.fecha<=hasta,asistencias.c.tipo!='ausencia').order_by(asistencias.c.fecha)).mappings().all()
    for d in dias:
        tarifa = plan(d['fecha'])['diario_cop']
        if tarifa:
            lineas.append({'concepto':'Día trabajado' if d['tipo']=='asistencia' else 'Festivo remunerado','fecha':str(d['fecha']),'cantidad':1,'unitario_cop':tarifa,'total_cop':tarifa})
    schema = SEDES[sede]['schema']
    md = MetaData()
    realizados = vidrios_realizados.to_metadata(md,schema=schema)
    confirmaciones = confirmaciones_trabajo.to_metadata(md,schema=schema)
    empleados = trabajadores.to_metadata(md,schema=schema)
    ventas = Instalacion.__table__.to_metadata(md,schema=schema)
    inicio = datetime.combine(desde,datetime.min.time(),tzinfo=BOGOTA)
    fin = datetime.combine(hasta+timedelta(days=1),datetime.min.time(),tzinfo=BOGOTA)
    trabajos = db.execute(select(realizados.c.id, realizados.c.vidrio, realizados.c.valor_cop, ventas.c.id.label('instalacion_id'),ventas.c.fecha).select_from(
        realizados.join(confirmaciones,confirmaciones.c.id==realizados.c.confirmacion_id).join(empleados,empleados.c.id==confirmaciones.c.trabajador_id).join(ventas,ventas.c.id==realizados.c.instalacion_id)
    ).where(func.lower(empleados.c.email)==p['email'].lower(),ventas.c.fecha>=inicio,ventas.c.fecha<fin,ventas.c.estado!='anulado').order_by(ventas.c.fecha,realizados.c.id)).mappings().all()
    for t in trabajos:
        fecha=t['fecha'].replace(tzinfo=timezone.utc) if t['fecha'].tzinfo is None else t['fecha']
        fecha=fecha.astimezone(BOGOTA).date()
        tarifa=plan(fecha)['trabajo_cop']
        if tarifa:
            lineas.append({'concepto':f"SP{t['instalacion_id']} · {t['vidrio']}",'fecha':str(fecha),'cantidad':1,'unitario_cop':tarifa,'total_cop':tarifa,'trabajo_id':t['id']})
    # Un salario fijo se define expresamente por corte, sin prorrateos supuestos.
    if any(t['datos']['fijo_corte_cop'] or inicial['fijo_corte_cop'] for t in planes if desde < t['desde'] <= hasta):
        raise HTTPException(422,'El salario fijo cambia dentro del corte. Revisa las fechas de vigencia; no se calcula un prorrateo automático.')
    if inicial['fijo_corte_cop']:
        ultimo=monthrange(desde.year,desde.month)[1]
        mensual=inicial.get('frecuencia_fijo','mensual')=='mensual'
        inicio_correcto=desde.day==1 if mensual else desde.day in (1,16)
        fin_correcto=ultimo if mensual or desde.day==16 else 15
        if not inicio_correcto or hasta!=desde.replace(day=fin_correcto):
            raise HTTPException(422,'El salario fijo requiere un mes completo o la quincena configurada (1–15 o 16–fin). No se prorratea automáticamente.')
        lineas.append({'concepto':'Salario fijo mensual' if mensual else 'Salario fijo quincenal','fecha':str(desde),'cantidad':1,'unitario_cop':inicial['fijo_corte_cop'],'total_cop':inicial['fijo_corte_cop']})
    # Comisión explícitamente asignada por Gerencia a este empleado; no se deduce del cargo.
    if any(Decimal(t['datos']['comision_porcentaje'])>0 for t in planes):
        for v in db.execute(select(ventas.c.id,ventas.c.fecha,ventas.c.precio_total_cop).where(ventas.c.fecha>=inicio,ventas.c.fecha<fin,ventas.c.estado!='anulado').order_by(ventas.c.fecha,ventas.c.id)).mappings():
            fecha=v['fecha'].replace(tzinfo=timezone.utc) if v['fecha'].tzinfo is None else v['fecha']
            fecha=fecha.astimezone(BOGOTA).date();porcentaje=Decimal(plan(fecha)['comision_porcentaje'])
            if porcentaje and v['precio_total_cop'] is None:raise HTTPException(422,'Hay ventas sin valor confirmado. Revísalas antes de liquidar la comisión.')
            monto=int((Decimal(v['precio_total_cop'] or 0)*porcentaje/100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
            if monto:lineas.append({'concepto':f"Comisión {porcentaje}% · SP{v['id']}",'fecha':str(fecha),'cantidad':1,'unitario_cop':monto,'total_cop':monto})
    total=sum(l['total_cop'] for l in lineas)
    if total<=0:raise HTTPException(422,f"{p['nombre']} no tiene importes para liquidar en este corte.")
    return {'nombre':p['nombre'],'rol':p['perfil'],'cuenta':cuenta,'lineas':lineas,'total_cop':total}
