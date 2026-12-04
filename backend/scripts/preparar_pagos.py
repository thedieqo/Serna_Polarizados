"""Migración aditiva. No crea salarios, pagos ni asistencias de ejemplo."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text
from app.db.session import engine
from app.db.pagos_tables import TABLAS

def preparar(aplicar=False):
 print('Preparar tablas privadas de pagos, tarifas fechadas y asistencias. Sin modificar datos existentes.')
 if not aplicar:return
 with engine.begin() as c:
  c.execute(text('SELECT pg_advisory_xact_lock(7421998)'))
  for t in TABLAS:
   t.create(c,checkfirst=True)
   c.execute(text(f'ALTER TABLE public."{t.name}" ENABLE ROW LEVEL SECURITY'))
   c.execute(text(f'REVOKE ALL ON public."{t.name}" FROM anon, authenticated'))
 print('Tablas de pagos preparadas.')
if __name__=='__main__':preparar('--apply' in sys.argv)
