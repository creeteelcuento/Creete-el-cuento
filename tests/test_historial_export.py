import unittest
from datetime import date, time
from io import BytesIO

from openpyxl import load_workbook

from src.historial_export import crear_excel_historial


class HistorialExportTest(unittest.TestCase):
    def test_crea_excel_formateado_con_detalle_legible_y_filtros(self):
        archivo = crear_excel_historial([[
            date(2026, 12, 8),
            time(20, 31),
            "Eliminación de actividad",
            "Eugenia Lange",
            "Se eliminó 'Taller' y sus marcas de asistencia.",
        ]])

        hoja = load_workbook(BytesIO(archivo)).active

        self.assertEqual(hoja.title, "Historial")
        self.assertEqual(hoja["A1"].value, "Fecha")
        self.assertEqual(hoja["C2"].value, "Eliminación de actividad")
        self.assertEqual(hoja["E2"].value, "Se eliminó 'Taller' y sus marcas de asistencia.")
        self.assertEqual(hoja["A2"].number_format, "DD/MM/YYYY")
        self.assertEqual(hoja["B2"].number_format, "HH:MM")
        self.assertEqual(hoja["A1"].fill.fgColor.rgb, "00F2C230")
        self.assertEqual(hoja.freeze_panes, "A2")
        self.assertEqual(hoja.auto_filter.ref, hoja.dimensions)


if __name__ == "__main__":
    unittest.main()
