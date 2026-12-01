"""Directorio central de pruebas; no concede autorización de inicio de sesión."""
from sqlalchemy import MetaData,Table,Column,String,Integer,Boolean,DateTime,JSON,func,Index,text
metadata=MetaData(schema='public')
equipo=Table('gerencia_equipo',metadata,
 Column('id',String,primary_key=True),Column('nombre',String(120),nullable=False),
 Column('email',String(254),nullable=False),Column('perfil',String(40),nullable=False),
 Column('sede',String(40),nullable=True),Column('activo',Boolean,nullable=False,default=True),
 Column('es_prueba',Boolean,nullable=False,default=True),Column('revision',Integer,nullable=False,default=1),
 Column('created_at',DateTime(timezone=True),nullable=False,server_default=func.now()),
 Column('updated_at',DateTime(timezone=True),nullable=False,server_default=func.now()))
actividad=Table('gerencia_actividad',metadata,
 Column('id',Integer,primary_key=True),Column('empleado_id',String,nullable=False,index=True),
 Column('actor',String(254),nullable=False),Column('accion',String(40),nullable=False),
 Column('motivo',String(300),nullable=False),Column('antes',JSON),Column('despues',JSON),
 Column('created_at',DateTime(timezone=True),nullable=False,server_default=func.now()))

# Fichas de sedes nuevas; su configuración operativa se realiza por separado.
sedes_nuevas=Table('gerencia_sedes_nuevas',metadata,
 Column('id',String,primary_key=True),Column('nombre',String(100),nullable=False),
 Column('ciudad',String(100),nullable=False),Column('clave',String(220),nullable=False,unique=True),
 Column('creado_por',String(254),nullable=False),
 Column('created_at',DateTime(timezone=True),nullable=False,server_default=func.now()))

sedes_datos=Table('gerencia_sedes_datos',metadata,
 Column('sede',String,primary_key=True),Column('direccion',String(250),nullable=False),
 Column('ubicacion',String(500),nullable=False,default=''),
 Column('revision',Integer,nullable=False,default=1))


from sqlalchemy import Date
pendientes_sede=Table('gerencia_pendientes_sede',metadata,
 Column('id',String,primary_key=True),Column('sede',String(40),nullable=False,index=True),
 Column('titulo',String(150),nullable=False),Column('categoria',String(30),nullable=False),
 Column('vencimiento',Date,nullable=False),Column('completado',Boolean,nullable=False,default=False),
 Column('revision',Integer,nullable=False,default=1),Column('creado_por',String(254),nullable=False),
 Column('created_at',DateTime(timezone=True),nullable=False,server_default=func.now()))

# A branch administrator and assistant may share a login; other staff retain unique emails.
Index('uq_equipo_correo_no_administrativo',equipo.c.email,unique=True,
 postgresql_where=text("perfil NOT IN ('administrador','auxiliar_administrativo')"),
 sqlite_where=text("perfil NOT IN ('administrador','auxiliar_administrativo')"))
Index('uq_equipo_correo_cargo_sede',equipo.c.email,equipo.c.perfil,equipo.c.sede,unique=True,
 postgresql_where=text("perfil IN ('administrador','auxiliar_administrativo')"),
 sqlite_where=text("perfil IN ('administrador','auxiliar_administrativo')"))
