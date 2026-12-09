from __future__ import annotations

from datetime import date, datetime, time
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill


CABECERAS = ["Fecha", "Hora", "Acción", "Responsable", "Detalle"]
ANCHOS_COLUMNAS = [14, 12, 30, 30, 72]


def crear_excel_historial(filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Historial"
    hoja.append(CABECERAS)

    for fila in filas:
        hoja.append(fila)
        numero_fila = hoja.max_row
        for numero_columna, celda in enumerate(hoja[numero_fila], start=1):
            if isinstance(celda.value, str):
                celda.data_type = "s"
            if numero_columna == 1 and isinstance(celda.value, (date, datetime)):
                celda.number_format = "DD/MM/YYYY"
            elif numero_columna == 2 and isinstance(celda.value, time):
                celda.number_format = "HH:MM"
            celda.alignment = Alignment(vertical="top", wrap_text=numero_columna == 5)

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
