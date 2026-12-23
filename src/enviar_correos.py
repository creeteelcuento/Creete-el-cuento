"""Envío de recordatorios transaccionales mediante la API de Brevo."""

from __future__ import annotations

import html
import os
from collections.abc import Callable
from datetime import date, datetime


Configuracion = Callable[[str, str | None], str | None]


def _config(nombre: str, predeterminado: str | None, configuracion: Configuracion | None) -> str | None:
    if configuracion:
        return configuracion(nombre, predeterminado)
    return os.environ.get(nombre, predeterminado)


def enviar_correo(
    destinatario: str,
    asunto: str,
    contenido_html: str,
    configuracion: Configuracion | None = None,
) -> tuple[bool, str]:
    """Envía un correo transaccional; devuelve un resultado sin exponer credenciales."""
    api_key = _config("BREVO_API_KEY", None, configuracion)
    remitente_email = _config("BREVO_SENDER_EMAIL", "creteelcuentoo@gmail.com", configuracion)
    remitente_nombre = _config("BREVO_SENDER_NAME", "Créete el Cuento", configuracion)
    correo_coordinacion = _config("COORDINATOR_EMAIL", None, configuracion)
    if not api_key:
        return False, "Falta configurar BREVO_API_KEY en .env o en los secretos de Streamlit."
    if not remitente_email:
        return False, "Falta configurar BREVO_SENDER_EMAIL."

    try:
        from brevo import Brevo
        from brevo.transactional_emails import (
            SendTransacEmailRequestSender,
            SendTransacEmailRequestToItem,
        )

        cliente = Brevo(api_key=api_key, timeout=20.0)
        argumentos = {
            "subject": asunto,
            "html_content": contenido_html,
            "sender": SendTransacEmailRequestSender(
                email=remitente_email,
                name=remitente_nombre,
            ),
            "to": [SendTransacEmailRequestToItem(email=destinatario)],
        }
        if correo_coordinacion:
            argumentos["cc"] = [{"email": correo_coordinacion}]
        cliente.transactional_emails.send_transac_email(**argumentos)
        return True, "Correo enviado exitosamente."
    except ImportError:
        return False, "Falta instalar brevo-python. Instala las dependencias del proyecto."
    except Exception as exc:  # el SDK puede lanzar distintos errores HTTP según la respuesta de Brevo
        codigo = getattr(exc, "status_code", None)
        if codigo == 401:
            cuerpo = getattr(exc, "body", None)
            detalle = cuerpo.get("message") if isinstance(cuerpo, dict) else None
            sufijo = f" Brevo indica: {detalle[:160]}" if isinstance(detalle, str) and detalle else ""
            return False, (
                "Brevo rechazó la autenticación (HTTP 401). Comprueba que la app esté "
                "usando la API key activa de la cuenta correcta y que Brevo permita la IP "
                "desde la que ejecutas Streamlit. Revisa el estado de la clave en SMTP & API > API keys."
                f"{sufijo}"
            )
        if codigo:
            return False, f"Brevo rechazó el envío (HTTP {codigo}). Revisa la configuración del remitente y la cuenta Brevo."
        return False, f"No se pudo conectar con Brevo ({type(exc).__name__})."


def enviar_recordatorio_membresia(
    nombre: str,
    correo: str,
    dias_restantes: int,
    configuracion: Configuracion | None = None,
) -> tuple[bool, str]:
    """Envía a una participante un aviso de vencimiento próximo de su membresía."""
    nombre_seguro = html.escape(nombre or "")
    dias = max(0, int(dias_restantes))
    palabra_dia = "día" if dias == 1 else "días"
    contenido_html = f"""
    <div style="font-family:Arial,sans-serif;max-width:600px;margin:auto;color:#211b0d;">
      <div style="background:#1a1a1a;color:#d4af37;padding:20px;text-align:center;">
        <h2 style="margin:0;">Créete el Cuento</h2>
      </div>
      <div style="padding:24px;">
        <h3>Hola {nombre_seguro},</h3>
        <p>Te avisamos que tu membresía en Créete el Cuento está próxima a vencer.</p>
        <div style="background:#fff8e1;padding:15px;border-left:4px solid #d4af37;margin:20px 0;">
          <strong>Días restantes:</strong> {dias} {palabra_dia}
        </div>
        <p>Si deseas renovarla, ponte en contacto con el equipo de Créete el Cuento.</p>
        <p style="color:#777;font-size:12px;font-style:italic;">Este es solo un mensaje informativo. Por favor, no respondas a este correo.</p>
        <hr style="border:0;border-top:1px solid #eee;">
        <p style="color:#777;font-size:12px;">Equipo Créete el Cuento</p>
      </div>
    </div>
    """
    return enviar_correo(
        correo,
        "Recordatorio: tu membresía está por vencer",
        contenido_html,
        configuracion,
    )


