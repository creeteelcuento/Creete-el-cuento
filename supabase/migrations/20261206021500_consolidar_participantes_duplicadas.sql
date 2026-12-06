create or replace function public.consolidar_participantes_duplicadas_por_correo(
    p_correo text
)
returns table (canonical_id bigint, merged_ids bigint[])
language plpgsql
security definer
set search_path = pg_catalog, public
as $$
declare
    correo_normalizado text;
    nombre_participante text;
    ids_duplicados bigint[];
begin
    if auth.uid() is null then
        raise exception 'Se requiere una sesión autenticada.'
            using errcode = '42501';
    end if;

    correo_normalizado := lower(btrim(p_correo));
    if correo_normalizado is null or correo_normalizado = '' then
        raise exception 'Se requiere un correo válido.'
            using errcode = '22023';
    end if;

    select p.id, p.nombre
    into canonical_id, nombre_participante
    from public."Participantes" p
    where lower(btrim(p.correo)) = correo_normalizado
    order by (nullif(btrim(p.url_carta_compromiso), '') is not null) desc, p.id
    limit 1;

    if not found then
        raise exception 'No se encontró una participante con ese correo.'
            using errcode = 'P0002';
    end if;

    select array_agg(p.id order by p.id)
    into ids_duplicados
    from public."Participantes" p
    where lower(btrim(p.correo)) = correo_normalizado
      and p.id <> canonical_id;

    merged_ids := coalesce(ids_duplicados, '{}'::bigint[]);
    if cardinality(merged_ids) = 0 then
        return next;
        return;
    end if;

    insert into public."Asistencia_actividad" as asistencia (
        actividad_id,
        participante_id,
        asistio
    )
    select actividad_id, canonical_id, bool_or(asistio)
    from public."Asistencia_actividad"
    where participante_id = any(merged_ids)
    group by actividad_id
    on conflict (actividad_id, participante_id)
    do update set asistio = asistencia.asistio or excluded.asistio;

    update public."Pagos"
    set participante_id = canonical_id
    where participante_id = any(merged_ids);

    update public."Becas"
    set participante_id = canonical_id
    where participante_id = any(merged_ids);

    delete from public."Asistencia_actividad"
    where participante_id = any(merged_ids);

    insert into public.historial_acciones (
        created_at,
        usuario_responsable,
        tipo_accion,
        detalle
    )
    values (
        now(),
        coalesce(auth.jwt() ->> 'email', 'sistema@desconocido.com'),
        'Consolidación de participantes duplicadas',
        format(
            'Se consolidaron %s registro(s) duplicado(s) de %s (%s), conservando el registro con carta cuando existe.',
            cardinality(merged_ids),
            nombre_participante,
            correo_normalizado
        )
    );

    delete from public."Participantes"
    where id = any(merged_ids);

    return next;
end;
$$;

revoke all privileges on function public.consolidar_participantes_duplicadas_por_correo(text)
    from public, anon;
grant execute on function public.consolidar_participantes_duplicadas_por_correo(text)
    to authenticated;

notify pgrst, 'reload schema';
