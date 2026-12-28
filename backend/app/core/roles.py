"""Perfiles autorizados por servidor. Acceso privado de BlackPol."""
from app.core.sedes import SEDES
ROLES = ('gerencia','propietario','administrador','instalador','call_center','mantenimiento')
CUENTA_PRUEBAS = 'diegonangumaw@gmail.com'

CONFIG_DIRECCION = 'blackpol_direccion'

def correo_gerencia():
    """Correo configurado para Gerencia, o cadena vacía si no hay uno válido.

    La cuenta de Mantenimiento nunca puede ser el correo de Gerencia; si la
    configuración la contiene, se trata como no asignada.
    """
    try:
        from sqlalchemy import select
        from app.db.session import engine
        from app.db.mantenimiento_tables import gerencia_config
        with engine.connect() as conn:
            row = conn.execute(select(gerencia_config.c.email).where(gerencia_config.c.id==CONFIG_DIRECCION)).scalar()
        valor = (row or '').strip().lower()
        if not valor or valor == CUENTA_PRUEBAS.lower():
            return ''
        return valor
    except Exception:
        return ''

def roles_permitidos(email, settings):
    correo = email.strip().lower()
    if correo == CUENTA_PRUEBAS.lower():
        return list(ROLES)
    gerencia = correo_gerencia()
    if correo and correo == gerencia:
        return ['gerencia']
    return []

def sedes_perfil(email, rol, settings, roles=None):
    if roles is None: roles = roles_permitidos(email, settings)
    if rol not in roles: return []
    return list(SEDES)


def puede_usar_ruta(rol, metodo, ruta):
    if rol=='propietario':
        return metodo=='GET' and (ruta.startswith('/api/v1/inventario/') or ruta in (
            '/api/v1/finanzas/resumen','/api/v1/instalaciones/ventas/resumen','/api/v1/operacion/informe','/api/v1/operacion/envios'))
    if ruta.startswith('/api/v1/operacion/'):
        return rol in ('gerencia','administrador','propietario')
    if ruta=='/api/v1/caja'  or ruta.startswith('/api/v1/caja/'):
        return rol in ('gerencia','administrador')
    if ruta.startswith('/api/v1/instalaciones/operacion/'):
        return rol=='administrador' and metodo in ('GET','PUT')
    if ruta == '/api/v1/checklist/conteos':
        return rol=='gerencia' and metodo=='GET'
    if ruta == '/api/v1/checklist' or ruta.startswith('/api/v1/checklist/'):
        return rol in ('gerencia','administrador') and metodo in ('GET','POST','PUT')
    if ruta == '/api/v1/agenda/agentes':
        return rol=='gerencia' or (metodo=='GET' and rol=='call_center')
    if ruta == '/api/v1/agenda' or ruta.startswith('/api/v1/agenda/'):
        return rol in ('gerencia','call_center') or (rol=='administrador' and metodo in ('GET','PUT','POST'))
    if ruta == '/api/v1/pagos' or ruta.startswith('/api/v1/pagos/'):
        if rol=='gerencia':
            return True
        if rol=='propietario':
            return (metodo=='GET' and (ruta=='/api/v1/pagos/cortes' or (ruta.startswith('/api/v1/pagos/items/') and ruta.endswith('/comprobante')))) or (metodo=='POST' and ruta.startswith('/api/v1/pagos/items/') and ruta.endswith('/pagar'))
        return rol=='administrador' and ((metodo=='GET' and ruta in ('/api/v1/pagos/empleados','/api/v1/pagos/asistencias')) or (metodo=='PUT' and ruta=='/api/v1/pagos/asistencias'))
    if ruta == '/api/v1/finanzas/resumen':
        return metodo=='GET' and rol in ('gerencia','propietario')
    if rol == 'gerencia':
        if metodo=='POST' and ruta.startswith('/api/v1/recepcion/'):return False
        # Gerencia consulta instalaciones por sede; su registro corresponde al administrador.
        return not (metodo == 'POST' and ruta.rstrip('/') in ('/api/v1/instalaciones','/api/v1/instalaciones/registro','/api/v1/instalaciones/preview'))
    if rol == 'propietario':
        return metodo == 'GET' and ruta == '/api/v1/instalaciones/ventas/resumen'
    if rol == 'instalador':
        return (metodo == 'GET' and ruta in ('/api/v1/mi-trabajo','/api/v1/mi-trabajo/buscar')) or (metodo == 'POST' and ruta == '/api/v1/mi-trabajo/confirmar')
    if rol == 'administrador':
        # Operaciones actuales de registro/consulta de su sede; no habilita gestión de cuentas.
        return ruta != '/api/v1/instalaciones/ventas/resumen' and ruta.startswith(('/api/v1/instalaciones','/api/v1/clientes','/api/v1/vehiculos','/api/v1/inventario','/api/v1/recepcion/'))
    return False
