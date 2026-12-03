import base64,hashlib,hmac,json
from datetime import datetime,timedelta,timezone
from urllib.parse import urlparse
from fastapi import APIRouter,Depends,Header,HTTPException
from pydantic import BaseModel,Field,field_validator
from sqlalchemy import select,insert,update,delete,text
from app.api.v1.soporte import get_soporte_db
from app.core.auth import require_role_access,require_sede,get_current_identity,acceso_sede
from app.core.config import get_settings
from app.core.sedes import SEDES
from app.db.agenda_push_tables import config,suscripciones,envios
from app.db.agenda_tables import citas
router=APIRouter(prefix='/agenda/avisos',dependencies=[Depends(require_role_access),Depends(require_sede)])
interno=APIRouter()
class Suscripcion(BaseModel):
    endpoint:str=Field(max_length=2048)
    keys:dict[str,str]
    @field_validator('endpoint')
    @classmethod
    def destino(cls,v):
        u=urlparse(v);host=u.hostname or ''
        allowed=host in ('fcm.googleapis.com','web.push.apple.com') or host.endswith('.push.services.mozilla.com') or host.endswith('.notify.windows.com')
        if u.scheme!='https' or not allowed or u.username or u.password or u.port not in (None,443):raise ValueError('Proveedor de notificaciones no compatible')
        return v
    @field_validator('keys')
    @classmethod
    def claves(cls,v):
        if set(v)!= {'p256dh','auth'}:raise ValueError('Suscripción inválida')
        for key,size in [('p256dh',65),('auth',16)]:
            raw=base64.urlsafe_b64decode(v[key]+'='*((-len(v[key]))%4))
            if len(raw)!=size:raise ValueError('Clave inválida')
        return v
@router.get('')
def clave(db=Depends(get_soporte_db)):
    d=db.execute(select(config.c.datos).where(config.c.id=='principal')).scalar_one_or_none()
    if not d:raise HTTPException(503,'Los avisos se están preparando.')
    return {'clave_publica':d['publica']}
@router.post('')
def suscribir(payload:Suscripcion,db=Depends(get_soporte_db),identity=Depends(get_current_identity),rol=Depends(require_role_access),sede=Depends(require_sede)):
    ident=hashlib.sha256(payload.endpoint.encode()).hexdigest()
    values=dict(email=identity.email.lower(),rol=rol,sede=sede,datos=payload.model_dump())
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    q=pg_insert(suscripciones).values(id=ident,**values).on_conflict_do_update(index_elements=['id'],set_=values)
    db.execute(q);db.commit();return {'activadas':True}

def despachar(db,settings,ahora=None,enviar=None):
    from pywebpush import webpush,WebPushException
    ahora=ahora or datetime.now(timezone.utc);enviar=enviar or webpush
    if db.bind.dialect.name=='postgresql' and not db.execute(text("SELECT pg_try_advisory_xact_lock(hashtext('agenda-push'))")).scalar():return 0
    d=db.execute(select(config.c.datos).where(config.c.id=='principal')).scalar_one()
    pendientes=db.execute(select(citas.c.id,citas.c.sede,citas.c.fecha).where(citas.c.estado=='agendada',citas.c.fecha>ahora,citas.c.fecha<=ahora+timedelta(hours=1)).order_by(citas.c.fecha)).mappings().all()
    subs=db.execute(select(suscripciones)).mappings().all();intentos=0;entregados=0
    for cita in pendientes:
        for sub in subs:
            if sub['rol']=='administrador' and sub['sede']!=cita['sede']:continue
            key=hashlib.sha256((cita['id']+cita['fecha'].isoformat()+sub['id']).encode()).hexdigest()
            if db.execute(select(envios.c.id).where(envios.c.id==key)).first():continue
            if not acceso_sede(sub['email'],sub['rol'],cita['sede'],settings):continue
            if intentos>=10:return entregados
            intentos+=1
            try:
                enviar(subscription_info=sub['datos'],data=json.dumps({'title':'Agenda por confirmar','body':'Hay una cita próxima en '+SEDES[cita['sede']]['nombre']+'. Coordina la confirmación con el equipo.','tag':key,'url':'/?abrir_agenda=1'}),vapid_private_key=d['privada'],vapid_claims={'sub':'mailto:diegonangumaw@gmail.com'},ttl=300,timeout=5)
                db.execute(insert(envios).values(id=key));entregados+=1
            except WebPushException as e:
                if e.response is not None and e.response.status_code in (404,410):db.execute(delete(suscripciones).where(suscripciones.c.id==sub['id']))
            except Exception:
                # Se reintenta en el siguiente ciclo; no registrar secretos ni datos de cliente.
                pass
    return entregados

@interno.post('/internal/agenda-recordatorios',include_in_schema=False)
def procesar(authorization:str|None=Header(default=None),db=Depends(get_soporte_db),settings=Depends(get_settings)):
    if not authorization:raise HTTPException(401,'No autorizado')
    d=db.execute(select(config.c.datos).where(config.c.id=='principal')).scalar_one_or_none()
    if not d or not hmac.compare_digest(authorization,'Bearer '+d['cron_token']):raise HTTPException(401,'No autorizado')
    total=despachar(db,settings);db.commit();return {'entregados':total}
