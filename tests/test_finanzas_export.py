import unittest
from datetime import date
from io import BytesIO

from openpyxl import load_workbook
from src.finanzas_export import (
    CABECERAS_HISTORIAL_FINANCIERO,
    crear_excel_historial_financiero,
    filas_historial_financiero,
)


class FinanzasExportTest(unittest.TestCase):
    def test_incluye_pagos_y_donaciones_en_orden_cronologico(self):
        pagos = [{
            "id": 4,
            "fecha": date(2026, 12, 7),
            "monto": 25000,
            "metodo": "Transferencia",
            "participante_id": None,
            "comprobante_url": "pagos/comprobante.pdf",
        }]
        donaciones = [{
            "id": 2,
            "fecha": date(2026, 12, 8),
            "donante": "Fundación Amiga",
            "monto": 50000,
            "comprobante_url": None,
        }]

        filas = filas_historial_financiero(
            pagos,
            donaciones,
            lambda pago: (
                "Participante eliminada"
                if pago["participante_id"] is None
                else "María González"
            ),
            lambda fecha: fecha.strftime("%d/%m/%Y"),
            lambda monto: f"$ {monto:,.0f}".replace(",", "."),
        )

        self.assertEqual(
            CABECERAS_HISTORIAL_FINANCIERO,
            ["Fecha", "Tipo", "Participante o donante", "Monto", "Método", "Comprobante"],
        )
        self.assertEqual(
            filas,
            [
                ["08/12/2026", "Donación", "Fundación Amiga", "$ 50.000", "", "—"],
                [
                    "07/12/2026",
                    "Membresía",
                    "Participante eliminada",
                    "$ 25.000",
                    "Transferencia",
                    "Sí",
                ],
            ],
        )

    def test_crea_excel_formateado_con_filtros_y_columnas_ajustadas(self):
        archivo = crear_excel_historial_financiero([
            ["08/12/2026", "Donación", "Fundación Amiga", "$ 50.000", "", "—"],
            [
                "07/12/2026",
                "Membresía",
                "Participante eliminada",
                "$ 25.000",
                "Transferencia",
                "Sí",
            ],
        ])

        hoja = load_workbook(BytesIO(archivo)).active

        self.assertEqual(hoja.title, "Historial financiero")
        self.assertEqual(hoja["A1"].value, "Fecha")
        self.assertEqual(hoja["C2"].value, "Fundación Amiga")
        self.assertEqual(hoja["A1"].fill.fgColor.rgb, "00F2C230")
        self.assertEqual(hoja.freeze_panes, "A2")
        self.assertEqual(hoja.auto_filter.ref, hoja.dimensions)
        self.assertGreaterEqual(hoja.column_dimensions["C"].width, 30)


if __name__ == "__main__":
    unittest.main()
