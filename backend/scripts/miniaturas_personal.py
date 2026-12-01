"""Generate small private photos, preserving all original files."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import select,insert,func
from app.db.session import engine
from app.db.personal_tables import archivos,miniaturas
from app.services.fotos import miniatura
if __name__=='__main__' and '--apply' in sys.argv:
 with engine.begin() as conn:
  miniaturas.create(conn,checkfirst=True)
  ids=conn.execute(select(archivos.c.empleado_id).where(archivos.c.tipo=='foto',~archivos.c.empleado_id.in_(select(miniaturas.c.empleado_id)))).scalars().all()
  total=0;small=0;count=0
  for ident in ids:
   # Lock the source so concurrent replacement cannot leave a stale preview.
   data=conn.execute(select(archivos.c.contenido).where(archivos.c.empleado_id==ident,archivos.c.tipo=='foto').with_for_update()).scalar_one()
   preview=miniatura(data)
   if preview:
    conn.execute(insert(miniaturas).values(empleado_id=ident,contenido=preview));total+=len(data);small+=len(preview);count+=1
  print('Miniaturas creadas:',count,'Bytes originales:',total,'Bytes miniaturas:',small,flush=True)
