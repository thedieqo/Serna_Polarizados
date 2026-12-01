"""Allow administrator/assistant email sharing, retaining per-role uniqueness."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text
from app.db.session import engine
from app.db.gerencia_tables import equipo
if __name__=='__main__' and '--apply' in sys.argv:
 with engine.begin() as conn:
  conn.execute(text("SET LOCAL lock_timeout='10s'"))
  conn.execute(text('SELECT pg_advisory_xact_lock(7421983)'))
  # Discover only the old single-column email unique constraint.
  names=conn.execute(text("""SELECT c.conname FROM pg_constraint c
   JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attname='email'
   WHERE c.conrelid='public.gerencia_equipo'::regclass AND c.contype='u' AND c.conkey=ARRAY[a.attnum]""")).scalars().all()
  for name in names:
   quoted=conn.dialect.identifier_preparer.quote(name)
   conn.execute(text('ALTER TABLE public.gerencia_equipo DROP CONSTRAINT '+quoted))
  for index in equipo.indexes:index.create(conn,checkfirst=True)
 print('Correos compartidos habilitados; registros existentes conservados.')
