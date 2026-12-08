"""Migración aditiva: no inventa saldos ni modifica movimientos existentes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text
from app.db.session import engine
from app.db.caja_tables import config,gastos,cierres,accesos
from app.core.sedes import SEDES
if __name__=='__main__':
 if '--apply' not in sys.argv:print('Plan: crear apertura, gastos, cierres y correo administrador por sede.')
 else:
  with engine.begin() as c:
   accesos.create(c,checkfirst=True)
   c.execute(text('ALTER TABLE public.sede_acceso_administrador ENABLE ROW LEVEL SECURITY'))
   for sede in SEDES.values():
    c.execution_options(schema_translate_map={None:sede['schema']})
    for t in (config,gastos,cierres):
     t.create(c,checkfirst=True)
     c.execute(text('ALTER TABLE "'+sede['schema']+'"."'+t.name+'" ENABLE ROW LEVEL SECURITY'))
  print('Tablas preparadas, sin saldos ni correos asignados.')
