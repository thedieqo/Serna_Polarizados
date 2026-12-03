from sqlalchemy import MetaData,Table,Column,String,JSON,DateTime,func
metadata=MetaData(schema='public')
config=Table('agenda_push_config',metadata,Column('id',String,primary_key=True),Column('datos',JSON,nullable=False))
suscripciones=Table('agenda_push_suscripciones',metadata,Column('id',String,primary_key=True),Column('email',String,nullable=False),Column('rol',String,nullable=False),Column('sede',String,nullable=False),Column('datos',JSON,nullable=False))
envios=Table('agenda_push_envios',metadata,Column('id',String,primary_key=True),Column('created_at',DateTime(timezone=True),server_default=func.now()))
