# Resumen del dueño y pagos al equipo

Soy Serna tiene un resumen mensual de ventas e importes recibidos, por sede y medio de pago. El mes corresponde a la fecha de instalación; no es utilidad neta ni un extracto bancario por fecha de abono. Excluye ventas anuladas y futuras.

## Operación

1. Gerencia abre **Pagos → Preparar pagos → Cuentas y tarifas del equipo**. Registra la cuenta del beneficiario y una tarifa con fecha de inicio por empleado.
2. El administrador registra **Asistencia**, **Festivo remunerado** o **No asistió** por fecha. Gerencia puede revisarlo. Un día solo puede tener una clasificación.
3. Al terminar el corte, Gerencia selecciona sede, fechas y personas. El borrador calcula días remunerados, trabajos confirmados y los conceptos configurados.
4. Gerencia revisa el desglose y da el visto bueno. El dueño solo recibe cortes aprobados.
5. El dueño transfiere desde su banco y registra fecha, referencia y comprobante PDF/JPG/PNG. La plataforma no ejecuta transferencias. El pago registrado es inmutable.

Las tarifas no se presuponen por cargo. Los conceptos configurados se suman. El ejemplo acordado de El Carmen es $33.333 por día asistido o festivo validado, más $25.000 por vidrio/lado confirmado. Salarios fijos requieren un mes completo o una quincena calendario completa (1–15 o 16–fin); no se prorratean automáticamente. Las comisiones se configuran explícitamente sobre las ventas de la sede. Los cortes de instaladores pueden tener fechas diferentes de los de administradores, seleccionando empleados distintos.

Los trabajos se identifican por el correo del empleado y los registros confirmados del instalador; no se emparejan nombres ni se estiman trabajos sin confirmar. La tarifa de esta liquidación usa la fecha de instalación. Los importes históricos del apartado Mi trabajo permanecen como fueron registrados: esta configuración gobierna la liquidación del nuevo apartado Pagos.

No se permiten periodos superpuestos para el mismo empleado. Un borrador reserva el periodo: si es necesario corregir asistencias, se cancela y se prepara nuevamente. Al aprobar se recalcula y se rechaza cualquier cambio respecto del borrador revisado. Las nuevas tarifas no afectan periodos aprobados. Las cuentas de los pagos conservan los datos revisados al preparar el corte.

## Despliegue

Antes de publicar el servidor, ejecutar desde backend:

```
.venv/bin/python scripts/preparar_pagos.py --apply
```

Migración aditiva de cinco tablas privadas con RLS y revocación de acceso directo a anon/authenticated. No crea cuentas, tarifas, asistencias ni pagos ficticios. Las APIs requieren identidad verificada, sede y rol autorizado. Administradores no pueden consultar cuentas, cortes ni comprobantes. Gerencia prepara y aprueba; solo propietario puede registrar pagos realizados.

Validación: suite unittest del backend, compilación frontend y `frontend/tests/propietario-pagos.cjs` con jsdom.
