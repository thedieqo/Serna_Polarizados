from sqlalchemy import MetaData,Table,Column,String,Integer,Text,JSON,DateTime,func
metadata=MetaData(schema='public')
pendientes=Table('mantenimiento_pendientes',metadata,
 Column('id',String,primary_key=True),Column('titulo',String(160),nullable=False),
 Column('detalle',Text,nullable=False),Column('estado',String(20),nullable=False),
 Column('revision',Integer,nullable=False),Column('historial',JSON,nullable=False),
 Column('updated_at',DateTime(timezone=True),server_default=func.now(),nullable=False))
