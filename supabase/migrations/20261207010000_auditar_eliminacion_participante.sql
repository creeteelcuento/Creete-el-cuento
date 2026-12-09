alter table public.historial_acciones enable row level security;
grant select, insert on table public.historial_acciones to authenticated;

drop policy if exists historial_acciones_authenticated_select
    on public.historial_acciones;
create policy historial_acciones_authenticated_select
    on public.historial_acciones
    for select
    to authenticated
    using (auth.uid() is not null);

drop policy if exists historial_acciones_authenticated_insert
    on public.historial_acciones;
create policy historial_acciones_authenticated_insert
    on public.historial_acciones
    for insert
    to authenticated
    with check (
        usuario_responsable = coalesce(auth.jwt() ->> 'email', 'sistema@desconocido.com')
    );

create or replace function public.eliminar_participante_conservar_pagos(
    p_participante_id bigint
)
returns void
language plpgsql
security definer
set search_path = pg_catalog, public
as $$
declare
    nombre_participante text;
begin
    if auth.uid() is null then
        raise exception 'Se requiere una sesión autenticada.'
            using errcode = '42501';
    end if;

    select nombre
    into nombre_participante
    from public."Participantes"
    where id = p_participante_id;

    if not found then
        raise exception 'La participante no existe.'
            using errcode = 'P0002';
    end if;

    -- El registro y la eliminación comparten transacción: nunca se borra sin auditar.
    insert into public.historial_acciones (
        created_at,
        usuario_responsable,
        tipo_accion,
        detalle
    )
    values (
        now(),
        coalesce(auth.jwt() ->> 'email', 'sistema@desconocido.com'),
        'Eliminación de participante',
        format('Se eliminó a %s; los pagos históricos se conservaron.', nombre_participante)
    );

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
