from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill


CABECERAS = [
    "Fecha",
    "Período",
    "Tipo",
    "Actividad",
    "Modalidad",
    "Participante",
    "Rol",
    "Asistencia",
]

ANCHOS_COLUMNAS = [14, 12, 18, 32, 18, 26, 24, 16]


def filas_asistencia_archivada(
    actividad: dict[str, Any],
    periodo: str,
    registros: list[dict[str, Any]],
) -> list[list[Any]]:
    filas = []
    for registro in registros:
        if registro["actividad_id"] != actividad["id"]:
            continue
        filas.append([
            actividad["fecha"],
            periodo,
            actividad["tipo"],
            actividad["nombre"],
            actividad["modalidad"],
            registro["participante_nombre"],
            registro.get("participante_rol") or "",
            "Presente" if registro["asistio"] else "Ausente",
        ])
    return filas


def crear_excel_asistencia(filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Asistencia"
    hoja.append(CABECERAS)

    for fila in filas:
        hoja.append(fila)
        numero_fila = hoja.max_row
        for numero_columna, celda in enumerate(hoja[numero_fila], start=1):
            if isinstance(celda.value, str):
                celda.data_type = "s"
            if numero_columna == 1 and isinstance(celda.value, (date, datetime)):
                celda.number_format = "DD/MM/YYYY"
            celda.alignment = Alignment(vertical="top", wrap_text=numero_columna == 4)

    for celda in hoja[1]:
        celda.font = Font(bold=True, color="211A06")
        celda.fill = PatternFill("solid", fgColor="F2C230")
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    hoja.row_dimensions[1].height = 30
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = hoja.dimensions

    for numero_columna, ancho in enumerate(ANCHOS_COLUMNAS, start=1):
        hoja.column_dimensions[hoja.cell(1, numero_columna).column_letter].width = ancho

    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
