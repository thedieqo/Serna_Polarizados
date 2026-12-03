"""Agenda privada. Añade tablas y dos asesores de prueba sin modificar ventas."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text, select, insert
from app.db.session import engine
from app.db.agenda_tables import metadata, agentes
if __name__ == '__main__' and '--apply' in sys.argv:
    with engine.begin() as conn:
        metadata.create_all(conn)
        for tabla in ('call_center_agentes', 'agenda_citas'):
            conn.execute(text(f'ALTER TABLE public.{tabla} ENABLE ROW LEVEL SECURITY'))
            conn.execute(text(f'REVOKE ALL ON public.{tabla} FROM anon, authenticated'))
        for n in (1, 2):
            ident=f'prueba-{n}'
            if not conn.execute(select(agentes.c.id).where(agentes.c.id==ident)).first():
                conn.execute(insert(agentes).values(id=ident,nombre=f'Asesor de prueba {n}',email=None,activo=True))
    print('Agenda privada y dos asesores de prueba preparados.')
