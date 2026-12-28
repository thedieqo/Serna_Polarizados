"""Fotos privadas de recepción y soportes de pago por sede."""
from base64 import b64decode, b64encode
from hashlib import sha256
from io import BytesIO
from secrets import compare_digest, token_urlsafe
from time import time
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.auth import require_role_access, require_sede, require_write_access
from app.db.recepcion_tables import recepciones
from app.db.registro_tables import instalaciones
from app.db.session import get_db
from app.api.v1.soporte import get_soporte_db
from app.services.operacion import guardar, leer

router = APIRouter()
write = [Depends(require_write_access)]


def imagen(valor):
    try:
        raw = b64decode(valor, validate=True)
        with Image.open(BytesIO(raw), formats=['JPEG','PNG','WEBP']) as foto:
            if foto.width * foto.height > 4000000:
                raise ValueError()
            limpia = ImageOps.exif_transpose(foto).convert('RGB')
            limpia.thumbnail((1600,1600))
            salida = BytesIO()
            limpia.save(salida, 'JPEG', quality=82)
            if salida.tell() > 850000:
                raise ValueError()
            return b64encode(salida.getvalue()).decode('ascii')
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
        raise HTTPException(422, 'No se pudo procesar la imagen. Prueba con otra foto.')


def acceso(rol=Depends(require_role_access)):
    if rol not in ('gerencia','administrador'):
        raise HTTPException(403, 'Acceso restringido.')


def pendiente(db,sede,ident,lock=False):
    q = select(recepciones.c.id).where(recepciones.c.sede==sede,
        recepciones.c.id==str(ident),recepciones.c.instalacion_id.is_(None))
    if not db.scalar(q.with_for_update() if lock else q):
        raise HTTPException(404,'Recepción no disponible.')


@router.post('/operacion/fotos/{ident}',dependencies=[Depends(require_role_access),Depends(acceso),*write])
def autorizar(ident:UUID, sede=Depends(require_sede), db=Depends(get_db)):
    pendiente(db,sede,ident,True)
    token=token_urlsafe(32)
    guardar(db,sede,'camara',str(ident),dict(hash=sha256(token.encode()).hexdigest(),fin=time()+600),True)
    db.commit()
    return dict(token=token)


class Captura(BaseModel):
    token:str=Field(min_length=40,max_length=64)
    foto:str=Field(max_length=1200000)


@router.post('/captura/{sede}/{ident}',dependencies=write)
def subir(sede:str,ident:UUID,c:Captura,db=Depends(get_soporte_db)):
    adjuntar(db,sede,str(ident),c)
    return {'ok':True}


def adjuntar(db,sede,ident,c):
    pendiente(db,sede,ident,True)
    permiso=leer(db,sede,'camara',ident)
    if not permiso or permiso['fin']<=time() or not compare_digest(
            permiso['hash'],sha256(c.token.encode()).hexdigest()):
        raise HTTPException(403,'Escanea un QR nuevo desde la recepción.')
    fotos=leer(db,sede,'fotos',ident) or []
    if len(fotos)>=6:
        raise HTTPException(409,'Ya hay seis fotos de este vehículo.')
    foto=imagen(c.foto)
    if foto not in fotos:
        guardar(db,sede,'fotos',ident,[*fotos,foto],True)
    db.commit()


@router.get('/operacion/fotos/{ident}',dependencies=[Depends(require_role_access),Depends(acceso)])
def fotos(ident:UUID,response:Response,desde:int=-1,sede=Depends(require_sede),db=Depends(get_db)):
    response.headers['Cache-Control']='private, no-store'
    pendiente(db,sede,ident)
    lista=leer(db,sede,'fotos',str(ident)) or []
    return {'fotos':None if desde==len(lista) else lista}


@router.get('/operacion/adjuntos/{ident}',dependencies=[Depends(require_role_access),Depends(acceso)])
def adjuntos(ident:int,response:Response,sede=Depends(require_sede),db=Depends(get_db)):
    response.headers['Cache-Control']='private, no-store'
    datos=db.scalar(select(instalaciones.c.desglose_precios).where(instalaciones.c.id==ident))
    if datos is None:
        raise HTTPException(404,'Instalación no disponible.')
    rid=db.scalar(select(recepciones.c.id).where(recepciones.c.sede==sede,recepciones.c.instalacion_id==ident))
    recibos=[leer(db,sede,'soporte_pago',f'{ident}:{i}') for i,h in
        enumerate(datos.get('historial_pagos',[])) if h.get('soporte')]
    return dict(fotos=(leer(db,sede,'fotos',rid) or []) if rid else [],
                comprobantes=[r for r in recibos if r])
