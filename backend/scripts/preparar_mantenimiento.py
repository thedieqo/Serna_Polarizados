"""Prepara las tablas privadas de Mantenimiento de forma idempotente.

Uso:
  python scripts/preparar_mantenimiento.py --dry-run   # solo lectura, muestra estado y plan
  python scripts/preparar_mantenimiento.py --apply     # crea/ajusta tablas y siembra datos

El correo de Gerencia se siembra SIN asignar. La cuenta de Mantenimiento nunca
se escribe como correo de Gerencia; si una ejecución anterior la dejó ahí, se
normaliza a "sin asignar" y se registra el hecho en el historial.
"""
import sys
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text,select,insert,update,func
from app.db.session import engine
from app.db.mantenimiento_tables import pendientes,gerencia_config,gerencia_historial
from app.core.roles import CUENTA_PRUEBAS

TABLAS=('mantenimiento_pendientes','mantenimiento_gerencia_config','mantenimiento_gerencia_historial')
PPF='d12d686f-c49e-4f79-86a1-762a7a98360b'

def destino(c):
 db,host,user=c.execute(text("select current_database(),coalesce(host(inet_server_addr()),'local'),current_user")).one()
 print(f'BD destino: db={db} host={host} user={user}')

def existe(c,t):
 return c.execute(text('select to_regclass(:n)'),{'n':f'public.{t}'}).scalar() is not None

def estado(c):
 for t in TABLAS:
  if not existe(c,t): print(f'{t}: no existe');continue
  n=c.execute(text(f'select count(*) from public.{t}')).scalar()
  print(f'{t}: existe, filas={n}')
 if existe(c,'mantenimiento_gerencia_config'):
  r=c.execute(select(gerencia_config.c.email,gerencia_config.c.revision).where(gerencia_config.c.id=='actual')).first()
  if r:
   reservado=(r.email or '').strip().lower()==CUENTA_PRUEBAS.lower()
   print(f'gerencia actual: asignado={bool((r.email or "").strip())} revision={r.revision} reservado_mantenimiento={reservado}')
  else: print('gerencia actual: sin fila (se sembrará sin asignar)')

def preparar(c):
 print('Operaciones: crear tablas si faltan; permitir email nulo; RLS; revocar anon/authenticated;')
 print('sembrar pendiente PPF y configuración de Gerencia sin correo; normalizar correo reservado.')
 c.execute(text('SELECT pg_advisory_xact_lock(7421999)'))
 for t in (pendientes,gerencia_config,gerencia_historial):t.create(c,checkfirst=True)
 for t,col in (('mantenimiento_gerencia_config','email'),('mantenimiento_gerencia_historial','email_anterior'),('mantenimiento_gerencia_historial','email_nuevo')):
  c.execute(text(f'ALTER TABLE public.{t} ALTER COLUMN {col} DROP NOT NULL'))
 for t in TABLAS:
  c.execute(text(f'ALTER TABLE public.{t} ENABLE ROW LEVEL SECURITY'))
  c.execute(text(f'REVOKE ALL ON public.{t} FROM anon, authenticated'))
 if not c.execute(select(pendientes.c.id).where(pendientes.c.id==PPF)).first():
  c.execute(insert(pendientes).values(id=PPF,titulo='Definir el pago de PPF por sede',detalle='Consultar con Gerencia cómo se paga el full PPF en cada sede: porcentaje, valor fijo, salario o pagos por avances. Definir valores, base del cálculo, momento de liquidación y fecha de vigencia. Un PPF legítimamente en proceso no bloquea el salario fijo. No aplicar una tarifa de PPF hasta confirmar estas reglas.',estado='pendiente',revision=1,historial=[]))
 if not c.execute(select(gerencia_config.c.id).where(gerencia_config.c.id=='actual')).first():
  c.execute(insert(gerencia_config).values(id='actual',email=None,revision=1,updated_by='configuracion-inicial',updated_at=datetime.now(timezone.utc)))
 ahora=datetime.now(timezone.utc)
 normalizado=c.execute(update(gerencia_config).where(gerencia_config.c.id=='actual',func.lower(func.trim(gerencia_config.c.email))==CUENTA_PRUEBAS.lower()).values(email=None,revision=gerencia_config.c.revision+1,updated_by='configuracion-inicial',updated_at=ahora)).rowcount
 if normalizado:
  c.execute(insert(gerencia_historial).values(email_anterior=CUENTA_PRUEBAS,email_nuevo=None,motivo='Normalización: el correo de Mantenimiento no puede ser el correo de Gerencia.',actor='configuracion-inicial',created_at=ahora))
 print(f'Mantenimiento preparado. Normalizaciones={normalizado}.')
 print('Correo de Gerencia: sin asignar. Asígnalo desde la interfaz de Mantenimiento.')

if '--apply' not in sys.argv and '--dry-run' not in sys.argv:
 print(__doc__.strip());sys.exit(0)
contexto=engine.connect() if '--dry-run' in sys.argv else engine.begin()
with contexto as c:
 destino(c);estado(c)
 if '--apply' in sys.argv:preparar(c)
 else:print('Dry-run: no se ejecutó ninguna escritura.')
