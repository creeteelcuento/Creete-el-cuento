from __future__ import annotations

import csv
from io import BytesIO
from io import StringIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


COLUMNAS = [
    ("id", "ID"),
    ("nombre", "Nombre"),
    ("correo", "Correo electrónico"),
    ("telefono", "Teléfono"),
    ("pais", "País"),
    ("rol", "Rol"),
    ("estado", "Estado"),
    ("descripcion", "Descripción profesional"),
    ("inicio", "Inicio de vigencia"),
    ("vence", "Vencimiento"),
    ("motivo_beca", "Motivo de beca"),
    ("estado_beca", "Estado de beca"),
    ("inicio_beca", "Inicio de beca"),
    ("fin_beca", "Fin de beca"),
    ("carta", "Carta de compromiso"),
]

COLUMNAS_FECHA = {"inicio", "vence", "inicio_beca", "fin_beca"}


def crear_csv_participantes(filas: list[dict[str, Any]]) -> bytes:
    """Crea un CSV compatible con Excel, con fechas legibles y celdas seguras."""
    salida = StringIO(newline="")
    escritor = csv.writer(salida, lineterminator="\r\n")
    escritor.writerow([titulo for _, titulo in COLUMNAS])

    for fila in filas:
        valores = []
        for clave, _ in COLUMNAS:
            valor = fila.get(clave)
            if valor is None:
                valor = ""
            elif clave in COLUMNAS_FECHA and hasattr(valor, "strftime"):
                valor = valor.strftime("%d/%m/%Y")
            elif isinstance(valor, str) and valor.startswith(("=", "+", "-", "@", "\t", "\r")):
                valor = f"'{valor}"
            valores.append(valor)
        escritor.writerow(valores)

    return salida.getvalue().encode("utf-8-sig")


def crear_excel_participantes(filas: list[dict[str, Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Participantes"
    hoja.append([titulo for _, titulo in COLUMNAS])

    for fila in filas:
        numero_fila = hoja.max_row + 1
        for numero_columna, (clave, _) in enumerate(COLUMNAS, start=1):
            celda = hoja.cell(numero_fila, numero_columna, fila.get(clave))
            if isinstance(celda.value, str):
                celda.data_type = "s"
            if clave in COLUMNAS_FECHA and celda.value is not None:
                celda.number_format = "DD/MM/YYYY"
            celda.alignment = Alignment(
                vertical="top",
                wrap_text=clave == "descripcion",
            )

    for celda in hoja[1]:
        celda.font = Font(bold=True, color="211A06")
        celda.fill = PatternFill("solid", fgColor="F2C230")
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    hoja.row_dimensions[1].height = 30
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = hoja.dimensions

    for numero_columna, (clave, titulo) in enumerate(COLUMNAS, start=1):
        valores = [str(hoja.cell(fila, numero_columna).value or "") for fila in range(1, hoja.max_row + 1)]
        ancho = min(max(len(titulo), *(len(valor) for valor in valores)) + 2, 48)
        if clave == "descripcion":
            ancho = 48
        hoja.column_dimensions[get_column_letter(numero_columna)].width = max(ancho, 12)

    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
