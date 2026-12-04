"""Liquidaciones privadas: configuraciones fechadas y comprobantes inmutables."""
from sqlalchemy import Table, Column, String, Integer, Date, DateTime, JSON, LargeBinary, ForeignKey, UniqueConstraint, func
from app.db.gerencia_tables import metadata

cuentas = Table('pagos_cuentas', metadata,
 Column('empleado_id',String,ForeignKey('public.gerencia_equipo.id'),primary_key=True),
 Column('datos',JSON,nullable=False), Column('revision',Integer,nullable=False))
tarifas = Table('pagos_tarifas',metadata,
 Column('id',String,primary_key=True),Column('empleado_id',String,ForeignKey('public.gerencia_equipo.id'),nullable=False,index=True),
 Column('desde',Date,nullable=False),Column('datos',JSON,nullable=False),Column('actor',String,nullable=False),
 UniqueConstraint('empleado_id','desde',name='pago_tarifa_fecha_unica'))
asistencias = Table('pagos_asistencias',metadata,
 Column('empleado_id',String,ForeignKey('public.gerencia_equipo.id'),primary_key=True),Column('fecha',Date,primary_key=True),
 Column('sede',String,nullable=False),Column('tipo',String,nullable=False),Column('actor',String,nullable=False),Column('revision',Integer,nullable=False))
cortes = Table('pagos_cortes',metadata,
 Column('id',String,primary_key=True),Column('sede',String,nullable=False),Column('desde',Date,nullable=False),Column('hasta',Date,nullable=False),
 Column('estado',String,nullable=False),Column('creado_por',String,nullable=False),Column('aprobado_por',String),
 Column('aprobado_en',DateTime(timezone=True)),Column('created_at',DateTime(timezone=True),server_default=func.now(),nullable=False))
items = Table('pagos_items',metadata,
 Column('id',String,primary_key=True),Column('corte_id',String,ForeignKey('public.pagos_cortes.id'),nullable=False,index=True),
 Column('empleado_id',String,ForeignKey('public.gerencia_equipo.id'),nullable=False,index=True),
 Column('detalle',JSON,nullable=False),Column('total_cop',Integer,nullable=False),Column('estado',String,nullable=False),
 Column('pagado_por',String),Column('fecha_pago',Date),Column('referencia',String),Column('comprobante',LargeBinary),Column('mime',String),
 Column('registrado_en',DateTime(timezone=True)),UniqueConstraint('corte_id','empleado_id',name='pago_persona_corte_unico'))
TABLAS=[cuentas,tarifas,asistencias,cortes,items]
