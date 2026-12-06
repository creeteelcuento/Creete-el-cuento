import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from src.historial_supabase import fusionar_logs_locales, guardar_accion


class ConsultaPrueba:
    def __init__(self, cliente):
        self.cliente = cliente
        self.filtros = {}
        self.desde = None
        self.datos = None

    def select(self, _columnas):
        return self

    def eq(self, columna, valor):
        self.filtros[columna] = valor
        return self

    def gte(self, _columna, valor):
        self.desde = valor
        return self

    def limit(self, _cantidad):
        return self

    def insert(self, datos):
        self.datos = datos
        return self

    def execute(self):
        if self.datos is not None:
            self.cliente.inserciones.append(self.datos)
            return SimpleNamespace(data=[self.datos])
        existentes = [
            fila for fila in self.cliente.filas
            if all(fila.get(campo) == valor for campo, valor in self.filtros.items())
            and fila.get("created_at", "") >= (self.desde or "")
        ]
        return SimpleNamespace(data=existentes[:1])


class ClientePrueba:
    def __init__(self, filas=None):
        self.filas = filas or []
        self.inserciones = []

    def table(self, _nombre):
        return ConsultaPrueba(self)


class HistorialSupabaseTest(unittest.TestCase):
    def test_persiste_accion_con_usuario_y_detalle(self):
        cliente = ClientePrueba()

        guardado = guardar_accion(
            cliente, "admin@example.com", "Revocación de beca",
            "Se revocó la beca a Daniela. Motivo: Vencimiento",
        )

        self.assertTrue(guardado)
        self.assertEqual(cliente.inserciones[0]["usuario_responsable"], "admin@example.com")
        self.assertEqual(cliente.inserciones[0]["tipo_accion"], "Revocación de beca")
        self.assertEqual(cliente.inserciones[0]["url_comprobante"], None)

    def test_no_duplica_el_evento_ya_guardado_por_el_rpc(self):
        desde = datetime(2026, 12, 6, 5, 0, tzinfo=timezone.utc)
        cliente = ClientePrueba([{
            "tipo_accion": "Eliminación de participante",
            "detalle": "Se eliminó a Daniela; los pagos históricos se conservaron.",
            "created_at": "2026-12-06T05:00:01+00:00",
        }])

        guardado = guardar_accion(
            cliente, "admin@example.com", "Eliminación de participante",
            "Se eliminó a Daniela; los pagos históricos se conservaron.",
            evitar_duplicado_desde=desde,
        )

        self.assertFalse(guardado)
        self.assertEqual(cliente.inserciones, [])

    def test_fusiona_accion_persistida_sin_duplicarla_y_conserva_respaldo_local(self):
        ts = datetime(2026, 12, 6, 4, 30)
        persistido = {
            "id": 1,
            "ts": ts,
            "accion": "Nueva actividad",
            "detalle": "Se creó 'Coaching' (Coaching, online) para el 06/12/2026.",
            "archivo_nombre": None,
            "archivo_bytes": None,
        }
        duplicado_local = {
            **persistido,
            "id": 2,
            "ts": ts + timedelta(seconds=1),
            "archivo_nombre": "respaldo.pdf",
            "archivo_bytes": b"contenido",
        }
        otra_accion = {
            **duplicado_local,
            "id": 3,
            "ts": ts + timedelta(minutes=1),
        }

        fusionados = fusionar_logs_locales(
            [persistido], [duplicado_local, otra_accion]
        )

        self.assertEqual(len(fusionados), 2)
        self.assertEqual(persistido["archivo_bytes"], b"contenido")
        self.assertEqual(fusionados[1]["id"], 3)


if __name__ == "__main__":
    unittest.main()
