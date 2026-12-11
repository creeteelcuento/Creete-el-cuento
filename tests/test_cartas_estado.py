import unittest

from storage3.exceptions import StorageApiError

from src.cartas_estado import es_carta_no_encontrada, verificar_cartas_participantes


class StoragePrueba:
    def __init__(self, existentes=None, error=None):
        self.existentes = existentes or set()
        self.error = error

    def exists(self, ruta):
        if self.error:
            raise self.error
        return ruta in self.existentes


class CartasEstadoTest(unittest.TestCase):
    def test_detecta_archivo_ausente_en_storage(self):
        error = StorageApiError("Object not found", "not_found", 404)

        self.assertTrue(es_carta_no_encontrada(error))

    def test_no_confunde_permisos_con_archivo_ausente(self):
        error = StorageApiError("Access denied", "AccessDenied", 403)

        self.assertFalse(es_carta_no_encontrada(error))

    def test_limpia_persistente_la_ruta_cuando_storage_confirma_que_falta(self):
        participante = {
            "id": 9,
            "nombre": "Jazmin",
            "url_carta_compromiso": "cartas/9/carta.pdf",
            "carta_nombre": "carta.pdf",
            "carta": b"cached content",
        }
        verificadas = set()
        inaccesibles = {9}
        rutas_limpiadas = []

        avisos = verificar_cartas_participantes(
            [participante],
            verificadas,
            inaccesibles,
            StoragePrueba(),
            lambda pid, ruta: rutas_limpiadas.append((pid, ruta)),
        )

        self.assertEqual(avisos, [])
        self.assertEqual(rutas_limpiadas, [(9, "cartas/9/carta.pdf")])
        self.assertIsNone(participante["url_carta_compromiso"])
        self.assertIsNone(participante["carta"])
        self.assertNotIn(9, inaccesibles)
        self.assertIn((9, "cartas/9/carta.pdf"), verificadas)

    def test_conserva_la_ruta_si_storage_falla_temporalmente(self):
        participante = {
            "id": 10,
            "nombre": "Heidy",
            "url_carta_compromiso": "cartas/10/carta.pdf",
        }
        verificadas = set()
        rutas_limpiadas = []

        avisos = verificar_cartas_participantes(
            [participante],
            verificadas,
            set(),
            StoragePrueba(error=RuntimeError("network unavailable")),
            lambda pid, ruta: rutas_limpiadas.append((pid, ruta)),
        )

        self.assertEqual(len(avisos), 1)
        self.assertEqual(rutas_limpiadas, [])
        self.assertEqual(participante["url_carta_compromiso"], "cartas/10/carta.pdf")


if __name__ == "__main__":
    unittest.main()
