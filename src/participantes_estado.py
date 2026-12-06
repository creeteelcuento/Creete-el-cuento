from __future__ import annotations

from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

_ESTADOS_CON_ACCESO_ACTIVO = {"Pagado", "Por vencer", "Becado (exento)"}
try:
    _TZ = ZoneInfo("America/Santiago")
except Exception:
    _TZ = None


def obtener_descripcion_profesional(participante: dict[str, Any]) -> str:
    descripcion = participante.get("descripcion_profesional") or participante.get("descripcion")
    return descripcion if isinstance(descripcion, str) else ""


def estado_participante(estado_guardado: str, estado_pago: str) -> str:
    if estado_pago in _ESTADOS_CON_ACCESO_ACTIVO:
        return "Activa"
    return estado_guardado


def actividades_desde_ingreso(
    participante: dict[str, Any],
    actividades: list[dict[str, Any]],
    fecha_ingreso_alternativa: date | str | None = None,
) -> list[dict[str, Any]]:
    creado_en = participante.get("creado_en") or fecha_ingreso_alternativa
    if not creado_en:
        return list(actividades)

    try:
        if isinstance(creado_en, datetime):
            creado = creado_en
        elif isinstance(creado_en, date):
            creado = datetime.combine(creado_en, datetime.min.time())
        else:
            texto = str(creado_en).strip()
            try:
                creado = datetime.fromisoformat(texto.replace("Z", "+00:00"))
            except ValueError:
                creado = datetime.combine(date.fromisoformat(texto[:10]), datetime.min.time())
    except (TypeError, ValueError, OverflowError):
        return list(actividades)

    if creado.tzinfo is not None:
        creado = creado.astimezone(_TZ) if _TZ else creado.astimezone()
    fecha_ingreso = creado.date()

    elegibles = []
    for actividad in actividades:
        fecha = actividad.get("fecha")
        if isinstance(fecha, datetime):
            fecha = fecha.date()
        elif not isinstance(fecha, date):
            try:
                fecha = date.fromisoformat(str(fecha)[:10])
            except (TypeError, ValueError):
                continue
        if fecha >= fecha_ingreso:
            elegibles.append(actividad)
    return elegibles
