import unittest
from datetime import date

from src.participantes_estado import (
    actividades_desde_ingreso,
    etiqueta_vencimiento,
    estado_participante,
    obtener_descripcion_profesional,
    vencimiento_en_alerta,
)


class ParticipantesEstadoTest(unittest.TestCase):
    def test_lee_descripcion_profesional_desde_columna_de_supabase(self):
        self.assertEqual(
            obtener_descripcion_profesional({"descripcion_profesional": "Trayectoria"}),
            "Trayectoria",
        )

    def test_admite_descripcion_del_esquema_anterior(self):
        self.assertEqual(
            obtener_descripcion_profesional({"descripcion": "Descripción previa"}),
            "Descripción previa",
        )

    def test_prioriza_columna_profesional_si_existen_ambas(self):
        self.assertEqual(
            obtener_descripcion_profesional({
                "descripcion_profesional": "Actual",
                "descripcion": "Antigua",
            }),
            "Actual",
        )

    def test_pago_vigente_convierte_estado_pendiente_en_activa(self):
        self.assertEqual(estado_participante("Pendiente de pago", "Pagado"), "Activa")

    def test_membresia_por_vencer_sigue_activa(self):
        self.assertEqual(estado_participante("Pendiente de pago", "Por vencer"), "Activa")

    def test_beca_exenta_se_muestra_activa(self):
        self.assertEqual(estado_participante("En evaluación de beca", "Becado (exento)"), "Activa")

    def test_sin_pago_vigente_conserva_estado_de_proceso(self):
        self.assertEqual(estado_participante("En validación de perfil", "Pendiente"), "En validación de perfil")

    def test_vencimiento_proximo_se_marca_en_alerta(self):
        self.assertTrue(
            vencimiento_en_alerta(
                date(2026, 12, 31),
                date(2026, 12, 16),
                15,
            )
        )

    def test_vencimiento_pasado_se_mantiene_en_alerta(self):
        self.assertTrue(
            vencimiento_en_alerta(
                date(2026, 12, 15),
                date(2026, 12, 16),
                15,
            )
        )

    def test_vencimiento_fuera_del_plazo_no_se_marca_en_alerta(self):
        self.assertFalse(
            vencimiento_en_alerta(
                date(2027, 1, 1),
                date(2026, 12, 16),
                15,
            )
        )

    def test_sin_fecha_de_vencimiento_no_se_marca_en_alerta(self):
        self.assertFalse(vencimiento_en_alerta(None, date(2026, 12, 16), 15))

    def test_etiqueta_vencimiento_distingue_plazo_proximo_de_vencido(self):
        hoy = date(2026, 12, 23)

        self.assertEqual(
            etiqueta_vencimiento(date(2027, 1, 1), hoy, 15),
            "Vence en 9 días",
        )
        self.assertEqual(
            etiqueta_vencimiento(date(2026, 12, 22), hoy, 15),
            "Vencida",
        )

    def test_actividades_marcadas_consideran_fecha_de_ingreso(self):
        actividades = [
            {"id": 1, "fecha": date(2026, 12, 1)},
            {"id": 2, "fecha": date(2026, 12, 5)},
            {"id": 3, "fecha": date(2026, 12, 6)},
        ]

        elegibles = actividades_desde_ingreso(
            {"creado_en": "2026-12-05T23:30:00-03:00"},
            actividades,
        )

        self.assertEqual([actividad["id"] for actividad in elegibles], [2, 3])

    def test_actividades_historicas_se_conservan_si_no_hay_fecha_de_ingreso(self):
        actividades = [{"id": 1, "fecha": date(2026, 12, 1)}]

        self.assertEqual(actividades_desde_ingreso({}, actividades), actividades)

    def test_usa_inicio_de_membresia_como_respaldo_si_falta_fecha_de_registro(self):
        actividades = [
            {"id": 1, "fecha": date(2026, 11, 8)},
            {"id": 2, "fecha": date(2026, 11, 16)},
            {"id": 3, "fecha": date(2026, 12, 6)},
        ]

        elegibles = actividades_desde_ingreso(
            {}, actividades, fecha_ingreso_alternativa=date(2026, 11, 16)
        )

        self.assertEqual([actividad["id"] for actividad in elegibles], [2, 3])


if __name__ == "__main__":
    unittest.main()
