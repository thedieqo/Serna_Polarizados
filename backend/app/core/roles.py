"""Perfiles autorizados por servidor. Cuenta temporal explícita para pruebas."""
from app.core.sedes import SEDES, permitidas
ROLES = ('gerencia','propietario','administrador','instalador','call_center')
CUENTA_PRUEBAS = 'diegonangumaw@gmail.com'

def roles_permitidos(email, settings):
    if email.lower() == CUENTA_PRUEBAS:
        return list(ROLES)
    return ['administrador'] if permitidas(email, settings) else []

def sedes_perfil(email, rol, settings):
    if rol not in roles_permitidos(email, settings): return []
    if rol in ('gerencia','propietario','call_center'): return list(SEDES)
    return permitidas(email, settings)


def puede_usar_ruta(rol, metodo, ruta):
    if ruta == '/api/v1/agenda/agentes':
        return rol=='gerencia' or (metodo=='GET' and rol=='call_center')
    if ruta == '/api/v1/agenda' or ruta.startswith('/api/v1/agenda/'):
        return rol in ('gerencia','call_center') or (rol=='administrador' and metodo in ('GET','PUT','POST'))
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
