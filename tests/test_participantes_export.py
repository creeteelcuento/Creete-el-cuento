import unittest
from datetime import date
from io import BytesIO

from openpyxl import load_workbook

from src.participantes_export import crear_excel_participantes


class ParticipantesExportTest(unittest.TestCase):
    def test_crea_excel_con_datos_y_fechas_en_celdas_correctas(self):
        archivo = crear_excel_participantes([{
            "id": 7,
            "nombre": "=Nombre de prueba",
            "correo": "persona@example.com",
            "inicio": date(2026, 12, 1),
            "vence": date(2026, 12, 15),
            "descripcion": "Trayectoria profesional",
            "carta": "No cargada",
        }])

        hoja = load_workbook(BytesIO(archivo), data_only=False).active
        encabezados = [celda.value for celda in hoja[1]]

        self.assertIn("Descripción profesional", encabezados)
        self.assertEqual(hoja["B2"].value, "=Nombre de prueba")
        self.assertEqual(hoja["B2"].data_type, "s")
        self.assertEqual(hoja["I2"].value.date(), date(2026, 12, 1))
        self.assertEqual(hoja["J2"].value.date(), date(2026, 12, 15))
        self.assertEqual(hoja["O2"].value, "No cargada")
        self.assertEqual(hoja.freeze_panes, "A2")
        self.assertEqual(hoja.auto_filter.ref, hoja.dimensions)


if __name__ == "__main__":
    unittest.main()
