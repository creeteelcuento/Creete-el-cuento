from __future__ import annotations

from typing import Any

_ESTADOS_CON_ACCESO_ACTIVO = {"Pagado", "Por vencer", "Becado (exento)"}


def obtener_descripcion_profesional(participante: dict[str, Any]) -> str:
    descripcion = participante.get("descripcion_profesional") or participante.get("descripcion")
    return descripcion if isinstance(descripcion, str) else ""


def estado_participante(estado_guardado: str, estado_pago: str) -> str:
    if estado_pago in _ESTADOS_CON_ACCESO_ACTIVO:
        return "Activa"
    return estado_guardado
