"""Retira el supuesto de 200 m sin borrar movimientos históricos ni consumos."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text
from app.db.session import engine
from app.core.sedes import SEDES
if __name__=='__main__':
    if '--apply' not in sys.argv:
        print('Usar --apply para marcar como pendiente el saldo basado solo en la carga automática de 200 m.')
    else:
        with engine.begin() as conn:
            conn.execute(text('SELECT pg_advisory_xact_lock(7421982)'))
            for config in SEDES.values():
                schema=config['schema']
                conn.execute(text(f'ALTER TABLE "{schema}".inventario ALTER COLUMN disponible_cm DROP NOT NULL'))
                rows=conn.execute(text(f'''UPDATE "{schema}".inventario i SET disponible_cm=NULL
                    WHERE disponible_cm IS NOT NULL
                    AND EXISTS (SELECT 1 FROM "{schema}".inventario_movimientos m WHERE m.sku=i.sku AND m.motivo='Existencia inicial · 1 rollo de 200 m' AND m.cantidad_cm=20000)
                    AND NOT EXISTS (SELECT 1 FROM "{schema}".inventario_movimientos m WHERE m.sku=i.sku AND m.cantidad_cm>0 AND m.motivo!='Existencia inicial · 1 rollo de 200 m')
                    RETURNING sku''')).all()
                for (sku,) in rows:
                    conn.execute(text(f'''INSERT INTO "{schema}".inventario_movimientos (sku,cantidad_cm,motivo) VALUES (:sku,0,'Saldo pendiente de medir: carga automática de 200 m no verificada')'''),{'sku':sku})
                print(schema,len(rows),'saldos pendientes; consumos conservados')
