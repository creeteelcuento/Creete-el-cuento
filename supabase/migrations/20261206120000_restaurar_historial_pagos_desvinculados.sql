-- Los pagos deben seguir disponibles aunque la participante asociada haya sido
-- eliminada y Pagos.participante_id haya quedado en NULL.
create or replace function public.obtener_pagos_historial()
returns setof public."Pagos"
language plpgsql
security definer
set search_path = pg_catalog, public
as $$
begin
    if auth.uid() is null then
        raise exception 'Se requiere una sesión autenticada.'
            using errcode = '42501';
    end if;

    return query
    select p.*
    from public."Pagos" p;
end;
$$;

revoke all privileges on function public.obtener_pagos_historial()
    from public, anon;
grant execute on function public.obtener_pagos_historial()
    to authenticated;

notify pgrst, 'reload schema';
