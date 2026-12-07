import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text,select,insert
from app.db.session import engine
from app.db.mantenimiento_tables import pendientes
if '--apply' not in sys.argv:
 print('Crea la lista privada de Mantenimiento y el pendiente de tarifas PPF.')
else:
 with engine.begin() as c:
  c.execute(text('SELECT pg_advisory_xact_lock(7421999)'))
  pendientes.create(c,checkfirst=True)
  c.execute(text('ALTER TABLE public.mantenimiento_pendientes ENABLE ROW LEVEL SECURITY'))
  c.execute(text('REVOKE ALL ON public.mantenimiento_pendientes FROM anon, authenticated'))
  ident='d12d686f-c49e-4f79-86a1-762a7a98360b'
  if not c.execute(select(pendientes.c.id).where(pendientes.c.id==ident)).first():
   c.execute(insert(pendientes).values(id=ident,titulo='Definir el pago de PPF por sede',detalle='Consultar con Gerencia cómo se paga el full PPF en cada sede: porcentaje, valor fijo, salario o pagos por avances. Definir valores, base del cálculo, momento de liquidación y fecha de vigencia. Un PPF legítimamente en proceso no bloquea el salario fijo. No aplicar una tarifa de PPF hasta confirmar estas reglas.',estado='pendiente',revision=1,historial=[]))
 print('Mantenimiento preparado; pendiente PPF conservado sin duplicados.')
