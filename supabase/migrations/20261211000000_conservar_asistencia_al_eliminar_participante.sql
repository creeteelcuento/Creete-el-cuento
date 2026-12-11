create table if not exists public."Asistencia_actividad_historica" as
select
    actividad_id,
    participante_id as participante_id_historico,
    ''::text as participante_nombre,
    ''::text as participante_rol,
    asistio,
    now() as archivada_en
from public."Asistencia_actividad"
where false;

alter table public."Asistencia_actividad_historica"
    alter column actividad_id set not null,
    alter column participante_id_historico set not null,
    alter column participante_nombre set not null,
    alter column participante_rol set default '',
    alter column participante_rol set not null,
    alter column asistio set not null,
    alter column archivada_en set default now(),
    alter column archivada_en set not null;

do $$
begin
    if not exists (
        select 1
        from pg_constraint
        where conrelid = 'public."Asistencia_actividad_historica"'::regclass
          and contype = 'p'
    ) then
        alter table public."Asistencia_actividad_historica"
            add constraint asistencia_actividad_historica_pkey
            primary key (actividad_id, participante_id_historico);
    end if;

    if not exists (
        select 1
        from pg_constraint
        where conrelid = 'public."Asistencia_actividad_historica"'::regclass
          and contype = 'f'
          and confrelid = 'public."Actividades"'::regclass
    ) then
        alter table public."Asistencia_actividad_historica"
            add constraint asistencia_actividad_historica_actividad_id_fkey
            foreign key (actividad_id)
            references public."Actividades"(id)
            on delete cascade;
    end if;
end;
$$;

alter table public."Asistencia_actividad_historica" enable row level security;
grant select on table public."Asistencia_actividad_historica" to authenticated;

drop policy if exists asistencia_historica_authenticated_select
    on public."Asistencia_actividad_historica";
create policy asistencia_historica_authenticated_select
    on public."Asistencia_actividad_historica"
    for select
    to authenticated
    using (auth.uid() is not null);

create or replace function public.eliminar_participante_conservar_historial(
    p_participante_id bigint
)
returns void
language plpgsql
security definer
set search_path = pg_catalog, public
as $$
declare
    nombre_participante text;
    rol_participante text;
begin
    if auth.uid() is null then
        raise exception 'Se requiere una sesión autenticada.'
            using errcode = '42501';
    end if;

    select nombre, rol
    into nombre_participante, rol_participante
    from public."Participantes"
    where id = p_participante_id
    for update;

    if not found then
        raise exception 'La participante no existe.'
            using errcode = 'P0002';
    end if;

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
        format(
            'Se eliminó a %s; los pagos históricos y las asistencias se conservaron.',
            nombre_participante
        )
    );

    update public."Pagos"
    set participante_id = null
    where participante_id = p_participante_id;

    delete from public."Becas"
    where participante_id = p_participante_id;

    insert into public."Asistencia_actividad_historica" (
        actividad_id,
        participante_id_historico,
        participante_nombre,
        participante_rol,
        asistio
    )
    select
        actividad_id,
        p_participante_id,
        nombre_participante,
        coalesce(rol_participante, ''),
        asistio
    from public."Asistencia_actividad"
    where participante_id = p_participante_id
    on conflict (actividad_id, participante_id_historico)
    do update set
        participante_nombre = excluded.participante_nombre,
        participante_rol = excluded.participante_rol,
        asistio = excluded.asistio,
        archivada_en = now();

    delete from public."Asistencia_actividad"
    where participante_id = p_participante_id;

    delete from public."Participantes"
    where id = p_participante_id;
end;
$$;

revoke all privileges
    on function public.eliminar_participante_conservar_historial(bigint)
    from public, anon;
grant execute
    on function public.eliminar_participante_conservar_historial(bigint)
    to authenticated;

create or replace function public.eliminar_participante_conservar_pagos(
    p_participante_id bigint
)
returns void
language plpgsql
security definer
set search_path = pg_catalog, public
as $$
begin
    perform public.eliminar_participante_conservar_historial(p_participante_id);
end;
$$;

revoke all privileges
    on function public.eliminar_participante_conservar_pagos(bigint)
    from public, anon;
grant execute
    on function public.eliminar_participante_conservar_pagos(bigint)
    to authenticated;

notify pgrst, 'reload schema';
