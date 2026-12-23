from __future__ import annotations

from datetime import date
from typing import Any


def beca_vigente(participante: dict[str, Any], beca: dict[str, Any] | None, hoy: date) -> bool:
    if beca is None:
        return str(participante.get("rol", "")).strip().casefold() == "becada"
    return (
        str(participante.get("rol", "")).strip().casefold() == "becada"
        and beca["estado"] == "Activa"
        and beca["inicio"] <= hoy <= beca["termino"]
    )


def beca_vencida(beca: dict[str, Any] | None, hoy: date) -> bool:
    return bool(
        beca
        and beca.get("estado") == "Activa"
        and beca["termino"] < hoy
    )


def beca_inactiva(beca: dict[str, Any] | None, hoy: date) -> bool:
    return bool(
        beca
        and (
            beca.get("estado") == "Revocada"
            or beca_vencida(beca, hoy)
        )
    )


def beca_en_alerta_o_vencida(
    beca: dict[str, Any] | None,
    hoy: date,
    dias_alerta: int,
) -> bool:
    return bool(
        beca
        and beca.get("estado") in {"Activa", "Revocada"}
        and beca["inicio"] <= hoy
        and (beca["termino"] - hoy).days <= dias_alerta
    )


def fechas_pago(
    participante: dict[str, Any],
    beca: dict[str, Any] | None,
    membresia: dict[str, date],
    hoy: date,
) -> tuple[date | None, date | None]:
    if beca is not None and str(participante.get("rol", "")).strip().casefold() == "becada" and (
        beca_vigente(participante, beca, hoy) or not membresia
    ):
        return beca["inicio"], beca["termino"]
    return membresia.get("inicio"), membresia.get("vencimiento")


def actividades_de_beca(
    actividades: list[dict[str, Any]], beca: dict[str, Any] | None, hoy: date
) -> list[dict[str, Any]]:
    if beca is None:
        return actividades
    hasta = min(beca["termino"], hoy)
    return [actividad for actividad in actividades if beca["inicio"] <= actividad["fecha"] <= hasta]


def becas_para_listado(
    participantes: list[dict[str, Any]], becas: list[dict[str, Any]]
) -> list[tuple[dict[str, Any], dict[str, Any] | None]]:
    ultimas: dict[Any, dict[str, Any]] = {}
    for beca in sorted(becas, key=lambda registro: registro["id"]):
        ultimas[beca["participante_id"]] = beca

    return [
        (participante, beca)
        for participante in participantes
        if (beca := ultimas.get(participante["id"])) is not None
        or str(participante.get("rol", "")).strip().casefold() == "becada"
    ]
