from __future__ import annotations

from collections.abc import Callable
from datetime import date
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill


CABECERAS_HISTORIAL_FINANCIERO = [
    "Fecha",
    "Tipo",
    "Participante o donante",
    "Monto",
    "Método",
    "Comprobante",
]
ANCHOS_COLUMNAS_HISTORIAL_FINANCIERO = [14, 18, 30, 18, 22, 18]


def filas_historial_financiero(
    pagos: list[dict[str, Any]],
    donaciones: list[dict[str, Any]],
    nombre_participante: Callable[[dict[str, Any]], str],
    formatear_fecha: Callable[[date | None], str],
    formatear_monto: Callable[[float], str],
) -> list[list[str]]:
    movimientos = []

    for pago in pagos:
        movimientos.append((
            (
                pago["fecha"],
                str(pago.get("creado_en") or ""),
                str(pago.get("id") or ""),
            ),
            [
                formatear_fecha(pago["fecha"]),
                "Membresía",
                nombre_participante(pago),
                formatear_monto(pago["monto"]),
                str(pago.get("metodo") or ""),
                "Sí" if pago.get("comprobante_url") else "—",
            ],
        ))

    for donacion in donaciones:
        movimientos.append((
            (
                donacion["fecha"],
                str(donacion.get("creado_en") or ""),
                str(donacion.get("id") or ""),
            ),
            [
                formatear_fecha(donacion["fecha"]),
                "Donación",
                str(donacion["donante"]),
                formatear_monto(donacion["monto"]),
                "",
                "Sí" if donacion.get("comprobante_url") else "—",
            ],
        ))

    movimientos.sort(key=lambda movimiento: movimiento[0], reverse=True)
    return [fila for _, fila in movimientos]


def crear_excel_historial_financiero(filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Historial financiero"
    hoja.append(CABECERAS_HISTORIAL_FINANCIERO)

    for fila in filas:
        hoja.append(fila)
        numero_fila = hoja.max_row
        for numero_columna, celda in enumerate(hoja[numero_fila], start=1):
            if isinstance(celda.value, str):
                celda.data_type = "s"
            celda.alignment = Alignment(
                vertical="top",
                wrap_text=numero_columna == 3,
            )

    for celda in hoja[1]:
        celda.font = Font(bold=True, color="211A06")
        celda.fill = PatternFill("solid", fgColor="F2C230")
        celda.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True,
        )
    hoja.row_dimensions[1].height = 30
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = hoja.dimensions

    for numero_columna, ancho in enumerate(
        ANCHOS_COLUMNAS_HISTORIAL_FINANCIERO,
        start=1,
    ):
        hoja.column_dimensions[
            hoja.cell(1, numero_columna).column_letter
        ].width = ancho

    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
