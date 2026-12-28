BEGIN;
CREATE TABLE IF NOT EXISTS public.blackpol_operacion (
 sede text NOT NULL, tipo text NOT NULL, clave text NOT NULL,
 datos jsonb NOT NULL, PRIMARY KEY (sede,tipo,clave)
);
ALTER TABLE public.blackpol_operacion ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.blackpol_operacion FROM PUBLIC, anon, authenticated;
COMMIT;
