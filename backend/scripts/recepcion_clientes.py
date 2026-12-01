"""Crear la bandeja privada de recepción. No modifica instalaciones existentes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text
from app.db.session import engine
from app.db.recepcion_tables import metadata
if __name__=='__main__' and '--apply' in sys.argv:
 with engine.begin() as conn:
  metadata.create_all(conn)
  conn.execute(text('ALTER TABLE public.recepciones_clientes ENABLE ROW LEVEL SECURITY'))
  conn.execute(text('REVOKE ALL ON public.recepciones_clientes FROM anon, authenticated'))
 print('Bandeja de recepción creada con acceso privado por servidor.')
