import unittest
from datetime import date
from io import BytesIO

from openpyxl import load_workbook

from src.asistencia_export import crear_excel_asistencia, filas_asistencia_archivada


class AsistenciaExportTest(unittest.TestCase):
    def test_incluye_marcas_archivadas_en_la_exportacion_de_actividad(self):
        actividad = {
            "id": 8,
            "fecha": date(2026, 11, 2),
            "tipo": "Charla",
            "nombre": "Sobre marketing",
            "modalidad": "Online",
        }
        archivadas = filas_asistencia_archivada(
            actividad,
            "2026",
            [{
                "actividad_id": 8,
                "participante_id_historico": 12,
                "participante_nombre": "María González",
                "participante_rol": "Emprendedora",
                "asistio": True,
            }],
        )

        self.assertEqual(
            archivadas,
            [[
                date(2026, 11, 2),
                "2026",
                "Charla",
                "Sobre marketing",
                "Online",
                "María González",
                "Emprendedora",
                "Presente",
            ]],
        )

    def test_crea_excel_formateado_con_fecha_y_filtros(self):
        archivo = crear_excel_asistencia([[
            date(2026, 11, 2),
            "2026",
            "Charla",
            "Sobre marketing",
            "Online",
            "María González",
            "Emprendedora",
            "Presente",
        ]])

        hoja = load_workbook(BytesIO(archivo)).active

        self.assertEqual(hoja.title, "Asistencia")
        self.assertEqual(hoja["A1"].value, "Fecha")
        self.assertEqual(hoja["F2"].value, "María González")
        self.assertEqual(hoja["H2"].value, "Presente")
        self.assertEqual(hoja["A2"].number_format, "DD/MM/YYYY")
        self.assertEqual(hoja["A1"].fill.fgColor.rgb, "00F2C230")
        self.assertEqual(hoja.freeze_panes, "A2")
        self.assertEqual(hoja.auto_filter.ref, hoja.dimensions)


if __name__ == "__main__":
    unittest.main()
