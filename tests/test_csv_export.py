import csv
from io import StringIO
import unittest

from src.csv_export import crear_csv


class CsvExportTest(unittest.TestCase):
    def test_crea_csv_con_delimitador_regional_y_columnas_correctas(self):
        archivo = crear_csv(
            ["Fecha", "Actividad", "Participante", "Asistencia"],
            [["02/11/2026", "Charla, sobre marketing", "María González", "Presente"]],
            delimitador=";",
        )

        filas = list(csv.reader(StringIO(archivo.decode("utf-8-sig")), delimiter=";"))

        self.assertEqual(filas[0], ["Fecha", "Actividad", "Participante", "Asistencia"])
        self.assertEqual(
            filas[1],
            ["02/11/2026", "Charla, sobre marketing", "María González", "Presente"],
        )
        self.assertEqual(len(filas[0]), 4)


if __name__ == "__main__":
    unittest.main()