def _plantilla_recordatorio_vencido(
    nombre: str | None,
    tipo: str,
    introduccion: str,
    mensaje: str,
    fecha_vencimiento: date | datetime | None,
) -> str:
    nombre_seguro = html.escape((nombre or "").strip())
    saludo = f"Hola {nombre_seguro}," if nombre_seguro else "Hola,"
    tipo_seguro = html.escape(tipo)
    fecha_txt = (
        fecha_vencimiento.strftime("%d/%m/%Y")
        if isinstance(fecha_vencimiento, (date, datetime))
        else None
    )
    detalle_vencimiento = (
        f"<br><span style=\"color:#6f6a5a;\">Fecha de vencimiento: {fecha_txt}</span>"
        if fecha_txt
        else ""
    )
    return f"""
    <div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;color:#211b0d;background:#ffffff;border:1px solid #eee8d6;">
      <div style="background:#1a1a1a;color:#d4af37;padding:20px;text-align:center;">
        <h2 style="margin:0;font-size:22px;">Créete el Cuento</h2>
      </div>
      <div style="padding:24px;line-height:1.6;">
        <h3 style="margin:0 0 16px;color:#211b0d;">{saludo}</h3>
        <p style="margin:0 0 16px;">{html.escape(introduccion)}</p>
        <div style="background:#fff1ef;padding:15px 16px;border-left:4px solid #d98282;margin:20px 0;">
          <strong style="color:#8a1c14;">Estado de la {tipo_seguro}: Vencida</strong>{detalle_vencimiento}
        </div>
        <p style="margin:0 0 16px;">{html.escape(mensaje)}</p>
        <p style="color:#777;font-size:12px;font-style:italic;margin:22px 0 14px;">Este es un mensaje informativo. Para renovar o resolver dudas, contacta al equipo de Créete el Cuento.</p>
        <hr style="border:0;border-top:1px solid #eee;margin:20px 0 12px;">
        <p style="color:#777;font-size:12px;margin:0;">Equipo Créete el Cuento</p>
      </div>
    </div>
    """


def enviar_recordatorio_membresia_vencida(
    correo: str,
    configuracion: Configuracion | None = None,
    *,
    nombre: str | None = None,
    fecha_vencimiento: date | datetime | None = None,
) -> tuple[bool, str]:
    """Envía el aviso correspondiente a una membresía vencida."""
    contenido_html = _plantilla_recordatorio_vencido(
        nombre,
        "membresía",
        "Te informamos que tu membresía en Créete el Cuento ya venció.",
        "Si deseas renovarla y continuar participando en la comunidad, ponte en contacto con nuestro equipo para coordinar los siguientes pasos. Si no recibimos respuesta, tu participación podrá ser cerrada.",
        fecha_vencimiento,
    )
    return enviar_correo(
        correo,
        "Aviso: su membresía está vencida",
        contenido_html,
        configuracion,
    )


def enviar_recordatorio_beca_vencida(
    correo: str,
    configuracion: Configuracion | None = None,
    *,
    nombre: str | None = None,
    fecha_vencimiento: date | datetime | None = None,
) -> tuple[bool, str]:
    """Envía el aviso correspondiente a una beca vencida."""
    contenido_html = _plantilla_recordatorio_vencido(
        nombre,
        "beca",
        "Te informamos que tu beca en Créete el Cuento ya venció.",
        "Si deseas continuar participando, puedes integrarte pagando una membresía. Contacta con nuestro equipo para conocer los pasos.",
        fecha_vencimiento,
    )
    return enviar_correo(
        correo,
        "Aviso: su beca está vencida",
        contenido_html,
        configuracion,
    )
