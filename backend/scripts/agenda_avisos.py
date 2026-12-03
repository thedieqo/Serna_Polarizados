"""Habilita recordatorios Web Push privados y revisión cada minuto."""
import sys,secrets,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text,select,insert
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
from app.db.session import engine
from app.db.agenda_push_tables import metadata,config
if __name__=='__main__' and '--apply' in sys.argv:
    with engine.begin() as c:
        metadata.create_all(c)
        for table in metadata.tables.values():
            c.execute(text(f'ALTER TABLE public.{table.name} ENABLE ROW LEVEL SECURITY'))
            c.execute(text(f'REVOKE ALL ON public.{table.name} FROM anon, authenticated'))
        if not c.execute(select(config.c.id)).first():
            k=ec.generate_private_key(ec.SECP256R1())
            privada=base64.urlsafe_b64encode(k.private_bytes(serialization.Encoding.DER,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())).decode().rstrip('=')
            publica=base64.urlsafe_b64encode(k.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)).decode().rstrip('=')
            c.execute(insert(config).values(id='principal',datos={'privada':privada,'publica':publica,'cron_token':secrets.token_urlsafe(48)}))
        c.execute(text('CREATE EXTENSION IF NOT EXISTS pg_cron'))
        c.execute(text('CREATE EXTENSION IF NOT EXISTS pg_net'))
        job="""select net.http_post(url:='https://serna-polarizados-api.onrender.com/internal/agenda-recordatorios',headers:=(select jsonb_build_object('Content-Type','application/json','Authorization','Bearer '||(datos->>'cron_token')) from public.agenda_push_config where id='principal'),body:='{}'::jsonb,timeout_milliseconds:=50000)"""
        c.execute(text("select cron.schedule('serna-agenda-recordatorios','* * * * *',:job)"),{'job':job})
    print('Recordatorios programados cada minuto. Las claves permanecen privadas.')
