from sqlalchemy import MetaData,Table,Column,String,DateTime,Integer,JSON,Index,func
metadata=MetaData(schema="public")
recepciones=Table("recepciones_clientes",metadata,
 Column("id",String,primary_key=True),Column("sede",String,nullable=False),
 Column("datos",JSON,nullable=False),Column("instalacion_id",Integer),
 Column("created_at",DateTime(timezone=True),server_default=func.now(),nullable=False))
Index("recepciones_sede_pendiente",recepciones.c.sede,recepciones.c.instalacion_id,recepciones.c.created_at)
