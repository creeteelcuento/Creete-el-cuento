alter table public."Pagos"
    alter column participante_id drop not null;

do $$
declare
    fk_name text;
begin
    for fk_name in
        select conname
        from pg_constraint
        where contype = 'f'
          and conrelid = 'public."Pagos"'::regclass
          and confrelid = 'public."Participantes"'::regclass
    loop
        execute format('alter table public."Pagos" drop constraint %I', fk_name);
    end loop;
end;
$$;

alter table public."Pagos"
    add constraint "Pagos_participante_id_fkey"
    foreign key (participante_id)
    references public."Participantes"(id)
    on delete set null;

create or replace function public.eliminar_participante_conservar_pagos(
    p_participante_id bigint
)
returns void
language plpgsql
security definer
set search_path = pg_catalog, public
as $$
begin
    if auth.uid() is null then
        raise exception 'Se requiere una sesión autenticada.'
            using errcode = '42501';
    end if;

    if not exists (
        select 1
        from public."Participantes"
        where id = p_participante_id
    ) then
        raise exception 'La participante no existe.'
            using errcode = 'P0002';
    end if;

    update public."Pagos"
    set participante_id = null
    where participante_id = p_participante_id;

    delete from public."Becas"
    where participante_id = p_participante_id;

    delete from public."Asistencia_actividad"
    where participante_id = p_participante_id;

    delete from public."Participantes"
    where id = p_participante_id;
end;
$$;

revoke all privileges on function public.eliminar_participante_conservar_pagos(bigint)
    from public, anon;
grant execute on function public.eliminar_participante_conservar_pagos(bigint)
    to authenticated;

notify pgrst, 'reload schema';
