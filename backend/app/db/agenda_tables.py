from sqlalchemy import MetaData, Table, Column, String, Integer, Boolean, DateTime, JSON, Index, func
metadata = MetaData(schema='public')
agentes = Table('call_center_agentes', metadata,
    Column('id', String, primary_key=True), Column('nombre', String, nullable=False),
    Column('email', String, unique=True), Column('activo', Boolean, nullable=False, default=True))
citas = Table('agenda_citas', metadata,
    Column('id', String, primary_key=True), Column('sede', String, nullable=False),
    Column('agente_id', String, nullable=False), Column('datos', JSON, nullable=False),
    Column('fecha', DateTime(timezone=True), nullable=False),
    Column('estado', String, nullable=False, default='agendada'),
    Column('version', Integer, nullable=False, default=1),
    Column('historial', JSON, nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=func.now()))
Index('agenda_sede_fecha', citas.c.sede, citas.c.fecha)
