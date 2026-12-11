from collections.abc import Callable
from typing import Any

from storage3.exceptions import StorageApiError


def es_carta_no_encontrada(error: Exception) -> bool:
    if not isinstance(error, StorageApiError):
        return False

    estado = str(getattr(error, "status", ""))
    codigo = str(getattr(error, "code", "")).casefold()
    mensaje = str(getattr(error, "message", "")).casefold()
    return (
        estado == "404"
        or codigo in {"not_found", "object_not_found"}
        or "object not found" in mensaje
    )


def verificar_cartas_participantes(
    participantes: list[dict],
    verificadas: set[tuple[Any, str]],
    inaccesibles: set[Any],
    almacenamiento: Any,
    limpiar_ruta: Callable[[Any, str], None],
) -> list[str]:
    avisos = []
    for participante in participantes:
        pid = participante["id"]
        ruta = participante.get("url_carta_compromiso")
        clave = (pid, ruta)
        if not ruta or clave in verificadas:
            continue

        try:
            existe = almacenamiento.exists(ruta)
        except Exception as exc:
            verificadas.add(clave)
            avisos.append(f"{participante['nombre']}: no se pudo verificar el archivo ({exc})")
            continue

        if existe:
            verificadas.add(clave)
            continue

        try:
            limpiar_ruta(pid, ruta)
        except Exception as exc:
            verificadas.add(clave)
            avisos.append(f"{participante['nombre']}: no se pudo actualizar su registro ({exc})")
            continue

        participante["url_carta_compromiso"] = None
        participante["carta_nombre"] = None
        participante["carta"] = None
        inaccesibles.discard(pid)
        verificadas.add(clave)

    return avisos
