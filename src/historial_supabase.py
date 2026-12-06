"""Persistencia de acciones del historial en Supabase."""

from __future__ import annotations

from datetime import datetime
from typing import Any


def guardar_accion(
    cliente: Any,
    usuario_responsable: str,
    tipo_accion: str,
    detalle: str,
    url_comprobante: str | None = None,
    evitar_duplicado_desde: datetime | str | None = None,
) -> bool:
    tabla = cliente.table("historial_acciones")
    if evitar_duplicado_desde is not None:
        desde = (
            evitar_duplicado_desde.isoformat()
            if isinstance(evitar_duplicado_desde, datetime)
            else evitar_duplicado_desde
        )
        existentes = (
            tabla.select("id")
            .eq("tipo_accion", tipo_accion)
            .eq("detalle", detalle)
            .gte("created_at", desde)
            .limit(1)
            .execute()
        )
        if existentes.data:
            return False

    tabla.insert({
        "usuario_responsable": usuario_responsable,
        "tipo_accion": tipo_accion,
        "detalle": detalle,
        "url_comprobante": url_comprobante,
    }).execute()
    return True


def fusionar_logs_locales(
    logs_persistidos: list[dict[str, Any]],
    logs_locales: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    eventos_persistidos: dict[tuple[Any, Any], list[dict[str, Any]]] = {}
    for evento in logs_persistidos:
        if evento.get("accion") != "Registro de pago":
            clave = (evento.get("accion"), evento.get("detalle"))
            eventos_persistidos.setdefault(clave, []).append(evento)

    locales_sin_duplicar = []
    for evento in logs_locales:
        if evento.get("accion") == "Registro de pago":
            continue
        clave = (evento.get("accion"), evento.get("detalle"))
        candidatos = eventos_persistidos.get(clave, [])
        indice = next(
            (
                i for i, persistido in enumerate(candidatos)
                if abs((evento["ts"] - persistido["ts"]).total_seconds()) <= 5
            ),
            None,
        )
        if indice is None:
            locales_sin_duplicar.append(evento)
            continue

        persistido = candidatos.pop(indice)
        for campo in ("archivo_nombre", "archivo_bytes"):
            if not persistido.get(campo) and evento.get(campo):
                persistido[campo] = evento[campo]

    return [*logs_persistidos, *locales_sin_duplicar]
