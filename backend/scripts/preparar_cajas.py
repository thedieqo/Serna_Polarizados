"""Crea tablas adicionales por sede; no altera existencias ni consumos anteriores."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text
from app.db.session import engine
from app.db.registro_tables import metadata,material_ingresos,material_piezas,material_eventos
from app.core.sedes import SEDES

def preparar():
 with engine.begin() as conn:
  conn.execute(text('SELECT pg_advisory_xact_lock(7421999)'))
  for sede,c in SEDES.items():
   schema=c['schema'];conn.execution_options(schema_translate_map={None:schema})
   tablas=[material_ingresos,material_piezas,material_eventos];metadata.create_all(conn,tables=tablas)
   for t in tablas:
    conn.execute(text(f'ALTER TABLE "{schema}"."{t.name}" ENABLE ROW LEVEL SECURITY'))
    conn.execute(text(f'REVOKE ALL ON "{schema}"."{t.name}" FROM anon, authenticated'))
   print(sede,'preparado')
if __name__=='__main__':
 if '--apply' not in sys.argv:print('Usa --apply para crear las tablas adicionales.')
 else:preparar()
