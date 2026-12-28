from datetime import timedelta
from fastapi import HTTPException
from sqlalchemy import Table, Column, String, JSON, select, insert, update
from sqlalchemy.exc import IntegrityError
from app.db.agenda_tables import citas,metadata

tabla=Table('blackpol_operacion',metadata,
    *(Column(k,String,primary_key=True) for k in ('sede','tipo','clave')),Column('datos',JSON,nullable=False))

def registros(db,sede,tipo):
    return dict(db.execute(select(tabla.c.clave,tabla.c.datos).filter_by(sede=sede,tipo=tipo)).all())

def leer(db,sede,tipo,clave,lock=False):
    q=select(tabla.c.datos).filter_by(sede=sede,tipo=tipo,clave=clave)
    return db.scalar(q.with_for_update() if lock else q)

def guardar(db,sede,tipo,clave,datos,reemplazar=False):
    keys=dict(sede=sede,tipo=tipo,clave=clave)
    if reemplazar and db.execute(update(tabla).filter_by(**keys).values(datos=datos)).rowcount:
        return
    try:
        db.execute(insert(tabla).values(**keys,datos=datos))
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,'El registro ya existe. Actualiza la página.')

def config(db,sede):
    return leer(db,sede,'config','sede') or dict(cupos=1,intervalo=15,duracion=15,llegada='08:00')

def cupo(inicios,fecha,c):
    intervalo=timedelta(minutes=c['intervalo'])
    duracion=timedelta(minutes=c['duracion'])
    if any(t!=fecha and abs(t-fecha)<intervalo for t in inicios):
        raise HTTPException(409,f"Deja {c['intervalo']} minutos entre turnos distintos.")
    if sum(t==fecha for t in inicios)>=c['cupos']:
        raise HTTPException(409,'Turno completo.')
    for instante in {fecha,*(t for t in inicios if fecha<t<fecha+duracion)}:
        if sum(t<=instante<t+duracion for t in inicios)>=c['cupos']:
            raise HTTPException(409,'La sede alcanza su capacidad durante este servicio.')

def validar_reserva(db,sede,fecha,ident):
    c=config(db,sede)
    margen=timedelta(minutes=max(c['intervalo'],c['duracion']))
    q=select(citas.c.fecha).where(citas.c.sede==sede,citas.c.id!=ident,
        citas.c.estado.in_(['agendada','confirmada','llego']),
        citas.c.fecha>fecha-margen,citas.c.fecha<fecha+margen)
    cupo([t if t.tzinfo else t.replace(tzinfo=fecha.tzinfo) for t in db.scalars(q)],fecha,c)
