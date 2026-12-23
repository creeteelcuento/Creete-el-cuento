import unittest
from unittest.mock import patch

from src.enviar_correos import (
    enviar_recordatorio_beca_vencida,
    enviar_recordatorio_membresia_vencida,
)


class EnviarRecordatoriosVencidosTest(unittest.TestCase):
    @patch("src.enviar_correos.enviar_correo", return_value=(True, "enviado"))
    def test_recordatorio_membresia_vencida_usa_plantilla_profesional(self, enviar):
        resultado = enviar_recordatorio_membresia_vencida("persona@example.cl")

        self.assertEqual(resultado, (True, "enviado"))
        args, _ = enviar.call_args
        self.assertEqual(args[0], "persona@example.cl")
        self.assertEqual(args[1], "Aviso: su membresía está vencida")
        self.assertIn("Créete el Cuento", args[2])
        self.assertIn("Hola,", args[2])
        self.assertIn("membresía en Créete el Cuento ya venció", args[2])

    @patch("src.enviar_correos.enviar_correo", return_value=(True, "enviado"))
    def test_recordatorio_beca_vencida_usa_plantilla_profesional(self, enviar):
        resultado = enviar_recordatorio_beca_vencida("persona@example.cl")

        self.assertEqual(resultado, (True, "enviado"))
        args, _ = enviar.call_args
        self.assertEqual(args[0], "persona@example.cl")
        self.assertEqual(args[1], "Aviso: su beca está vencida")
        self.assertIn("Créete el Cuento", args[2])
        self.assertIn("Hola,", args[2])
        self.assertIn("beca en Créete el Cuento ya venció", args[2])


if __name__ == "__main__":
    unittest.main()
