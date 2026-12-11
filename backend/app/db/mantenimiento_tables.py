from sqlalchemy import MetaData,Table,Column,String,Integer,Text,JSON,DateTime,func
metadata=MetaData(schema='public')
pendientes=Table('mantenimiento_pendientes',metadata,
 Column('id',String,primary_key=True),Column('titulo',String(160),nullable=False),
 Column('detalle',Text,nullable=False),Column('estado',String(20),nullable=False),
 Column('revision',Integer,nullable=False),Column('historial',JSON,nullable=False),
 Column('updated_at',DateTime(timezone=True),server_default=func.now(),nullable=False))
gerencia_config=Table('mantenimiento_gerencia_config',metadata,
 Column('id',String,primary_key=True),Column('email',String(254),nullable=True),
 Column('revision',Integer,nullable=False),Column('updated_by',String(254),nullable=False),
 Column('updated_at',DateTime(timezone=True),server_default=func.now(),nullable=False))
gerencia_historial=Table('mantenimiento_gerencia_historial',metadata,
 Column('id',Integer,primary_key=True),Column('email_anterior',String(254),nullable=True),
 Column('email_nuevo',String(254),nullable=True),Column('motivo',String(300),nullable=False),
 Column('actor',String(254),nullable=False),
 Column('created_at',DateTime(timezone=True),server_default=func.now(),nullable=False))
