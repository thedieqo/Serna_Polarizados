# Entrada privada y perfiles — primera etapa

La portada ofrece Gerencia, Propietario, Administrador, Instalador, Call center y Mantenimiento. El perfil elegido se envía como `X-Rol`, pero el servidor lo contrasta con la cuenta de Google verificada y restringe las rutas. Elegir una tarjeta no concede permisos a una cuenta no autorizada.

Por autorización expresa, `diegonangumaw@gmail.com` reúne todos los perfiles de prueba, incluida la cuenta privada de Mantenimiento. Solo el correo designado para Dirección General puede entrar además de Diego, y únicamente a Dirección General. El QR de asistencia verifica la cuenta de Google de la ficha activa de esa sede sin conceder acceso al panel. Esta cuenta temporal reúne privilegios; para operación real se necesitan cuentas personales y asignaciones independientes.

- Gerencia: acceso a las operaciones existentes en cualquiera de las sedes, seleccionando sede al ingresar.
- Propietario: consulta de ventas, agenda e inventario por sede. No permite escrituras ni acceso al registro de clientes.
- Administración: registro, historial e inventario de sus sedes autorizadas. No accede a reportes generales de remuneraciones.
- Instalador: acceso únicamente al espacio personal. Sin asignación de trabajador confirmada, muestra sin asignación y no devuelve registros de otros instaladores.
- Mantenimiento: espacio privado de la cuenta temporal; configura el correo de Gerencia y gestiona los pendientes del software. No concede permisos de sede por sí mismo.

## Mantenimiento y correo de Gerencia

La cuenta privada de Mantenimiento es `diegonangumaw@gmail.com`. Solo esa identidad de Google verificada puede entrar a `/api/v1/mantenimiento/*`; no basta con elegir la tarjeta de Mantenimiento en la portada. Las tablas de Mantenimiento tienen RLS activo y no otorgan permisos a `anon` ni a `authenticated`.

El correo de Gerencia se guarda en `mantenimiento_gerencia_config` (fila `actual`) y se consulta en cada solicitud. No hay un correo fijo en el código ni en la configuración de despliegue. El estado inicial es **sin asignar**: el correo queda en `NULL`, la revisión en `1` y el historial vacío. Mientras no se asigne, ninguna cuenta recibe el perfil de Gerencia por ese medio; la cuenta de Mantenimiento conserva todos los perfiles por autorización expresa de pruebas.

Asignación o cambio desde la interfaz:
1. Entrar a Mantenimiento con la cuenta privada.
2. En “Configuración de Gerencia”, escribir el correo de la Gerente y un motivo de 10 a 300 caracteres.
3. Confirmar el cambio. La interfaz muestra el correo anterior y el nuevo antes de guardar.
4. El servidor valida el formato del correo, la revisión y el motivo. Rechaza el correo de Mantenimiento, el mismo correo actual y una revisión obsoleta.
5. La configuración y el historial se guardan en una sola transacción. La primera asignación usa revisión `0`; las siguientes usan la revisión vigente.

Revocación: el correo anterior pierde Gerencia en la siguiente solicitud al servidor, sin esperar a que expire un token ni a un despliegue. El correo nuevo obtiene Gerencia al iniciar sesión o al refrescar sus accesos. La cuenta de Mantenimiento nunca puede ser el correo de Gerencia.

Historial: cada cambio registra correo anterior, correo nuevo, motivo, responsable (`actor`) y fecha. La interfaz muestra los últimos 20 registros, del más reciente al más antiguo. No se puede editar ni borrar el historial desde la interfaz.

Restricciones de seguridad: no se otorga Gerencia a cuentas no autorizadas; el correo de Gerencia no puede ser la cuenta de Mantenimiento; los cambios requieren identidad verificada; las tablas no son accesibles con la clave pública; y el correo real debe asignarse solo cuando la Gerente designada lo confirme.

## Funciones aún pendientes

La apertura de sedes y la habilitación de otros correos siguen configurándose en el servidor. El único correo editable desde la interfaz es el de Gerencia, desde Mantenimiento. Los gastos operativos y utilidad neta tampoco están registrados: no se presentan cifras inventadas.

El siguiente flujo acordado de clientes queda para una etapa posterior: QR, nombre completo, tipo y número de documento, correo, teléfono, sede, vehículo, placa, tecnología, valor y medio de pago; recepción por Administración, datos protegidos y aprobación de Gerencia para cambios. Antes de implementarlo se definirá qué valores confirma el cliente y cuáles valida el servidor, protección contra envíos abusivos y trazabilidad de aprobaciones.

## Ampliación solicitada: ejecución por instaladores

El perfil Instalador debe registrar el trabajo realizado, no limitarse a consultar ganancias:
- Cuenta creada o aprobada exclusivamente por Gerencia, asociada a trabajador y sede.
- Búsqueda por placa dentro de la sede autorizada.
- Selección de vidrios individuales: parabrisas, laterales por lado/posición, luneta y techos; categorías de vehículos grandes por definir.
- Registro de metros lineales realmente cortados por tecnología, opacidad y material.
- Confirmación del trabajo, consumo trazable e importes ganados por el trabajador.

Pendiente confirmar: orden venta/trabajo, consumo directo frente a reserva y tarifas por vidrio individual y vehículo grande. No aplicar consumo real además del automático actual: el cambio requiere una transición explícita que evite doble descuento, repetición de confirmaciones y doble liquidación. La cuenta de prueba aún no se asocia a un instalador concreto.
