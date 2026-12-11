from starlette.concurrency import run_in_threadpool
from typing import Annotated
from fastapi import Depends, Header, HTTPException, Request, status

from app.core.config import Settings, get_settings
from app.core.sedes import SEDES, permitidas, CORREO_EL_CARMEN
from app.core.roles import roles_permitidos, sedes_perfil, puede_usar_ruta
from app.core.token_verifier import (
    TokenVerificationError,
    VerifiedIdentity,
    get_token_verifier,
)


def auth_ready(settings: Settings) -> bool:
    return bool(
        settings.SUPABASE_URL
        and settings.SUPABASE_PUBLISHABLE_KEY
        and settings.admin_emails
    )


AUTH_READY = auth_ready(get_settings())


def write_enabled(settings: Settings) -> bool:
    return bool(getattr(settings, "REGISTRO_WRITE_ENABLED", False) and auth_ready(settings))


def require_write_access(settings: Settings = Depends(get_settings)) -> None:
    if write_enabled(settings):
        return
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={
            "code": "ESCRITURA_NO_HABILITADA",
            "message": "El guardado estará disponible tras aplicar la migración y conectar autenticación real",
        },
    )


async def get_current_identity(
    authorization: str | None = Header(default=None),
    verifier=Depends(get_token_verifier),
    settings: Settings = Depends(get_settings),
) -> VerifiedIdentity:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTENTICACION_REQUERIDA", "message": "Se requiere una sesión válida"},
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = authorization[7:].strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTENTICACION_REQUERIDA", "message": "Se requiere una sesión válida"},
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not auth_ready(settings) or verifier is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "AUTENTICACION_NO_CONFIGURADA", "message": "La autenticación no está configurada"},
        )
    try:
        return await run_in_threadpool(verifier.verify, token)
    except TokenVerificationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
            headers={"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None,
        ) from exc


async def require_admin_identity(
    identity: VerifiedIdentity = Depends(get_current_identity),
    settings: Settings = Depends(get_settings),
) -> str:
    if not identity.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "CORREO_NO_VERIFICADO", "message": "El correo de la sesión no está verificado"},
        )
    if not roles_permitidos(identity.email, settings) and not await run_in_threadpool(sedes_admin_configuradas, identity.email, settings):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "USUARIO_NO_AUTORIZADO", "message": "Esta identidad no está autorizada"},
        )
    return identity.email


async def get_session_status(
    x_rol: str | None = Header(default=None),
    x_sede: str | None = Header(default=None),
    identity: VerifiedIdentity = Depends(get_current_identity),
    settings: Settings = Depends(get_settings),
) -> dict:
    authorized = identity.email_verified and await run_in_threadpool(acceso_sede, identity.email, x_rol, x_sede, settings)
    return {
        "authenticated": True,
        "rol": x_rol if authorized else None,
        "email": identity.email,
        "email_verified": identity.email_verified,
        "authorized": authorized,
        "authorization_code": None if authorized else (
            "CORREO_NO_VERIFICADO" if not identity.email_verified else "USUARIO_NO_AUTORIZADO"
        ),
    }


async def require_sede(
    x_sede: str | None = Header(default=None),
    identity: VerifiedIdentity = Depends(get_current_identity),
    settings: Settings = Depends(get_settings),
    x_rol: Annotated[str, Header()] = "administrador",
) -> str:
    if x_sede not in SEDES:
        raise HTTPException(400, detail={'code':'SEDE_REQUERIDA', 'message':'Selecciona una sede válida'})
    if not identity.email_verified or not await run_in_threadpool(acceso_sede, identity.email, x_rol, x_sede, settings):
        raise HTTPException(403, detail={'code':'SEDE_NO_AUTORIZADA', 'message':'Tu correo no tiene acceso a esta sede'})
    return x_sede


async def require_role_access(request: Request, identity: VerifiedIdentity = Depends(get_current_identity), settings: Settings = Depends(get_settings)):
    rol = request.headers.get('x-rol')
    if not identity.email_verified or not await run_in_threadpool(acceso_sede, identity.email, rol, request.headers.get('x-sede'), settings) or not puede_usar_ruta(rol, request.method, request.url.path):
        raise HTTPException(403, detail={'code':'PERFIL_NO_AUTORIZADO','message':'Este perfil no tiene permiso para realizar esta operación'})
    return rol


def sedes_administrativas_aprobadas(email):
    from sqlalchemy import select
    from app.db.session import engine
    from app.db.gerencia_tables import equipo
    from app.db.personal_tables import fichas
    with engine.connect() as conn:
        return list(conn.execute(select(equipo.c.sede).join(fichas, fichas.c.empleado_id==equipo.c.id).where(
            equipo.c.email==email.strip().lower(),equipo.c.perfil.in_(['administrador','auxiliar_administrativo']),
            equipo.c.activo.is_(True),fichas.c.estado=='activo')).scalars())


