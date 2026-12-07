"""Reconcilia fichas activas aprobadas con el acceso operativo; plan por defecto."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import select
from app.db.session import SessionLocal
from app.db.gerencia_tables import equipo
from app.db.personal_tables import fichas
from app.api.v1.personal import faltantes
from app.services.personal import sincronizar_instalador
from app.core.sedes import SEDES

def ejecutar(aplicar=False):
    with SessionLocal() as db:
        filas=db.execute(select(equipo, fichas.c.datos).join(fichas,fichas.c.empleado_id==equipo.c.id).where(
            equipo.c.activo.is_(True),fichas.c.estado=='activo',
            equipo.c.perfil.in_(['instalador','instalador_ppf'])).with_for_update()).mappings().all()
        aprobados=0
        for p in filas:
            if p['sede'] not in SEDES or faltantes(db,p,p['datos']):
                print('Omitida ficha incompleta o sede sin configuración:',p['id'])
                continue
            aprobados+=1
            if aplicar:
                sincronizar_instalador(db,p,p['sede'],True,'codex:autorizacion-usuario-2026-12-07')
        if aplicar:db.commit()
        print('Fichas activas verificadas:',aprobados,'—', 'sincronizadas' if aplicar else 'plan sin cambios')
if __name__=='__main__':ejecutar('--apply' in sys.argv)