def correos_administrador_configurados():
    from sqlalchemy import select
    from app.db.session import engine
    from app.db.caja_tables import accesos
    with engine.connect() as conn:
        return {r.sede:r.email for r in conn.execute(select(accesos.c.sede,accesos.c.email))}

def sedes_admin_configuradas(email,settings):
    from app.core.roles import CUENTA_PRUEBAS
    base=set(sedes_perfil(email,'administrador',settings)) | set(sedes_administrativas_aprobadas(email))
    if email==CUENTA_PRUEBAS:return sorted(base)
    for sede,correo in correos_administrador_configurados().items():
        base.discard(sede)
        if correo==email.strip().lower():base.add(sede)
    return sorted(base)

def acceso_sede(email, rol, sede, settings):
    if rol!='administrador' and email.strip().lower()==CORREO_EL_CARMEN and sede!='el-carmen':return False
    if sede not in SEDES: return False
    if rol == 'call_center' and (sede in sedes_perfil(email,rol,settings) or call_center_aprobado(email)): return True
    if rol=='administrador':
        from app.core.roles import CUENTA_PRUEBAS
        if email.lower()==CUENTA_PRUEBAS:return sede in sedes_perfil(email,rol,settings)
        configurados=correos_administrador_configurados()
        if sede in configurados:return configurados[sede]==email.strip().lower()
        return sede in sedes_perfil(email,rol,settings) or sede in sedes_administrativas_aprobadas(email)
    if rol != 'instalador':
        if sede in sedes_perfil(email, rol, settings): return True
        return rol=='administrador' and sede in sedes_administrativas_aprobadas(email)
    # La cuenta temporal puede entrar sin asignación, pero no confirmar trabajos.
    from app.core.roles import CUENTA_PRUEBAS
    if email.lower() == CUENTA_PRUEBAS:
        return sede in sedes_perfil(email, rol, settings)
    from app.db.session import SessionLocal, engine
    from app.services.trabajo import trabajador
    with SessionLocal(bind=engine.execution_options(schema_translate_map={None:SEDES[sede]['schema']})) as db:
        return trabajador(db, email) is not None


def sedes_instalador_aprobado(email):
    """Descubre asignaciones sin confiar en roles o sedes enviados por el navegador."""
    from sqlalchemy import MetaData, literal, select, union_all
    from app.db.session import engine
    from app.db.registro_tables import trabajadores
    consultas = []
    for sede, config in SEDES.items():
        tabla = trabajadores.to_metadata(MetaData(), schema=config['schema'])
        consultas.append(select(literal(sede).label('sede')).where(tabla.c.email == email.lower(), tabla.c.activo.is_(True)))
    with engine.connect() as conn:
        return list(conn.execute(union_all(*consultas)).scalars())


def accesos_identidad(identity, settings):
    if not identity.email_verified:
        return {'email':identity.email, 'perfiles':[], 'authorization_code':'CORREO_NO_VERIFICADO'}
    from app.core.roles import ROLES, CUENTA_PRUEBAS, roles_permitidos
    roles = roles_permitidos(identity.email, settings)
    permisos = {rol:sedes_perfil(identity.email, rol, settings, roles) for rol in ROLES}
    # La cuenta temporal conserva sus permisos explícitos; las demás requieren aprobación real.
    if identity.email.lower() != CUENTA_PRUEBAS:
        if call_center_aprobado(identity.email): permisos['call_center']=list(SEDES)
        permisos['instalador'] = sedes_instalador_aprobado(identity.email)
        permisos['administrador'] = sedes_admin_configuradas(identity.email,settings)
    if identity.email.strip().lower()==CORREO_EL_CARMEN:
        permisos={rol:sedes if rol=='administrador' else [s for s in sedes if s=='el-carmen'] for rol,sedes in permisos.items()}
    perfiles = [{'rol':rol, 'sedes':[{'id':sede,'nombre':SEDES[sede]['nombre']} for sede in sedes]}
                for rol, sedes in permisos.items() if sedes]
    return {'email':identity.email, 'perfiles':perfiles,
            'authorization_code':None if perfiles else 'USUARIO_NO_AUTORIZADO'}


def call_center_aprobado(email):
    from sqlalchemy import select
    from app.db.session import engine
    from app.db.agenda_tables import agentes
    with engine.connect() as conn:
        return conn.execute(select(agentes.c.id).where(agentes.c.email==email.strip().lower(),agentes.c.activo.is_(True))).first() is not None
