"""
Créete el Cuento · Sistema de gestión interno (prototipo funcional)

Páginas: Panel · Registro · Participantes · Pagos · Asistencia · Becas · Seguimiento · Reportes · Historial.
Participantes y actividades usan Supabase; pagos y comprobantes se guardan en
Supabase y Storage. Otros módulos conservan estado de sesión local.

Ejecutar:  streamlit run src/lineacodigo.py
"""
from __future__ import annotations

import base64
import importlib
import io
import mimetypes
import re
import os
import time
import uuid
from pathlib import Path, PurePosixPath

from httpx import HTTPError
from supabase import Client, SupabaseException
from supabase_auth.errors import AuthApiError, AuthRetryableError
from dotenv import load_dotenv
import streamlit as st
from auth_supabase import iniciar_sesion as iniciar_sesion_supabase
import asistencia_export
if (
    not hasattr(asistencia_export, "crear_excel_asistencia")
    or not hasattr(asistencia_export, "filas_asistencia_archivada")
):
    asistencia_export = importlib.reload(asistencia_export)
crear_excel_asistencia = asistencia_export.crear_excel_asistencia
filas_asistencia_archivada = asistencia_export.filas_asistencia_archivada
import cartas_estado
if not hasattr(cartas_estado, "verificar_cartas_participantes"):
    cartas_estado = importlib.reload(cartas_estado)
es_carta_no_encontrada = cartas_estado.es_carta_no_encontrada
verificar_cartas_estado = cartas_estado.verificar_cartas_participantes
from csv_export import crear_csv
import finanzas_export
if (
    not hasattr(finanzas_export, "crear_excel_historial_financiero")
    or not hasattr(finanzas_export, "filas_historial_financiero")
):
    finanzas_export = importlib.reload(finanzas_export)
crear_excel_historial_financiero = finanzas_export.crear_excel_historial_financiero
filas_historial_financiero = finanzas_export.filas_historial_financiero
from historial_export import crear_excel_historial
import enviar_correos
_version_enviar_correos = Path(enviar_correos.__file__).stat().st_mtime_ns
if st.session_state.get("_version_enviar_correos") != _version_enviar_correos:
    enviar_correos = importlib.reload(enviar_correos)
    st.session_state["_version_enviar_correos"] = Path(enviar_correos.__file__).stat().st_mtime_ns
import becas_estado
if not all(
    hasattr(becas_estado, nombre)
    for nombre in (
        "actividades_de_beca",
        "beca_en_alerta_o_vencida",
        "beca_inactiva",
        "beca_vencida",
        "beca_vigente",
        "becas_para_listado",
        "fechas_pago",
    )
):
    becas_estado = importlib.reload(becas_estado)
actividades_de_beca = becas_estado.actividades_de_beca
beca_en_alerta_o_vencida = becas_estado.beca_en_alerta_o_vencida
beca_inactiva = becas_estado.beca_inactiva
beca_vencida = becas_estado.beca_vencida
beca_vigente = becas_estado.beca_vigente
becas_para_listado = becas_estado.becas_para_listado
fechas_pago = becas_estado.fechas_pago
from becas_supabase import (
    cargar_becas as cargar_becas_db,
    guardar_beca as guardar_beca_db,
    revocar_beca as revocar_beca_db,
)
from donaciones_supabase import (
    cargar_donaciones as cargar_donaciones_db,
    guardar_donacion as guardar_donacion_db,
)
import historial_supabase
if not hasattr(historial_supabase, "fusionar_logs_locales"):
    historial_supabase = importlib.reload(historial_supabase)
fusionar_logs_locales = historial_supabase.fusionar_logs_locales
guardar_accion_historial = historial_supabase.guardar_accion
import participantes_estado
if not all(
    hasattr(participantes_estado, nombre)
    for nombre in (
        "actividades_desde_ingreso",
        "etiqueta_vencimiento",
        "estado_participante",
        "obtener_descripcion_profesional",
        "vencimiento_en_alerta",
    )
):
    participantes_estado = importlib.reload(participantes_estado)
actividades_desde_ingreso = participantes_estado.actividades_desde_ingreso
estado_participante = participantes_estado.estado_participante
obtener_descripcion_profesional = participantes_estado.obtener_descripcion_profesional
vencimiento_en_alerta = participantes_estado.vencimiento_en_alerta
formatear_etiqueta_vencimiento = participantes_estado.etiqueta_vencimiento
import participantes_export
if not hasattr(participantes_export, "crear_excel_participantes"):
    participantes_export = importlib.reload(participantes_export)
crear_excel_participantes = participantes_export.crear_excel_participantes
from pagos_supabase import (
    cargar_pagos as cargar_pagos_db,
    crear_membresias,
    descargar_comprobante,
    guardar_pago as guardar_pago_db,
    sumar_meses,
)

# Carga el .env junto a la carpeta src para que la app use este proyecto aunque
# Streamlit se haya iniciado desde otro directorio. En local, este archivo debe
# prevalecer sobre variables viejas heredadas por el proceso.
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)

def configuracion(nombre: str, predeterminado: str | None = None) -> str | None:
    """Lee secretos de Streamlit Cloud o, en local, variables de entorno/.env."""
    try:
        valor = st.secrets.get(nombre)
    except Exception:  # Streamlit lanza un error si no hay secrets.toml local.
        valor = None
    return valor or os.environ.get(nombre, predeterminado)


# Conectar con Supabase
supabase_url = configuracion("SUPABASE_URL")
supabase_key = configuracion("SUPABASE_KEY")
SUPABASE_PAYMENTS_BUCKET = configuracion("SUPABASE_PAYMENTS_BUCKET", "comprobantes-pagos")
SUPABASE_LETTERS_BUCKET = configuracion("SUPABASE_LETTERS_BUCKET", SUPABASE_PAYMENTS_BUCKET)

from datetime import date, datetime, timedelta, timezone
from html import escape
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("America/Santiago")
except Exception:  # noqa: BLE001
    TZ = None


# ─────────────────────────────── CONFIGURACIÓN ───────────────────────────────
st.set_page_config(page_title="Créete el Cuento · Gestión", page_icon="💡", layout="wide")


def cliente_supabase() -> Client:
    cliente = st.session_state.get("_cliente_supabase")
    if not isinstance(cliente, Client):
        raise RuntimeError("Inicia sesión con Supabase Auth para acceder a los datos.")
    return cliente


ASSETS = Path(__file__).parent / "assets"
NOMBRE_USUARIA = "Coordinadora"
DIAS_ALERTA = 15                 # alerta de vencimiento: faltan 15 días o menos
PRECIO_DEMO = 25000              # monto ficticio solo para datos de ejemplo
URL_DATASTUDIO = "https://lookerstudio.google.com/"   # pega aquí el enlace de tu informe
ROLES = ["Mentora", "Emprendedora", "Becada", "Red de psicólogos", "Red de coaches"]
PAISES = [
    "Alemania", "Argentina", "Australia", "Bolivia", "Brasil", "Canadá", "Chile",
    "Colombia", "Costa Rica", "Cuba", "Ecuador", "El Salvador", "España",
    "Estados Unidos", "Francia", "Guatemala", "Honduras", "Italia", "Japón",
    "México", "Nicaragua", "Panamá", "Paraguay", "Perú", "Portugal",
    "Puerto Rico", "Reino Unido", "República Dominicana", "Uruguay", "Venezuela",
    "Otro",
]
SIGUIENTE_PASO = {
    "Mentora": ("En validación de perfil", "Validación de perfil por la coordinadora"),
    "Emprendedora": ("Pendiente de pago", "Pago directo de membresía"),
    "Becada": ("En evaluación de beca", "Evaluación de beca"),
    "Red de psicólogos": ("En validación de perfil", "Validación de perfil por la coordinadora"),
    "Red de coaches": ("En validación de perfil", "Validación de perfil por la coordinadora"),
}
CARTA_TIPOS = ["png", "jpg", "jpeg", "pdf", "doc", "docx"]
TIPOS_ACTIVIDAD = ["Taller", "Mentoría", "Coaching", "Charla"]
MODALIDADES = ["Online", "Presencial"]
ESTADOS = ["Pendiente", "Pagado", "Vencido", "Por vencer", "Becado (exento)"]
MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
MESES_LARGO = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
               "octubre", "noviembre", "diciembre"]
NAV_GRUPOS = [
    ("Inicio", [("Panel", "dashboard")]),
    ("Gestión", [("Registro", "person_add"), ("Participantes", "group"), ("Pagos", "credit_card"),
                 ("Asistencia", "check"), ("Becas", "workspace_premium")]),
    ("Análisis", [("Seguimiento", "bar_chart"), ("Reportes", "description"), ("Historial", "schedule")]),
]

# Paleta: blanco, dorado, amarillos pastel y negro
C_BG = "#FAF7EE"
C_INK = "#15130E"
C_SIDE = "#14120D"
C_GOLD = "#C9A227"
C_GOLD2 = "#F2C230"
C_PASTEL = "#FFF3C4"
C_LINE = "#E9DFB8"
C_MUTED = "#6F6A5A"

ICONOS = {
    "users": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "check": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>',
    "award": '<circle cx="12" cy="8" r="7"/><polyline points="8.21 13.89 7 23 12 20 17 23 15.79 13.88"/>',
    "trend": '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>',
    "alert": '<path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
    "heart": '<path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>',
}

# ─────────────────────────────────── ESTILOS ─────────────────────────────────
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&display=swap');
.stApp :where(p, span, div, label, button, input, textarea, li, td, th, a, small, h1, h2, h3):not([data-testid="stIconMaterial"]) {font-family:'Poppins','Segoe UI',sans-serif;}
[data-testid="stDialog"] :where(p, span, div, label, button, input, h1, h2, h3):not([data-testid="stIconMaterial"]) {font-family:'Poppins','Segoe UI',sans-serif;}
.stApp {background:@BG; color:@INK;}
.stApp p, .stApp label {color:@INK;}
#MainMenu, footer, .stAppDeployButton {display:none !important;}
header[data-testid="stHeader"] {background:transparent; height:0; pointer-events:none;}
[data-testid="stToolbar"], [data-testid="stDecoration"] {display:none !important;}
.block-container {padding:1.6rem 2.2rem 3rem 2.2rem; max-width:1500px;}
[data-testid="stHorizontalBlock"] {gap:16px;}
[data-testid="stVerticalBlock"] {gap:.75rem;}
[data-testid="column"], [data-testid="stColumn"] {min-width:0 !important;}
@media (max-width: 900px) {
  .block-container {padding:1rem 1rem 2rem 1rem;}
  [data-testid="stHorizontalBlock"] {flex-wrap:wrap;}
  [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]) {flex:1 1 240px;}}

[data-testid="stDialog"] [role="dialog"] {background:#fff; border:1px solid @LINE; border-top:4px solid @GOLD2; border-radius:18px;}
[data-testid="stDialog"] h2 {font-weight:700; color:@INK;}
[data-testid="stFileUploaderDropzone"] {background:#FFFDF3; border:2px dashed @GOLD; border-radius:14px;}
[data-testid="stFileUploaderDropzone"] button {background:@GOLD2; border:1px solid @INK; color:@INK; border-radius:10px;}

/* Menú lateral */
section[data-testid="stSidebar"] {background:@SIDE; border-right:0; width:250px !important; min-width:250px !important;}
section[data-testid="stSidebar"] > div:first-child {width:250px !important; background:@SIDE;}
[data-testid="stSidebarHeader"], [data-testid="stSidebarCollapseButton"], [data-testid="stSidebarResizeHandle"] {display:none !important;}
[data-testid="stSidebarContent"] {padding:0 !important;}
[data-testid="stSidebarUserContent"] {padding:1rem 12px 2rem 12px;}
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:4px;}
.logo-box {background:transparent; padding:4px 0; margin:8px 0 18px; text-align:center; font-weight:800; color:@INK; line-height:1.2;}
.logo-box img {display:block; height:104px; width:100%; max-width:100%; object-fit:contain; margin:0 auto;}
.nav-g {font-size:11px; font-weight:700; letter-spacing:.14em; color:#B8A55E; margin:16px 0 4px 6px; text-transform:uppercase;}
section[data-testid="stSidebar"] [class*="st-key-nav_"] button {width:100%; min-height:44px; justify-content:flex-start; background:transparent; border:0; border-radius:12px; box-shadow:none; color:#EFE8D0; padding:0 14px;}
section[data-testid="stSidebar"] [class*="st-key-nav_"] button > div {justify-content:flex-start; gap:10px;}
section[data-testid="stSidebar"] [class*="st-key-nav_"] button p {font-weight:600; font-size:14px; color:#EFE8D0;}
section[data-testid="stSidebar"] [class*="st-key-nav_"] button:hover {background:rgba(255,255,255,.08);}
section[data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-primary"], section[data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-primary"]:hover {background:linear-gradient(135deg,#F7D44C,#D9A514) !important;}
section[data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-primary"] p {color:@INK; font-weight:700;}
section[data-testid="stSidebar"] [data-testid="stIconMaterial"] {color:@GOLD2 !important;}
section[data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-primary"] [data-testid="stIconMaterial"] {color:@INK !important;}
.user-card {display:flex; align-items:center; gap:10px; width:100%; box-sizing:border-box; margin-top:26px; padding:12px; border-radius:14px; background:rgba(255,255,255,.07); border:1px solid rgba(242,194,48,.25);}
.user-card .av {flex:0 0 38px; width:38px; height:38px; border-radius:12px; background:@GOLD2; color:@INK; font-weight:800; display:flex; align-items:center; justify-content:center; font-size:14px;}
.user-card .user-info {flex:1 1 auto; min-width:0;}
.user-card b {display:block; color:#fff; font-size:12px; line-height:1.35; overflow-wrap:anywhere; word-break:break-word;}
.user-card span {display:block; margin-top:4px; color:#B8A55E; font-size:11px; line-height:1.3;}

/* Banner superior */
.hero {position:relative; overflow:hidden; display:flex; justify-content:space-between; align-items:flex-start; gap:20px; background:linear-gradient(120deg,#15130E 0%,#2A2210 62%,#5A4410 100%); border-radius:22px; padding:26px 32px; margin-bottom:6px; box-shadow:0 10px 26px rgba(40,30,0,.18);}
.hero:before {content:""; position:absolute; right:-60px; top:-90px; width:300px; height:300px; border-radius:50%; background:radial-gradient(circle,rgba(242,194,48,.38),transparent 68%);}
.hmain {position:relative; z-index:1;}
.eyebrow {font-size:11px; font-weight:700; letter-spacing:.16em; color:@GOLD2;}
.h1 {font-size:32px; font-weight:700; color:#fff; line-height:1.15; margin:8px 0 6px 0;}
.hsub {font-size:14px; color:#E4DAB6; margin-bottom:14px;}
.hstats {display:flex; gap:10px; flex-wrap:wrap;}
.hstat {background:rgba(255,255,255,.09); border:1px solid rgba(242,194,48,.3); border-radius:12px; padding:8px 16px; min-width:120px;}
.hstat span {display:block; font-size:11px; color:#E4DAB6;}
.hstat b {font-size:20px; color:#fff; font-weight:700;}
.hpill {position:relative; z-index:1; background:#fff; color:@INK; font-size:12px; font-weight:600; padding:8px 16px; border-radius:99px; white-space:nowrap; display:flex; align-items:center; gap:8px;}
.hpill .dot {width:8px; height:8px; border-radius:50%; background:#27C45B;}

/* Tarjetas */
[class*="st-key-card_"] {background:#fff; border:1px solid @LINE; border-top:3px solid @GOLD2; border-radius:18px; padding:20px 22px; box-shadow:0 6px 18px rgba(70,52,0,.06); gap:.6rem; min-width:0; max-width:100%;}.sub {font-weight:700; font-size:15px; margin-bottom:2px;}
[class*="st-key-card_participante_"] {min-height:320px; height:100%; flex:1 1 auto; box-sizing:border-box; transition:box-shadow .18s ease, transform .18s ease;}
[class*="st-key-card_participante_"]:hover {box-shadow:0 10px 24px rgba(70,52,0,.12); transform:translateY(-2px);}
[class*="st-key-card_participante_"][class*="_participante_inactivo"] {background:#F1F2F4 !important; border-color:#CDD1D6 !important; border-top-color:#AEB4BC !important;}
[class*="st-key-card_participante_"][class*="_participante_inactivo"]:hover {box-shadow:0 10px 24px rgba(45,50,58,.12);}
.st-key-lista_participantes [data-testid="stHorizontalBlock"]:has([class*="st-key-card_participante_"]) {align-items:stretch;}
.st-key-lista_participantes [data-testid="stHorizontalBlock"]:has([class*="st-key-card_participante_"]) > :is([data-testid="column"], [data-testid="stColumn"]) {display:flex; flex-direction:column;}
.st-key-lista_participantes [data-testid="stHorizontalBlock"]:has([class*="st-key-card_participante_"]) [data-testid="stVerticalBlock"] {flex:1 1 auto;}
.desc-vacia {display:flex; align-items:center; min-height:42px; box-sizing:border-box; background:#EDF6FD; border:1px solid #C7DFF1; border-left:4px solid #76A9D1; border-radius:10px; padding:9px 13px; color:#365A75; font-size:13px; font-weight:600; line-height:1.4;}
.fechas-participante {display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; margin:4px 0 2px;}
.fecha-participante {min-width:0; background:#F5F8FB; border:1px solid #E1E9F0; border-radius:10px; padding:9px 12px;}
.fecha-participante span {display:block; color:#647789; font-size:11px; line-height:1.3; margin-bottom:4px;}
.fecha-participante strong {display:block; color:@INK; font-size:14px; font-weight:600; font-variant-numeric:tabular-nums; white-space:nowrap;}
.fecha-participante.alerta {background:#FFF1F1; border-color:#F0C2C2; border-left:4px solid #D98282;}
.fecha-participante.alerta span, .fecha-participante.alerta strong {color:#963F3F;}
.muted {color:@MUTED; font-size:13px;}
.mc {background:#fff; border:1px solid @LINE; border-radius:18px; padding:16px 18px; box-shadow:0 6px 18px rgba(70,52,0,.06); min-height:142px;}
.mic {width:38px; height:38px; border-radius:12px; background:@PASTEL; color:#8A6A00; display:flex; align-items:center; justify-content:center; margin-bottom:10px;}
.ml {font-size:13px; color:@MUTED; line-height:1.3;}
.mv {font-size:clamp(20px,2vw,27px); font-weight:800; line-height:1.15; margin-top:2px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}.ms {font-size:12px; color:@MUTED; margin-top:4px;}
.info {background:@PASTEL; border:1px solid @LINE; color:@INK; border-radius:12px; padding:10px 14px; font-size:13px;}
.info-revocacion {background:#FDE8E7; border-color:#F0B7B2; color:#7F2D28;}

/* Botones */
.stButton > button, .stFormSubmitButton > button {border:1px solid #1B1810; background:@GOLD2; color:@INK; border-radius:12px; min-height:42px; box-shadow:none; padding:0 20px;}
.stButton > button:hover {background:#E2AE1F; border-color:#1B1810; color:@INK;}
.stButton > button p {font-weight:700; font-size:14px; color:@INK;}
.stDownloadButton > button {border:1px solid #1B1810; background:#fff; color:@INK; border-radius:12px; min-height:42px; box-shadow:none; padding:0 20px;}
.stDownloadButton > button:hover {background:@PASTEL; border-color:#1B1810; color:@INK;}
.stDownloadButton > button p {font-weight:700; font-size:14px; color:@INK;}
[class*="st-key-dl_participantes_excel"] button,
[class*="st-key-dl_participantes_excel"] button:hover {background:@GOLD2 !important; border:1px solid #1B1810 !important; color:@INK !important; border-radius:12px; min-height:42px; box-shadow:none; padding:0 20px;}
[class*="st-key-dl_participantes_excel"] button p {font-family:'Poppins','Segoe UI',sans-serif !important; font-weight:700 !important; font-size:14px !important; color:@INK !important;}
[class*="st-key-dl_participantes_excel"] button:hover {background:#E2AE1F !important;}
[class*="st-key-dl_historial_fin_csv"] button,
[class*="st-key-dl_historial_fin_csv"] button:hover {background:@GOLD2 !important; border:1px solid #1B1810 !important; color:@INK !important; border-radius:12px; min-height:42px; box-shadow:none; padding:0 20px;}
[class*="st-key-dl_historial_fin_csv"] button p {font-family:'Poppins','Segoe UI',sans-serif !important; font-weight:700 !important; font-size:14px !important; color:@INK !important;}
[class*="st-key-dl_historial_fin_csv"] button:hover {background:#E2AE1F !important;}
[class*="st-key-btn_exportar_asistencia"] button,
[class*="st-key-btn_exportar_asistencia"] button:hover {background:@GOLD2 !important; border:1px solid #1B1810 !important; color:@INK !important; border-radius:12px; min-height:42px; box-shadow:none; padding:0 20px;}
[class*="st-key-btn_exportar_asistencia"] button p {font-family:'Poppins','Segoe UI',sans-serif !important; font-weight:700 !important; font-size:14px !important; color:@INK !important;}
[class*="st-key-btn_exportar_asistencia"] button:hover {background:#E2AE1F !important;}
[class*="st-key-btn_abrir_eliminar_actividad"] button,
[class*="st-key-btn_abrir_eliminar_actividad"] button:hover {background:@GOLD2 !important; border:1px solid #1B1810 !important; color:@INK !important; border-radius:12px; min-height:42px; box-shadow:none; padding:0 20px;}
[class*="st-key-btn_abrir_eliminar_actividad"] button p {font-family:'Poppins','Segoe UI',sans-serif !important; font-weight:700 !important; font-size:14px !important; color:@INK !important;}
[class*="st-key-btn_abrir_eliminar_actividad"] button:hover {background:#E2AE1F !important;}
[class*="st-key-btn_abrir_eliminar_actividad"] button:disabled {background:#EAD89B !important; border-color:#D2B967 !important; color:#6A571E !important; cursor:not-allowed;}
[class*="st-key-btn_abrir_eliminar_actividad"] button:disabled p {color:#6A571E !important;}
[class*="st-key-mini_"] button {min-height:32px; padding:0 14px; background:#fff; border:1px solid #D6C98F; border-radius:99px;}
[class*="st-key-mini_"] button p {font-size:12px; font-weight:600;}
[class*="st-key-mini_"] button:hover {background:@PASTEL; border-color:@GOLD;}
[class*="st-key-mini_eliminar_part_"] button {background:#FDE8E7; border-color:#D98282; color:#7F2D28;}
[class*="st-key-mini_eliminar_part_"] button:hover {background:#F8D3D0; border-color:#B85C55; color:#7F2D28;}

/* Campos */
[data-testid="stWidgetLabel"] p {font-weight:600; font-size:13px;}
[data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"], [data-testid="stSelectbox"] [data-baseweb="select"] > div, [data-testid="stMultiSelect"] [data-baseweb="select"] > div, [data-testid="stDateInputField"], [data-testid="stNumberInputContainer"] {border-radius:12px !important; border:1px solid #E0D4A2 !important; background:#fff !important;}
[data-testid="stTextInputRootElement"] {min-height:44px;}
[data-testid="stSelectbox"] div:has(> input), [data-testid="stDateInput"] div:has(> input), [data-testid="stMultiSelect"] div:has(> input) {border-radius:12px !important; background:#fff !important;}
[data-baseweb="tag"] {background:@PASTEL !important; color:@INK !important; border-radius:99px !important;}

/* Chips */
.chip {display:inline-block; padding:3px 11px; border-radius:99px; font-size:12px; font-weight:600; border:1px solid #DCCB86; color:@INK; background:@PASTEL; white-space:normal; overflow-wrap:anywhere;}
.beca-rol-estado {display:flex; flex-direction:column; align-items:flex-start; gap:4px; padding:4px 0;}
.beca-rol-estado .muted {font-size:11px; line-height:1.2;}
.c-pagado, .c-activa {background:#DDF5E4; color:#14532D; border-color:#9ED9B1;}
.c-vencer {background:#FFF1BF; color:#6B4E00; border-color:#E6C34D;}
.c-dias-alerta {background:#FDE0DD; color:#8A1C14; border-color:#F0A8A2;}
.c-vencido {background:#FDE0DD; color:#8A1C14; border-color:#F0A8A2;}
.c-exento {background:#EDE6FB; color:#4B2E8A; border-color:#CDBDF2;}
.c-inact {background:#ECEAE3; color:#55503F; border-color:#D5D1C2;}
.c-ink {background:#1B1810; color:#F5D678; border-color:#1B1810;}
.clasif {background:#FFFDF3; border:1px solid transparent; border-radius:12px; padding:10px 14px; margin-bottom:8px; font-size:14px;}
.clasif .chip {margin-bottom:5px;}
.clasif.sel {border-color:@GOLD; background:@PASTEL;}

/* Gráficos propios */
.leg {display:flex; gap:16px; font-size:12px; color:@MUTED; margin:2px 0 4px 0;}
.leg i {display:inline-block; width:10px; height:10px; border-radius:3px; margin-right:6px;}
.vchart {display:flex; align-items:stretch; gap:14px; height:250px; margin-top:6px; background:repeating-linear-gradient(to top, transparent 0, transparent 49px, #F1E9CB 49px, #F1E9CB 50px);}
.vg {flex:1; display:flex; flex-direction:column; height:100%;}
.vbars {flex:1; min-height:0; display:flex; align-items:flex-end; justify-content:center; gap:5px; padding-top:22px; border-bottom:2px solid #E4D8A8;}
.vb {width:min(34px,44%); border-radius:8px 8px 0 0; position:relative; min-height:3px;}
.vb span {position:absolute; top:-18px; left:50%; transform:translateX(-50%); font-size:11px; font-weight:700; white-space:nowrap; color:@INK;}
.vl {text-align:center; font-size:12px; color:@MUTED; padding-top:6px; height:26px;}
.hr {display:flex; align-items:center; gap:12px; padding:7px 0;}
.hl {width:150px; font-size:13px; flex-shrink:0;}
.hb {flex:1; height:12px; background:#F5EFD6; border-radius:9px; overflow:hidden;}
.hb i {display:block; height:12px; border-radius:9px;}
.hv {min-width:70px; text-align:right; font-size:13px; font-weight:700;}
.pctrow {display:flex; align-items:center; gap:10px;}
.pctrow b {font-size:13px; min-width:40px; text-align:right;}
.bar {flex:1; height:10px; background:#F5EFD6; border-radius:9px; overflow:hidden;}
.bar i {display:block; height:10px; background:linear-gradient(90deg,#E3B72A,#C9A227); border-radius:9px;}

/* Tablas */
.th {font-size:12px; font-weight:700; color:@MUTED; padding-bottom:6px; white-space:normal; overflow-wrap:anywhere; line-height:1.35; text-transform:uppercase; letter-spacing:.04em;}
.hline {border-bottom:2px solid @LINE; margin:0 0 2px 0;}
.td {font-size:14px; padding:8px 0; min-width:0; overflow-wrap:anywhere; line-height:1.4;}
.nw {white-space:nowrap;}
.fila {border-bottom:1px solid #F3ECCF; margin:0;}
.tbl {width:100%; max-width:100%; table-layout:fixed; border-collapse:collapse;}
.tbl th {text-align:left; padding:10px; font-size:12px; color:@MUTED; background:#FBF7E6; border-bottom:2px solid @LINE; text-transform:uppercase; letter-spacing:.04em; overflow-wrap:anywhere;}
.tbl td {padding:10px; border-bottom:1px solid #F3ECCF; font-size:14px; overflow-wrap:anywhere;}
.dg {font-size:12px; font-weight:700; letter-spacing:.08em; color:#8A6A00; text-transform:uppercase; margin:14px 0 2px 0;}

/* Asistencia tipo banner */
.att-title {font-size:12px; font-weight:600; text-align:center; line-height:1.35;}
.att-title .t {font-size:13px;}
.att-head {font-size:12px; font-weight:700; color:@MUTED; text-transform:uppercase; letter-spacing:.04em;}
[class*="st-key-att"] {display:flex; justify-content:center;}
[class*="st-key-att"] button {width:34px; min-width:34px; height:34px; min-height:34px; padding:0; border-radius:50%; border:2px solid #D9CFA6; background:#fff; box-shadow:none; transition:all .15s;}
[class*="st-key-att"] button:hover {border-color:#C9A227; background:#FFF8DC; transform:scale(1.05);}
[class*="st-key-attp_"] button, [class*="st-key-attp_"] button:hover {background:#CDE8D3; border-color:#8FC39E;}
[class*="st-key-atta_"] button, [class*="st-key-atta_"] button:hover {background:#F6D2CB; border-color:#DFA196;}
[class*="st-key-attp_"] button p {color:#3F7D52 !important; font-size:16px; font-weight:700;}
[class*="st-key-atta_"] button p {color:#A5554A !important; font-size:16px; font-weight:700;}
[class*="st-key-attx_"] button, [class*="st-key-attx_"] button:disabled {background:#E7E8EA !important; border-color:#C9CDD2 !important; box-shadow:none !important; opacity:1 !important; cursor:not-allowed !important;}
[class*="st-key-attx_"] button p {color:#9AA0A6 !important; font-size:16px;}
.att-archived-mark {width:30px; height:30px; margin:2px auto; border:2px solid #D9CFA6; border-radius:50%; display:flex; align-items:center; justify-content:center; font-weight:700;}
.att-archived-mark.present {background:#CDE8D3; border-color:#8FC39E; color:#3F7D52;}
.att-archived-mark.absent {background:#F6D2CB; border-color:#DFA196; color:#A5554A;}
/* Tablas anchas: conservar columnas y desplazar dentro de la tarjeta. */
.st-key-card_lista, .st-key-card_tabla, .st-key-card_asis, .st-key-card_seg, .st-key-card_becas_tabla,
.st-key-card_hist {
  max-width:100%; overflow-x:auto; overflow-y:hidden;
}
.st-key-card_lista [data-testid="stHorizontalBlock"],
.st-key-card_tabla [data-testid="stHorizontalBlock"],
.st-key-card_seg [data-testid="stHorizontalBlock"],
.st-key-card_becas_tabla [data-testid="stHorizontalBlock"],
.st-key-card_hist [data-testid="stHorizontalBlock"] {
  width:max-content; min-width:100%; flex-wrap:nowrap;
}
.st-key-card_lista [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]),
.st-key-card_tabla [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]),
.st-key-card_seg [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]),
.st-key-card_becas_tabla [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]),
.st-key-card_hist [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]) {
  flex:0 0 160px !important; min-width:160px !important;
}
.st-key-card_lista [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]):first-child,
.st-key-card_tabla [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]):first-child,
.st-key-card_seg [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]):first-child,
.st-key-card_becas_tabla [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]):first-child,
.st-key-card_hist [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]):first-child {
  flex-basis:200px !important; min-width:200px !important;
}
.st-key-card_asis [data-testid="stHorizontalBlock"] {width:max-content; min-width:100%; flex-wrap:nowrap;}
.st-key-card_asis [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]) {flex:0 0 110px !important; min-width:110px !important;}
.st-key-card_asis [data-testid="stHorizontalBlock"] > :is([data-testid="column"], [data-testid="stColumn"]):first-child {flex-basis:230px !important; min-width:230px !important;}

/* Arreglo de superposiciones: Streamlit aplica margen negativo a st.markdown */
[data-testid="stMarkdown"], [data-testid="stMarkdownContainer"], .stMarkdown {margin-bottom:0 !important; margin-top:0 !important;}
[data-testid="stMarkdownContainer"] p {margin-bottom:0 !important;}
[data-testid="stElementContainer"] {min-width:0; max-width:100%;}
[data-testid="stHorizontalBlock"] {align-items:stretch;}
.mc {height:100%; min-height:165px; box-sizing:border-box;}
.nav-g {margin:18px 0 6px 6px !important; line-height:1.3;}
.hero {margin-bottom:14px;}
"""
CSS = (CSS.replace("@BG", C_BG).replace("@INK", C_INK).replace("@SIDE", C_SIDE).replace("@GOLD2", C_GOLD2)
       .replace("@GOLD", C_GOLD).replace("@PASTEL", C_PASTEL).replace("@LINE", C_LINE).replace("@MUTED", C_MUTED))
st.markdown("<style>" + re.sub(r"\s*\n\s*", " ", CSS) + "</style>", unsafe_allow_html=True)

# ─────────────────────────────────── UTILIDADES ──────────────────────────────
def ahora() -> datetime:
    """Fecha y hora actuales en Chile (sin zona, para guardarlas simples)."""
    return (datetime.now(TZ) if TZ else datetime.now()).replace(tzinfo=None)


def fecha_hora_local(valor: str | datetime | None) -> datetime | None:
    """Convierte marcas de tiempo de Supabase (UTC) a la hora local de Chile."""
    if not valor:
        return None
    try:
        instante = valor if isinstance(valor, datetime) else datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
        if instante.tzinfo is None:
            instante = instante.replace(tzinfo=timezone.utc)
        if TZ:
            instante = instante.astimezone(TZ)
        return instante.replace(tzinfo=None)
    except (TypeError, ValueError, OverflowError):
        return None


def hoy() -> date:
    return ahora().date()


def b64(nombre: str) -> str:
    ruta = ASSETS / nombre
    if not ruta.exists():
        return ""
    mime = "image/png" if nombre.endswith("png") else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(ruta.read_bytes()).decode()


def _p(s: str) -> str:
    # "$" se escapa para que Markdown no lo confunda con fórmulas matemáticas
    return re.sub(r">\s+<", "><", s.strip()).replace("$", "&#36;")


def html(s: str) -> None:
    st.markdown(_p(s), unsafe_allow_html=True)


def celda(col, s: str) -> None:
    col.markdown(_p(s), unsafe_allow_html=True)


def td(col, contenido: str, extra: str = "") -> None:
    celda(col, f'<div class="td {extra}">{contenido}</div>')


def cabecera(anchos: list[float], titulos: list[str]) -> None:
    for col, t in zip(st.columns(anchos), titulos):
        celda(col, f'<div class="th">{escape(t)}</div>')
    html('<div class="hline"></div>')


def sep() -> None:
    html('<div class="fila"></div>')


def icono(nombre: str) -> str:
    return (f'<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICONOS[nombre]}</svg>')


def plata(v: float) -> str:
    return "$ " + f"{v:,.0f}".replace(",", ".")


def corto(v: float) -> str:
    if v >= 1_000_000:
        millones = f"{v / 1_000_000:.1f}".replace(".", ",")
        if millones.endswith(",0"):
            millones = millones[:-2]
        return f"$ {millones}M"
    if v >= 1000:
        return f"$ {v / 1000:.0f}mil"
    return plata(v)


def fecha_txt(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else "—"


def fecha_corta(d: date | None) -> str:
    return d.strftime("%d/%m/%y") if d else "—"


def fecha_larga(d: date) -> str:
    return f"{d.day} de {MESES_LARGO[d.month - 1]} de {d.year}"


def ultimos_meses(n: int) -> list[tuple[int, int]]:
    h = hoy()
    out = []
    for i in range(n - 1, -1, -1):
        a, m = divmod(h.year * 12 + h.month - 1 - i, 12)
        out.append((a, m + 1))
    return out


def etiqueta_mes(k: tuple[int, int]) -> str:
    return f"{MESES[k[1] - 1]} {str(k[0])[-2:]}"


def total_mes(lista: list[dict], k: tuple[int, int]) -> int:
    return sum(x["monto"] for x in lista if (x["fecha"].year, x["fecha"].month) == k)


def chip(estado: str) -> str:
    clase = {"Pagado": "c-pagado", "Por vencer": "c-vencer", "Vencido": "c-vencido", "Becado (exento)": "c-exento",
             "Becada": "c-exento", "Activa": "c-activa", "Inactiva": "c-inact",
             "Beca revocada": "c-inact"}.get(estado, "")
    punto = "● " if estado in ("Pagado", "Por vencer", "Vencido") else ""
    return f'<span class="chip {clase}">{punto}{escape(estado)}</span>'


def tabla_html(cabeceras: list[str], filas: list[list[str]]) -> str:
    th = "".join(f"<th>{escape(c)}</th>" for c in cabeceras)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in f) + "</tr>" for f in filas)
    return f'<table class="tbl"><tr>{th}</tr>{tr}</table>'


def barra(pct: int | None) -> str:
    if pct is None:
        return '<div class="pctrow"><span class="muted">Sin datos</span></div>'
    return f'<div class="pctrow"><div class="bar"><i style="width:{pct}%"></i></div><b>{pct}%</b></div>'


def a_csv(cabeceras: list[str], filas: list[list], delimitador: str = ",") -> bytes:
    return crear_csv(cabeceras, filas, delimitador)


def voucher_demo(texto: str) -> bytes:
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (480, 300), "#FFFCEF")
    d = ImageDraw.Draw(img)
    d.rectangle([8, 8, 471, 291], outline="#3A3A3A", width=3)
    d.text((30, 40), "COMPROBANTE DE EJEMPLO", fill="#3A3A3A")
    d.text((30, 90), texto, fill="#706F6F")
    d.text((30, 140), "Datos ficticios para demostración", fill="#D7AE00")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


# ── Componentes visuales ──
def hero(seccion: str, titulo_txt: str, sub: str, stats: list[tuple[str, object]] | None = None) -> None:
    caja = "".join(f'<div class="hstat"><span>{escape(l)}</span><b>{escape(str(v))}</b></div>' for l, v in (stats or []))
    html(f'<div class="hero"><div class="hmain"><div class="eyebrow">CRÉETE EL CUENTO · {escape(seccion.upper())}</div>'
         f'<div class="h1">{escape(titulo_txt)}</div><div class="hsub">{escape(sub)}</div>'
         f'<div class="hstats">{caja}</div></div><div class="hpill"><span class="dot"></span>{fecha_larga(hoy())}</div></div>')


def mc(ic: str, label: str, valor: str, sub: str = "") -> str:
    return (f'<div class="mc"><div class="mic">{icono(ic)}</div><div class="ml">{escape(label)}</div>'
            f'<div class="mv">{escape(valor)}</div><div class="ms">{escape(sub)}</div></div>')


def grafico_barras(etiquetas: list[str], series: list[tuple[str, list[float], str]]) -> str:
    mx = max([v for _, vals, _ in series for v in vals] + [1])
    grupos = ""
    for i, e in enumerate(etiquetas):
        barras = ""
        for nombre, vals, color in series:
            v = vals[i]
            alto = 0 if v == 0 else max(v / mx * 100, 2)
            etq = f"<span>{corto(v)}</span>" if v else ""
            barras += f'<div class="vb" title="{escape(nombre)}: {plata(v)}" style="height:{alto:.1f}%;background:{color}">{etq}</div>'
        grupos += f'<div class="vg"><div class="vbars">{barras}</div><div class="vl">{escape(e)}</div></div>'
    leyenda = "".join(f'<span><i style="background:{c}"></i>{escape(n)}</span>' for n, _, c in series)
    return f'<div class="leg">{leyenda}</div><div class="vchart">{grupos}</div>'


def grafico_h(datos: list[tuple[str, float]], color: str = C_GOLD2, fmt=lambda v: str(int(v)), maximo: float | None = None) -> str:
    if not datos:
        return '<div class="muted">Sin datos para mostrar.</div>'
    mx = maximo or max([v for _, v in datos] + [1])
    filas = ""
    for lab, v in datos:
        filas += (f'<div class="hr"><div class="hl">{escape(lab)}</div><div class="hb"><i style="width:{min(v / mx * 100, 100):.1f}%;'
                  f'background:{color}"></i></div><div class="hv">{escape(fmt(v))}</div></div>')
    return filas


# ───────────────────────────── CAPA DE DATOS (en memoria) ─────────────────────
def invalidar_cache_historial() -> None:
    st.session_state.pop("_historial_acciones_cache", None)


def nombre_responsable_actual() -> str:
    s = st.session_state
    nombre = str(s.get("usuario_nombre") or "").strip()
    correo = str(s.get("usuario_email") or "").strip()
    return nombre or correo or "Responsable no registrado"


def registrar_log(
    accion: str,
    detalle: str,
    archivo_nombre: str | None = None,
    archivo_bytes: bytes | None = None,
    evitar_duplicado_desde: datetime | str | None = None,
    url_comprobante: str | None = None,
) -> None:
    s = st.session_state
    s.setdefault("historial_logs", [])
    email_usuario = s.get("usuario_email")
    if not email_usuario:
        try:
            email_usuario = getattr(cliente_supabase().auth.get_user().user, "email", None)
        except Exception:
            email_usuario = None
    try:
        guardar_accion_historial(
            cliente_supabase(),
            email_usuario or "sistema@desconocido.com",
            accion,
            detalle,
            url_comprobante=url_comprobante,
            evitar_duplicado_desde=evitar_duplicado_desde,
        )
    except Exception as exc:
        nuevo_id = max([x["id"] for x in s.historial_logs] + [0]) + 1
        s.historial_logs.insert(0, dict(
            id=nuevo_id,
            ts=ahora(),
            accion=accion,
            detalle=detalle,
            responsable=nombre_responsable_actual(),
            archivo_nombre=archivo_nombre,
            archivo_bytes=archivo_bytes,
        ))
        s.setdefault("_historial_errores", []).append(
            f"La acción se realizó, pero no se pudo guardar en el historial de Supabase: {exc}"
        )
    invalidar_cache_historial()

def cargar_participantes_desde_db() -> list:
    """Carga todos los participantes desde Supabase."""
    try:
        response = cliente_supabase().table("Participantes").select("*").execute()
        return response.data if response.data else []
    except Exception as e:
        print(f"Error al cargar participantes: {e}")
        return []

# ─────────────────────────────────────────────────────────────────────────────
# FUNCIONES PARA ACTIVIDADES Y ASISTENCIA (SUPABASE)
# ─────────────────────────────────────────────────────────────────────────────

def cargar_actividades_desde_db() -> list:
    try:
        response = cliente_supabase().table("Actividades").select("*").order("fecha", desc=True).execute()
        return response.data if response.data else []
    except Exception as e:
        print(f"Error al cargar actividades: {e}")
        return []

def guardar_actividad_en_db(
    nombre: str, tipo: str, modalidad: str, fecha: date, descripcion: str = "", periodo: str | None = None
) -> dict | None:
    try:
        data = {
            "nombre": nombre,
            "tipo": tipo,
            "modalidad": modalidad,
            "fecha": fecha.isoformat(),
            "descripcion": descripcion,
            "periodo": str(periodo or fecha.year),
        }
        response = cliente_supabase().table("Actividades").insert(data).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Error al guardar actividad: {e}")
        return None


def actualizar_actividad_en_db(actividad_id: int, datos: dict) -> None:
    cliente_supabase().table("Actividades").update(datos).eq("id", actividad_id).execute()


def eliminar_actividad_en_db(actividad_id: int) -> None:
    """Elimina primero las marcas asociadas y luego la actividad en Supabase."""
    cliente = cliente_supabase()
    cliente.table("Asistencia_actividad").delete().eq("actividad_id", actividad_id).execute()
    cliente.table("Actividades").delete().eq("id", actividad_id).execute()


def periodo_valido(periodo: str) -> bool:
    return len(periodo) == 4 and periodo.isdigit() and 1900 <= int(periodo) <= 9999


def periodo_de_actividad(actividad: dict) -> str:
    # El año de la actividad determina su período; mantener ambos campos
    # independientes permitía que actividades futuras aparecieran bajo otro año.
    return str(actividad["fecha"].year)


def actividades_del_periodo_seleccionado() -> tuple[str, list[dict]]:
    """Conserva la selección entre páginas y la corrige si el período desapareció."""
    s = st.session_state
    actividades = sorted(s.actividades, key=lambda act: (act["fecha"], act["id"]))
    periodos = sorted({periodo_de_actividad(act) for act in actividades}, reverse=True)
    opciones = ["Todos", *periodos]

    solicitado = s.pop("_asis_periodo_solicitado", None)
    if solicitado in opciones:
        s["_periodo_asistencia_seleccionado"] = solicitado
    elif s.get("_periodo_asistencia_seleccionado") not in opciones:
        s["_periodo_asistencia_seleccionado"] = periodos[0] if periodos else "Todos"

    periodo = s.get("_periodo_asistencia_seleccionado", "Todos")
    filtradas = (
        actividades
        if periodo == "Todos"
        else [act for act in actividades if periodo_de_actividad(act) == periodo]
    )
    return periodo, filtradas


def guardar_periodo_asistencia_seleccionado() -> None:
    """Copia el valor del widget a estado persistente entre páginas."""
    st.session_state["_periodo_asistencia_seleccionado"] = st.session_state.get(
        "asis_periodo_widget", "Todos"
    )


def sincronizar_periodo_con_fecha(clave_fecha: str, clave_periodo: str) -> None:
    fecha = st.session_state.get(clave_fecha)
    if isinstance(fecha, date):
        st.session_state[clave_periodo] = str(fecha.year)


def cargar_asistencias_desde_db() -> tuple[set, set]:
    presentes, ausentes = set(), set()
    try:
        response = cliente_supabase().table("Asistencia_actividad").select("actividad_id, participante_id, asistio").execute()
        for r in response.data:
            key = (r["actividad_id"], r["participante_id"])
            if r["asistio"]: presentes.add(key)
            else: ausentes.add(key)
    except Exception as e:
        print(f"Error al cargar asistencias: {e}")
    return presentes, ausentes


def cargar_asistencias_archivadas_desde_db() -> tuple[list[dict], str | None]:
    try:
        response = (
            cliente_supabase()
            .table("Asistencia_actividad_historica")
            .select(
                "actividad_id, participante_id_historico, participante_nombre, "
                "participante_rol, asistio"
            )
            .order("actividad_id")
            .order("participante_nombre")
            .execute()
        )
        return response.data or [], None
    except Exception as exc:
        print(f"Error al cargar asistencias históricas: {exc}")
        return [], str(exc)


def guardar_asistencia_en_db(actividad_id: int, participante_id: int, asistio: bool) -> bool:
    try:
        data = {"actividad_id": actividad_id, "participante_id": participante_id, "asistio": asistio}
        cliente_supabase().table("Asistencia_actividad").upsert(data, on_conflict="actividad_id,participante_id").execute()
        return True
    except Exception as e:
        print(f"Error al guardar asistencia: {e}")
        return False

def borrar_asistencia_db(actividad_id: int, participante_id: int) -> bool:
    """Elimina el registro de asistencia cuando se desmarca (vuelve a blanco)."""
    try:
        cliente_supabase().table("Asistencia_actividad").delete().eq("actividad_id", actividad_id).eq("participante_id", participante_id).execute()
        return True
    except Exception as e:
        print(f"Error al borrar asistencia: {e}")
        return False

def iniciar_datos() -> None:
    """Inicializa datos desde Supabase."""
    requeridos = (
        "participantes", "actividades", "asistencias", "ausencias",
        "asistencias_archivadas", "asistencias_archivadas_error", "pagos", "membresias",
        "pagos_db_ok", "becas", "becas_db_ok", "donaciones", "donaciones_db_ok",
        "historial_logs",
    )
    if all(key in st.session_state for key in requeridos):
        return  # Ya está inicializado
    
    s = st.session_state
    
    # 1. Participantes
    s.participantes = []
    for p in cargar_participantes_desde_db():
        s.participantes.append({
            "id": p["id"], "nombre": p["nombre"], "correo": p["correo"],
            "telefono": p.get("telefono", ""), "pais": p.get("pais", "Chile"),
            "rol": p.get("rol", "Emprendedora"),
            "descripcion": obtener_descripcion_profesional(p),
            "estado": p.get("estado", "Activa"), "carta_nombre": None, "carta": None,
            "creado_en": p.get("created_at") or p.get("creado_en"),
            "url_carta_compromiso": p.get("url_carta_compromiso"),
        })
    
    # 2. Actividades
    s.actividades = []
    for a in cargar_actividades_desde_db():
        fecha = datetime.fromisoformat(a["fecha"]).date() if isinstance(a["fecha"], str) else a["fecha"]
        s.actividades.append({
            "id": a["id"], "tipo": a.get("tipo", "Taller"), "nombre": a.get("nombre", ""),
            "fecha": fecha, "modalidad": a.get("modalidad", "Online"), "descripcion": a.get("descripcion", ""),
            "periodo": str(a.get("periodo") or fecha.year),
        })
    
    # 3. Asistencias
    s.asistencias, s.ausencias = cargar_asistencias_desde_db()
    s.asistencias_archivadas, s.asistencias_archivadas_error = (
        cargar_asistencias_archivadas_desde_db()
    )
    
    # 4. Pagos persistidos; si falla la carga, se bloquean escrituras hasta reintentar.
    try:
        s.pagos = cargar_pagos_db(cliente_supabase())
        s.membresias = crear_membresias(s.pagos)
        s.pagos_db_ok, s.pagos_db_error = True, None
    except Exception as exc:
        s.membresias, s.pagos = {}, []
        s.pagos_db_ok, s.pagos_db_error = False, str(exc)

    # 5. Becas persistidas en Supabase.
    try:
        s.becas = cargar_becas_db(cliente_supabase())
        s.becas_db_ok, s.becas_db_error = True, None
    except Exception as exc:
        s.becas = []
        s.becas_db_ok, s.becas_db_error = False, str(exc)

    # 6. Donaciones persistidas en Supabase.
    try:
        s.donaciones = cargar_donaciones_db(cliente_supabase())
        s.donaciones_db_ok, s.donaciones_db_error = True, None
    except Exception as exc:
        s.donaciones = []
        s.donaciones_db_ok, s.donaciones_db_error = False, str(exc)

    # 7. Otros estados en memoria
    s.historial_logs = []
    s.carta_n, s.beca_n, s.pagina = 0, 0, "Panel"


def participante(pid: int) -> dict:
    return next(p for p in st.session_state.participantes if p["id"] == pid)


def sincronizar_descripciones_participantes() -> None:
    response = cliente_supabase().table("Participantes").select("*").execute()
    descripciones = {
        fila["id"]: obtener_descripcion_profesional(fila)
        for fila in response.data or []
    }
    for p in st.session_state.participantes:
        if p["id"] in descripciones:
            p["descripcion"] = descripciones[p["id"]]


# ─────────────────────────────────────────────────────────────────────────────


def crear_actividad(
    tipo: str, nombre: str, fecha: date, modalidad: str, descripcion: str = "", periodo: str | None = None
) -> bool:
    """Crea una actividad y la guarda en Supabase."""
    s = st.session_state
    
    periodo = str(periodo or fecha.year)
    actividad_db = guardar_actividad_en_db(nombre or tipo, tipo, modalidad, fecha, descripcion, periodo)
    
    if actividad_db:
        s.actividades.append({
            "id": actividad_db["id"], "tipo": tipo, "nombre": nombre or tipo,
            "fecha": fecha, "modalidad": modalidad, "descripcion": descripcion, "periodo": periodo,
        })
        s["_asis_periodo_solicitado"] = periodo
        registrar_log(
            "Nueva actividad",
            f"Se creó '{nombre or tipo}' ({tipo}, {modalidad.lower()}) para el {fecha_txt(fecha)}, período {periodo}.",
        )
        return True
    return False

def estado_pago(p: dict) -> str:
    b = beca_actual(p["id"])
    h = hoy()
    if beca_vigente(p, b, h):
        return "Becado (exento)"
    m = st.session_state.membresias.get(p["id"])
    if not m:
        return (
            "Vencido"
            if p.get("rol") == "Becada" and b and b["termino"] < h
            else "Pendiente"
        )
    dias = (m["vencimiento"] - h).days
    return "Vencido" if dias < 0 else "Por vencer" if dias <= DIAS_ALERTA else "Pagado"


def filas_pagos() -> list[dict]:
    filas = []
    for p in st.session_state.participantes:
        est = estado_pago(p)
        m = st.session_state.membresias.get(p["id"], {})
        b = beca_actual(p["id"])
        inicio, vence = fechas_pago(p, b, m, hoy())
        filas.append(dict(
            p=p,
            estado=est,
            inicio=inicio,
            vence=vence,
            periodo_beca=bool(p.get("rol") == "Becada" and b and not m),
        ))
    return filas


def ultimo_comprobante(pid: int) -> dict | None:
    cs = [x for x in st.session_state.pagos if x["participante_id"] == pid and x["comprobante_url"]]
    return max(cs, key=lambda x: (x["fecha"], str(x.get("creado_en") or ""), str(x["id"]))) if cs else None


def nombre_participante_pago(pago: dict) -> str:
    pid = pago.get("participante_id")
    p = next((persona for persona in st.session_state.participantes if persona["id"] == pid), None)
    return p["nombre"] if p else "Participante eliminada"


def eliminar_participante(pid: int) -> str | None:
    s = st.session_state
    p = participante(pid)
    nombre = p["nombre"]
    ruta_carta = p.get("url_carta_compromiso")
    inicio_eliminacion = datetime.now(timezone.utc)
    actividades_por_id = {actividad["id"]: actividad for actividad in s.actividades}
    marcas_locales = [
        {
            "actividad_id": aid,
            "participante_id_historico": pid,
            "participante_nombre": nombre,
            "participante_rol": p["rol"],
            "asistio": True,
        }
        for aid, participante_id in s.asistencias
        if participante_id == pid and aid in actividades_por_id
    ] + [
        {
            "actividad_id": aid,
            "participante_id_historico": pid,
            "participante_nombre": nombre,
            "participante_rol": p["rol"],
            "asistio": False,
        }
        for aid, participante_id in s.ausencias
        if participante_id == pid and aid in actividades_por_id
    ]

    cliente_supabase().rpc(
        "eliminar_participante_conservar_historial",
        {"p_participante_id": pid},
    ).execute()

    advertencia = None
    if ruta_carta:
        prefijo_carta = f"cartas/{pid}/"
        if not str(ruta_carta).startswith(prefijo_carta):
            advertencia = "No se pudo verificar la ruta de la carta para eliminarla de Storage."
        else:
            try:
                cliente_supabase().storage.from_(SUPABASE_LETTERS_BUCKET).remove([ruta_carta])
            except Exception as exc:
                advertencia = f"No se pudo eliminar la carta de Storage: {exc}"

    s.participantes = [persona for persona in s.participantes if persona["id"] != pid]
    s.becas = [beca for beca in s.becas if beca["participante_id"] != pid]
    s.asistencias = {marca for marca in s.asistencias if marca[1] != pid}
    s.ausencias = {marca for marca in s.ausencias if marca[1] != pid}
    asistencias_archivadas_previas = s.asistencias_archivadas
    s.asistencias_archivadas, error_archivo = cargar_asistencias_archivadas_desde_db()
    s.asistencias_archivadas_error = error_archivo
    if error_archivo:
        historicas = {
            (registro["actividad_id"], registro["participante_id_historico"]): registro
            for registro in asistencias_archivadas_previas
        }
        historicas.update({
            (registro["actividad_id"], registro["participante_id_historico"]): registro
            for registro in marcas_locales
        })
        s.asistencias_archivadas = list(historicas.values())
    s.pagos = [
        {**pago, "participante_id": None} if pago.get("participante_id") == pid else pago
        for pago in s.pagos
    ]
    s.membresias.pop(pid, None)
    s.setdefault("cartas_inaccesibles", set()).discard(pid)
    registrar_log(
        "Eliminación de participante",
        f"Se eliminó a {nombre}; los pagos históricos y las asistencias se conservaron.",
        evitar_duplicado_desde=inicio_eliminacion,
    )
    if error_archivo:
        mensaje = (
            "La participante se eliminó y la asistencia quedó archivada en Supabase, "
            f"pero no se pudo actualizar su vista local: {error_archivo}"
        )
        advertencia = f"{advertencia} {mensaje}" if advertencia else mensaje
    return advertencia


def registrar_pago(pid: int, monto: int, metodo: str, fecha: date, meses: int, archivo=None) -> None:
    s = st.session_state
    persona = participante(pid)
    pago = guardar_pago_db(
        cliente_supabase(), SUPABASE_PAYMENTS_BUCKET, pid, monto, metodo, fecha, meses, archivo, hoy()
    )
    pago["_responsable"] = nombre_responsable_actual()
    s.pagos.append(pago)
    s.membresias[pid] = dict(inicio=pago["inicio"], vencimiento=pago["vencimiento"])
    participante(pid)["estado"] = "Activa"
    detalle = f"Se registró pago de {plata(monto)} para {persona['nombre']}."
    email_usuario = s.get("usuario_email")
    if not email_usuario:
        try:
            usuario = cliente_supabase().auth.get_user().user
            email_usuario = getattr(usuario, "email", None)
        except Exception:
            email_usuario = None
    datos_historial = {
        "usuario_responsable": email_usuario or "sistema@desconocido.com",
        "tipo_accion": "Registro de pago",
        "detalle": detalle,
        # El bucket de comprobantes es privado; se almacena la ruta para descargarlo
        # de forma autenticada desde el historial.
        "url_comprobante": pago.get("comprobante_url") or None,
    }
    try:
        cliente_supabase().table("historial_acciones").insert(datos_historial).execute()
    except Exception as exc:
        st.warning(f"El pago se guardó, pero no se pudo registrar en historial_acciones: {exc}")
    invalidar_cache_historial()


def registrar_donacion(donante: str, monto: int, fecha: date, archivo) -> None:
    s = st.session_state
    donacion = guardar_donacion_db(
        cliente_supabase(), SUPABASE_PAYMENTS_BUCKET, donante, monto, fecha, archivo
    )
    s.donaciones.append(donacion)
    registrar_log(
        "Registro de donación",
        f"Se registró donación de {plata(monto)} de '{donante}'.",
        archivo.name if archivo else None,
        archivo.getvalue() if archivo else None,
        url_comprobante=donacion.get("comprobante_url"),
    )


def email_valido(c: str) -> bool:
    return re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", c) is not None


def correo_ya_registrado_en_db(correo: str) -> bool:
    filas = cliente_supabase().table("Participantes").select("correo").execute().data or []
    normalizado = correo.strip().casefold()
    return any(
        str(fila.get("correo") or "").strip().casefold() == normalizado
        for fila in filas
    )


#NUEVO, PARA EL SUPABASE
def guardar_participante_en_db(
    nombre: str, correo: str, telefono: str, pais: str, rol: str, estado: str, descripcion: str
) -> dict | None:
    """Guarda un nuevo participante en la tabla de Supabase."""
    try:
        response = cliente_supabase().table("Participantes").insert({
            "nombre": nombre,
            "correo": correo,
            "telefono": telefono,
            "pais": pais,
            "rol": rol,
            "estado": estado,
            "descripcion_profesional": descripcion,
        }).execute()
        if not response.data:
            raise RuntimeError("Supabase no confirmó el registro de la participante.")
        return response.data[0]
    except Exception as e:
        st.error(f"Error al guardar en base de datos: {e}")
        return None
#HASTA AQUI


def actualizar_participante_en_db(pid: int, datos: dict[str, str]) -> tuple[dict | None, str | None]:
    try:
        response = cliente_supabase().table("Participantes").update(datos).eq("id", pid).select("*").execute()
        if not response.data:
            raise RuntimeError("Supabase no confirmó la actualización de la participante.")
        return response.data[0], None
    except Exception as exc:
        return None, str(exc)


def sincronizar_estado_participantes_beca() -> list[str]:
    s = st.session_state
    errores = []
    for p in s.participantes:
        if p.get("rol") != "Becada":
            continue
        beca = beca_actual(p["id"])
        if not beca:
            continue

        if beca_vigente(p, beca, hoy()):
            datos = {"estado": "Activa"}
        elif beca.get("estado") == "Revocada":
            datos = {"estado": "Beca revocada"}
        else:
            continue

        if all(p.get(campo) == valor for campo, valor in datos.items()):
            continue

        actualizado, error = actualizar_participante_en_db(p["id"], datos)
        if error or actualizado is None:
            errores.append(
                f'{p["nombre"]}: {error or "Supabase no confirmó los cambios."}'
            )
            continue
        p.update(datos)
    return errores


@st.dialog("Editar participante", width="large")
def dialogo_editar_participante(pid: int) -> None:
    p = participante(pid)
    token = st.session_state.get("_edicion_participante_token", 0)
    with st.form(key=f"form_editar_part_{pid}_{token}"):
        c1, c2 = st.columns(2)
        nombre = c1.text_input("Nombre completo", value=p["nombre"], key=f"edit_nombre_{pid}_{token}")
        correo = c2.text_input("Correo electrónico", value=p["correo"], key=f"edit_correo_{pid}_{token}")
        telefono = c1.text_input("Teléfono", value=p.get("telefono", ""), key=f"edit_tel_{pid}_{token}")
        pais = c2.selectbox(
            "País", PAISES, index=PAISES.index(p["pais"]) if p.get("pais") in PAISES else PAISES.index("Otro"),
            key=f"edit_pais_{pid}_{token}",
        )
        rol = c1.selectbox(
            "Rol", ROLES, index=ROLES.index(p["rol"]) if p.get("rol") in ROLES else 0,
            key=f"edit_rol_{pid}_{token}",
        )
        descripcion = st.text_area(
            "Descripción profesional", value=p.get("descripcion", ""),
            height=120, key=f"edit_desc_{pid}_{token}",
        )
        st.divider()
        st.markdown("**Carta de compromiso**")
        if p.get("url_carta_compromiso"):
            st.caption(f"Archivo actual: {p.get('carta_nombre') or 'Carta de compromiso'}")
        else:
            st.caption("No hay una carta cargada.")
        carta_nueva = st.file_uploader(
            "Reemplazar carta (opcional)",
            type=CARTA_TIPOS,
            key=f"edit_carta_{pid}_{token}",
            help="Si no adjuntas un archivo, se conservará la carta actual.",
        )
        guardar = st.form_submit_button("Guardar cambios")

    if not guardar:
        return

    nombre, correo = nombre.strip(), correo.strip().lower()
    beca_actual_participante = beca_actual(pid)
    tiene_beca_vigente = (
        beca_actual_participante is not None
        and beca_vigente(p, beca_actual_participante, hoy())
    )
    if not nombre or not correo:
        st.error("Completa el nombre y el correo electrónico.")
    elif not email_valido(correo):
        st.error("El correo no tiene un formato válido.")
    elif any(otro["id"] != pid and otro["correo"].strip().lower() == correo
             for otro in st.session_state.participantes):
        st.error("Ese correo ya está registrado por otra participante.")
    elif rol != p["rol"] and tiene_beca_vigente:
        st.error("Revoca primero la beca vigente desde el módulo Becas; después podrás cambiar el rol.")
    else:
        datos = {
            "nombre": nombre,
            "correo": correo,
            "telefono": telefono.strip(),
            "pais": pais,
            "rol": rol,
            "descripcion": descripcion.strip(),
        }
        datos_db = {clave: valor for clave, valor in datos.items() if clave != "descripcion"}
        datos_db["descripcion_profesional"] = datos["descripcion"]
        if rol != p["rol"]:
            datos_db["estado"] = SIGUIENTE_PASO[rol][0]
        actualizado, error = actualizar_participante_en_db(pid, datos_db)
        if error or actualizado is None:
            st.error(f"No se pudo actualizar la participante: {error or 'Supabase no devolvió los datos actualizados.'}")
        else:
            cambios = []
            for campo, etiqueta in (
                ("nombre", "nombre"),
                ("correo", "correo"),
                ("telefono", "teléfono"),
                ("pais", "país"),
                ("rol", "rol"),
                ("descripcion", "descripción profesional"),
            ):
                anterior = str(p.get(campo) or "").strip()
                nuevo = str(datos[campo] or "").strip()
                if anterior != nuevo:
                    if campo == "rol":
                        cambios.append(f"rol de {anterior} a {nuevo}")
                    else:
                        cambios.append(etiqueta)
            p.update(datos)
            p["descripcion"] = obtener_descripcion_profesional(actualizado) or datos["descripcion"]
            p["estado"] = actualizado.get("estado", datos_db.get("estado", p.get("estado")))
            if cambios:
                registrar_log(
                    "Actualización de participante",
                    f"Se actualizaron los datos de {nombre}: {', '.join(cambios)}.",
                )
            if carta_nueva is not None:
                try:
                    guardar_carta_participante(pid, carta_nueva)
                except Exception as exc:
                    st.error(
                        f"Los datos de {nombre} se actualizaron, pero no se pudo reemplazar "
                        f"la carta: {exc}"
                    )
                    return
                st.session_state.flash = f"Datos y carta de {nombre} actualizados."
            else:
                st.session_state.flash = f"Datos de {nombre} actualizados."
            st.rerun()


#NUEVO PARA EL SUPABASE
def guardar_participante() -> None:
    s = st.session_state
    nombre, correo = s.f_nombre.strip(), s.f_correo.strip().lower()
    carta = s.get(f"f_carta_{s.carta_n}")
    es_becada = s.f_rol == "Becada"
    motivo_beca = s.get("f_beca_motivo", "").strip()
    inicio_beca = s.get("f_beca_inicio", hoy())
    termino_beca = s.get("f_beca_termino", sumar_meses(hoy(), 6))
    
    # Validaciones
    if not nombre or not correo or not s.f_rol or not s.f_pais:
        s.f_msg = ("error", "Completa nombre, correo, país y rol para guardar.")
    elif not email_valido(correo):
        s.f_msg = ("error", "El correo no tiene un formato válido.")
    elif any(p["correo"].strip().casefold() == correo.casefold() for p in s.participantes):
        s.f_msg = ("error", "Ese correo ya está registrado: no se permiten duplicados.")
    elif s.f_rol == "Mentora" and carta is None:
        s.f_msg = ("error", "La carta de compromiso es obligatoria para registrar a una mentora.")
    elif es_becada and not s.get("becas_db_ok", False):
        s.f_msg = ("error", "No se puede registrar una becada porque la tabla de becas no está disponible. Ejecuta la migración indicada en el README y vuelve a iniciar sesión.")
    elif es_becada and not motivo_beca:
        s.f_msg = ("error", "Indica el motivo de asignación de la beca.")
    elif es_becada and termino_beca <= inicio_beca:
        s.f_msg = ("error", "El término de la beca debe ser posterior al inicio.")
    else:
        try:
            if correo_ya_registrado_en_db(correo):
                s.f_msg = ("error", "Ese correo ya está registrado en Supabase.")
                return
        except Exception as exc:
            s.f_msg = (
                "error",
                f"No se pudo verificar el correo en Supabase; no se guardó el registro: {exc}",
            )
            return

        estado = SIGUIENTE_PASO[s.f_rol][0]
        
        # 1. Intentar guardar en Supabase primero
        participante_db = guardar_participante_en_db(
            nombre, correo, s.f_tel.strip(), s.f_pais, s.f_rol, estado, s.f_desc.strip()
        )
        if participante_db:
            url_carta_compromiso = None
            if carta is not None:
                try:
                    url_carta_compromiso = guardar_carta_participante(
                        participante_db["id"], carta, nombre_participante=nombre
                    )
                except Exception as exc:
                    st.warning(f"La participante quedó registrada, pero no se pudo guardar su carta: {exc}")
            
            # 2. Si fue exitoso, actualizar también la sesión local para que se vea al instante
            nuevo_id = participante_db["id"]
            s.participantes.append(dict(
                id=nuevo_id, nombre=nombre, correo=correo, telefono=s.f_tel.strip(),
                pais=s.f_pais, rol=s.f_rol, descripcion=s.f_desc.strip(), estado=estado,
                carta_nombre=carta.name if carta else None, carta=carta.getvalue() if carta else None,
                creado_en=participante_db.get("created_at") or participante_db.get("creado_en") or ahora().isoformat(),
                url_carta_compromiso=url_carta_compromiso))
            
            if es_becada:
                try:
                    asignar_beca(nuevo_id, motivo_beca, inicio_beca, termino_beca)
                except Exception as exc:
                    s.f_msg = (
                        "error",
                        f"{nombre} quedó registrada, pero no se pudo guardar su beca en Supabase: {exc}. "
                        "No vuelvas a registrar a la participante; asigna la beca desde Gestión de becas.",
                    )
                else:
                    s.f_msg = (
                        "ok",
                        f"{nombre} quedó registrada como becada con vigencia "
                        f"{fecha_corta(inicio_beca)} – {fecha_corta(termino_beca)}.",
                    )
            else:
                s.f_msg = ("ok", f"{nombre} quedó registrada como {s.f_rol.lower()} · siguiente paso: {estado.lower()}.")
            registrar_log(
                "Registro de participante",
                f"Se agregó a {nombre} ({s.f_pais}) como {s.f_rol}.",
                carta.name if carta else None,
                carta.getvalue() if carta else None,
                url_comprobante=url_carta_compromiso,
            )
            
            # Limpiar el formulario
            s.f_nombre = s.f_correo = s.f_tel = s.f_desc = ""
            s.f_rol = None
            s.f_beca_motivo = ""
            s.f_beca_inicio = hoy()
            s.f_beca_termino = sumar_meses(hoy(), 6)
            s.carta_n += 1
        else:
            s.f_msg = ("error", "No se pudo guardar en la base de datos. Intenta de nuevo.")
#Hasta aqui


def beca_actual(pid: int) -> dict | None:
    recs = [b for b in st.session_state.becas if b["participante_id"] == pid]
    return max(recs, key=lambda b: b["id"]) if recs else None


def estado_beca(b: dict, p: dict) -> str:
    return "Activa" if beca_vigente(p, b, hoy()) else "Inactiva"


def detalle_inactiva(b: dict) -> str:
    return "Revocada" if b["estado"] == "Revocada" else "Vigencia terminada"


def asignar_beca(pid: int, motivo: str, inicio: date, termino: date) -> None:
    s = st.session_state
    p = participante(pid)
    datos_previos = {"rol": p["rol"], "estado": p["estado"]}
    actualizado, error = actualizar_participante_en_db(
        pid, {"rol": "Becada", "estado": "Activa"}
    )
    if error or actualizado is None:
        detalle = error or "Supabase no devolvió los datos actualizados."
        raise RuntimeError(f"No se pudo asignar el rol de Becada: {detalle}")

    try:
        beca = guardar_beca_db(cliente_supabase(), pid, motivo, inicio, termino, hoy())
    except Exception as exc:
        _, error_reversion = actualizar_participante_en_db(pid, datos_previos)
        if error_reversion:
            raise RuntimeError(
                f"No se pudo guardar la beca ({exc}) y tampoco restaurar el rol anterior: "
                f"{error_reversion}"
            ) from exc
        raise

    s.becas.append(beca)
    p.update({"rol": "Becada", "estado": "Activa"})
    registrar_log("Asignación de beca", f"Se otorgó beca a {p['nombre']} por '{motivo}'.")


def revocar_beca(pid: int, motivo: str) -> None:
    s = st.session_state
    b = beca_actual(pid)
    if b is None:
        raise RuntimeError("No existe una asignación formal de beca para revocar.")
    p = participante(pid)
    estado_anterior = p["estado"]
    actualizado, error = actualizar_participante_en_db(
        pid, {"estado": "Beca revocada"}
    )
    if error or actualizado is None:
        detalle = error or "Supabase no devolvió los datos actualizados."
        raise RuntimeError(f"No se pudo actualizar el estado de la participante: {detalle}")

    try:
        revocada = revocar_beca_db(cliente_supabase(), b["id"], motivo, hoy())
    except Exception as exc:
        _, error_reversion = actualizar_participante_en_db(
            pid, {"estado": estado_anterior}
        )
        if error_reversion:
            raise RuntimeError(
                f"No se pudo revocar la beca ({exc}) y tampoco restaurar el estado anterior: "
                f"{error_reversion}"
            ) from exc
        raise

    s.becas = [revocada if registro["id"] == b["id"] else registro for registro in s.becas]
    p["estado"] = "Beca revocada"
    registrar_log("Revocación de beca", f"Se revocó la beca a {p['nombre']}. Motivo: {motivo}")


def marca(aid: int, pid: int) -> str:
    s = st.session_state
    k = (aid, pid)
    return "presente" if k in s.asistencias else "ausente" if k in s.ausencias else "sin marcar"

def ciclar_asistencia(aid: int, pid: int) -> None:
    """Círculo blanco → verde (presente) → rojo (ausente) → blanco."""
    s = st.session_state
    k = (aid, pid)
    
    if k in s.asistencias:
        # Presente → Ausente
        s.asistencias.discard(k)
        s.ausencias.add(k)
        guardar_asistencia_en_db(aid, pid, False)
    elif k in s.ausencias:
        # Ausente → Sin marcar (Blanco)
        s.ausencias.discard(k)
        borrar_asistencia_db(aid, pid)  # <-- CORRECCIÓN: Borramos de la DB en lugar de enviar None
    else:
        # Sin marcar → Presente
        s.asistencias.add(k)
        guardar_asistencia_en_db(aid, pid, True)
        

def resumen_asistencia(pid: int, acts: list[dict]) -> tuple[int, int, int | None]:
    """Retorna presentes, actividades elegibles y porcentaje de asistencia."""
    presentes = sum(marca(a["id"], pid) == "presente" for a in acts)
    tiene_marcas = any(marca(a["id"], pid) != "sin marcar" for a in acts)
    porcentaje = round(100 * presentes / len(acts)) if acts and tiene_marcas else None
    return presentes, len(acts), porcentaje


def pct_asistencia(pid: int, acts: list[dict]) -> int | None:
    return resumen_asistencia(pid, acts)[2]


def pct_actividades(acts: list[dict], participantes: list[dict]) -> int | None:
    pres = aus = 0
    for a in acts:
        for p in participantes:
            m = marca(a["id"], p["id"])
            pres += m == "presente"
            aus += m == "ausente"
    return round(100 * pres / (pres + aus)) if pres + aus else None


def asistencia_promedio(actividades: list[dict] | None = None) -> int:
    s = st.session_state
    actividades = s.actividades if actividades is None else actividades
    vals = []
    for p in s.participantes:
        if estado_participante(p["estado"], estado_pago(p)) != "Activa":
            continue
        actividades_participante = actividades_desde_ingreso(
            p,
            actividades,
            fecha_ingreso_alternativa=s.membresias.get(p["id"], {}).get("inicio"),
        )
        pct = pct_asistencia(p["id"], actividades_participante)
        if pct is not None:
            vals.append(pct)
    return round(sum(vals) / len(vals)) if vals else 0


def filas_excel_asistencia(acts: list[dict]) -> list[list]:
    filas = []
    s = st.session_state
    for a in sorted(acts, key=lambda x: x["fecha"]):
        for p in s.participantes:
            m = marca(a["id"], p["id"])
            if m != "sin marcar" or estado_participante(p["estado"], estado_pago(p)) == "Activa":
                filas.append([
                    a["fecha"],
                    periodo_de_actividad(a),
                    a["tipo"],
                    a["nombre"],
                    a["modalidad"],
                    p["nombre"],
                    p["rol"],
                    {"presente": "Presente", "ausente": "Ausente", "sin marcar": "Sin marcar"}[m],
                ])
        filas.extend(
            filas_asistencia_archivada(
                a,
                periodo_de_actividad(a),
                s.get("asistencias_archivadas", []),
            )
        )
    return filas


def excel_asistencia(acts: list[dict]) -> bytes:
    return crear_excel_asistencia(filas_excel_asistencia(acts))


# ───────────────────────────────── DIÁLOGOS ──────────────────────────────────
@st.dialog("Registrar pago", width="large")
def dialogo_pago() -> None:
    elegibles = [p for p in st.session_state.participantes if estado_pago(p) != "Becado (exento)"]
    if not elegibles:
        st.info("No hay participantes disponibles para registrar un pago.")
        return
    prioridad_estado = {"Pendiente": 0, "Por vencer": 1, "Vencido": 2, "Pagado": 3}

    def clave_orden(p: dict) -> tuple:
        creado_en = p.get("creado_en")
        try:
            timestamp = datetime.fromisoformat(str(creado_en).replace("Z", "+00:00")).timestamp()
        except (TypeError, ValueError, OverflowError):
            # Algunas instalaciones de Participantes no tienen created_at;
            # el ID autoincremental sirve como respaldo para reconocer altas recientes.
            try:
                timestamp = float(p["id"])
            except (TypeError, ValueError, OverflowError):
                timestamp = 0
        return (
            prioridad_estado.get(estado_pago(p), 4),
            -timestamp,
            p["nombre"].strip().casefold(),
        )

    elegibles.sort(key=clave_orden)
    opciones = {f"{p['nombre']} · {p['rol']}": p["id"] for p in elegibles}
    sel = st.selectbox("Participante", list(opciones))
    c1, c2 = st.columns(2)
    monto = c1.number_input("Monto ($)", min_value=1, step=1000, value=PRECIO_DEMO, format="%d")
    metodo = c2.selectbox("Método de pago", ["Transferencia", "PayPal", "Voucher"])
    c3, c4 = st.columns(2)
    fecha = c3.date_input("Fecha de pago", value=hoy(), format="DD/MM/YYYY")
    meses = c4.selectbox("Duración de la membresía (meses)", [1, 3, 6, 12], index=2)
    obligatorio = metodo == "Transferencia"
    archivo = st.file_uploader(
        "Comprobante de pago" if obligatorio else "Comprobante de pago (opcional)",
        type=["png", "jpg", "jpeg", "pdf"],
        help="Para transferencias bancarias es obligatorio adjuntar el comprobante.",
    )
    if st.button("Guardar pago", key="btn_guardar_pago"):
        if obligatorio and archivo is None:
            st.error("Adjunta el comprobante de la transferencia para continuar.")
        else:
            try:
                registrar_pago(opciones[sel], int(monto), metodo, fecha, int(meses), archivo)
            except Exception as exc:
                st.error(f"No se pudo registrar el pago en Supabase: {exc}")
            else:
                st.session_state.pagos_db_ok = True
                st.session_state.pagos_db_error = None
                st.session_state.flash = f"Pago registrado para {sel.split(' · ')[0]}."
                st.rerun()


@st.dialog("Registrar donación", width="large")
def dialogo_donacion() -> None:
    donante = st.text_input("Nombre del donante / institución", placeholder="Ej. Fundación Amigos")
    c1, c2 = st.columns(2)
    monto = c1.number_input("Monto donado ($)", min_value=0, step=5000, value=50000)
    fecha = c2.date_input("Fecha de donación", value=hoy(), format="DD/MM/YYYY")
    archivo = st.file_uploader("Comprobante de donación (opcional)", type=["png", "jpg", "jpeg", "pdf"])
    if st.button("Guardar donación", key="btn_guardar_donacion"):
        if not donante.strip():
            st.error("Indica el nombre del donante.")
        elif monto <= 0:
            st.error("El monto debe ser mayor que 0.")
        else:
            try:
                registrar_donacion(donante.strip(), int(monto), fecha, archivo)
            except Exception as exc:
                st.error(f"No se pudo guardar la donación en Supabase: {exc}")
            else:
                st.session_state.flash = f"Donación registrada de {donante}."
                st.rerun()


def mostrar_archivo(nombre: str, datos: bytes, etiqueta: str) -> None:
    if nombre.lower().endswith(("png", "jpg", "jpeg")):
        st.image(datos)
    else:
        st.download_button(etiqueta, datos, file_name=nombre)


def guardar_carta_participante(pid: int, archivo, nombre_participante: str | None = None) -> str:
    """Sube una carta al bucket privado, guarda su ruta y registra la acción."""
    if archivo is None:
        raise ValueError("Selecciona un archivo.")
    nombre = PurePosixPath(str(archivo.name).replace("\\", "/")).name
    extension = PurePosixPath(nombre).suffix.lower()
    if extension.lstrip(".") not in CARTA_TIPOS:
        raise ValueError("El tipo de archivo de la carta no está permitido.")
    nombre_seguro = re.sub(r"[^A-Za-z0-9_.-]+", "-", nombre).strip("-.") or "carta"
    ruta = f"cartas/{pid}/{uuid.uuid4().hex}_{nombre_seguro}"
    almacenamiento = cliente_supabase().storage.from_(SUPABASE_LETTERS_BUCKET)
    almacenamiento.upload(
        ruta,
        archivo.getvalue(),
        file_options={"content-type": archivo.type or mimetypes.guess_type(nombre)[0] or "application/octet-stream",
                      "upsert": "false"},
    )
    p = next((x for x in st.session_state.participantes if x["id"] == pid), None)
    ruta_anterior = (
        p.get("url_carta_compromiso")
        if p and pid not in st.session_state.get("cartas_inaccesibles", set())
        else None
    )
    try:
        respuesta = cliente_supabase().table("Participantes").update(
            {"url_carta_compromiso": ruta}
        ).eq("id", pid).select("id").execute()
        if not respuesta.data:
            raise RuntimeError("Supabase no confirmó la actualización de la participante.")
    except Exception:
        try:
            almacenamiento.remove([ruta])
        except Exception:
            pass
        raise

    if p is not None:
        p["url_carta_compromiso"] = ruta
        p["carta_nombre"] = nombre
        p["carta"] = archivo.getvalue()
    st.session_state.setdefault("cartas_inaccesibles", set()).discard(pid)
    nombre_participante = p["nombre"] if p else (nombre_participante or f"participante {pid}")
    accion_carta = "Reemplazo de Carta de Compromiso" if ruta_anterior else "Subida de Carta de Compromiso"
    detalle_carta = (
        f"Se reemplazó la carta de compromiso para {nombre_participante}."
        if ruta_anterior
        else f"Se adjuntó carta de compromiso para {nombre_participante}."
    )
    usuario_email = st.session_state.get("usuario_email")
    if not usuario_email:
        try:
            usuario_email = getattr(cliente_supabase().auth.get_user().user, "email", None)
        except Exception:
            usuario_email = None
    try:
        cliente_supabase().table("historial_acciones").insert({
            "usuario_responsable": usuario_email or "sistema@desconocido.com",
            "tipo_accion": accion_carta,
            "detalle": detalle_carta,
            "url_comprobante": ruta,
        }).execute()
    except Exception as exc:
        st.warning(f"La carta se guardó, pero no se pudo registrar en historial_acciones: {exc}")
    invalidar_cache_historial()
    if ruta_anterior and str(ruta_anterior).startswith(f"cartas/{pid}/"):
        try:
            almacenamiento.remove([ruta_anterior])
        except Exception as exc:
            st.warning(f"La carta nueva quedó guardada, pero no se pudo borrar el archivo anterior: {exc}")
    return ruta


def tiene_carta_para_ver(p: dict) -> bool:
    pid = p["id"]
    ruta = p.get("url_carta_compromiso")
    return bool(ruta and pid not in st.session_state.get("cartas_inaccesibles", set()))


def verificar_cartas_participantes(participantes: list[dict]) -> list[str]:
    s = st.session_state
    verificadas = s.setdefault("_cartas_verificadas", set())
    inaccesibles = s.setdefault("cartas_inaccesibles", set())
    pendientes = [
        p for p in participantes
        if p.get("url_carta_compromiso")
        and (p["id"], p["url_carta_compromiso"]) not in verificadas
    ]
    if not pendientes:
        return []

    try:
        almacenamiento = cliente_supabase().storage.from_(SUPABASE_LETTERS_BUCKET)
    except Exception as exc:
        return [f"No se pudo acceder al almacenamiento de cartas ({exc})"]

    def limpiar_ruta(pid: int, ruta: str) -> None:
        respuesta = (
            cliente_supabase()
            .table("Participantes")
            .update({"url_carta_compromiso": None})
            .eq("id", pid)
            .eq("url_carta_compromiso", ruta)
            .select("id")
            .execute()
        )
        if not respuesta.data:
            raise RuntimeError("Supabase no confirmó la limpieza de la ruta de la carta.")

    return verificar_cartas_estado(
        pendientes,
        verificadas,
        inaccesibles,
        almacenamiento,
        limpiar_ruta,
    )


@st.dialog("Comprobante de pago")
def dialogo_ver(pid: int) -> None:
    c = ultimo_comprobante(pid)
    if not c:
        st.info("Esta participante no tiene comprobante cargado.")
        return
    st.caption(f"{participante(pid)['nombre']} · {fecha_txt(c['fecha'])} · {plata(c['monto'])} · {c['metodo']}")
    try:
        contenido = descargar_comprobante(cliente_supabase(), SUPABASE_PAYMENTS_BUCKET, c["comprobante_url"])
    except Exception as exc:
        st.error(f"No se pudo descargar el comprobante desde Storage: {exc}")
        return
    mostrar_archivo(c["comprobante_nombre"], contenido, "Descargar comprobante")


@st.dialog("Historial financiero", width="large")
def dialogo_historial_fin() -> None:
    tabs = st.tabs(["Membresías", "Donaciones"])
    with tabs[0]:
        hist = sorted(
            st.session_state.pagos,
            key=lambda x: (x["fecha"], str(x.get("creado_en") or ""), str(x["id"])),
            reverse=True,
        )
        html(tabla_html(["Fecha", "Participante", "Monto", "Método", "Comprobante"],
                        [[fecha_txt(x["fecha"]), escape(nombre_participante_pago(x)), plata(x["monto"]),
                          escape(x["metodo"]), "Sí" if x["comprobante_url"] else "—"] for x in hist]))
    with tabs[1]:
        dones = sorted(st.session_state.donaciones, key=lambda x: x["fecha"], reverse=True)
        html(tabla_html(["Fecha", "Donante", "Monto", "Comprobante"],
                        [[fecha_txt(x["fecha"]), escape(x["donante"]), plata(x["monto"]),
                          "Sí" if x["comprobante_url"] else "—"]
                         for x in dones]))


@st.dialog("Carta de compromiso")
def dialogo_ver_carta(pid: int) -> None:
    p = participante(pid)
    st.caption(f"{p['nombre']} · {p.get('carta_nombre') or 'Carta de compromiso'}")
    ruta = p.get("url_carta_compromiso")
    try:
        if ruta:
            contenido = descargar_comprobante(cliente_supabase(), SUPABASE_LETTERS_BUCKET, ruta)
            nombre = p.get("carta_nombre") or str(ruta).rsplit("/", 1)[-1]
        else:
            contenido, nombre = p["carta"], p["carta_nombre"]
        mostrar_archivo(nombre, contenido, "Descargar carta")
    except Exception as exc:
        if ruta and es_carta_no_encontrada(exc):
            try:
                respuesta = (
                    cliente_supabase()
                    .table("Participantes")
                    .update({"url_carta_compromiso": None})
                    .eq("id", pid)
                    .eq("url_carta_compromiso", ruta)
                    .select("id")
                    .execute()
                )
                if not respuesta.data:
                    raise RuntimeError(
                        "Supabase no confirmó la limpieza de la ruta de la carta."
                    )
            except Exception as error_actualizacion:
                st.error(
                    f"No se encontró el archivo de {p['nombre']}, pero no se pudo "
                    f"actualizar su registro en Supabase: {error_actualizacion}"
                )
                return

            p["url_carta_compromiso"] = None
            p["carta_nombre"] = None
            p["carta"] = None
            st.session_state.setdefault("cartas_inaccesibles", set()).discard(pid)
            st.session_state["flash"] = (
                f"No se encontró la carta de {p['nombre']}. Ahora puedes subirla nuevamente."
            )
            st.rerun()

        st.error(
            f"No se pudo abrir la carta de {p['nombre']}. No se modificó su registro; "
            f"puedes volver a intentar. Detalle: {exc}"
        )


@st.dialog("Subir carta de compromiso")
def dialogo_subir_carta(pid: int) -> None:
    st.caption(participante(pid)["nombre"])
    archivo = st.file_uploader("Imagen o documento", type=CARTA_TIPOS, key=f"carta_dlg_{pid}")
    if st.button("Guardar carta", key=f"btn_carta_{pid}"):
        try:
            guardar_carta_participante(pid, archivo)
        except Exception as exc:
            st.error(f"No se pudo guardar la carta de compromiso: {exc}")
        else:
            st.session_state.flash = f"Carta de compromiso guardada para {participante(pid)['nombre']}."
            st.rerun()


@st.dialog("Nueva actividad", width="large")
def dialogo_actividad() -> None:
    """Diálogo para crear nueva actividad con persistencia en Supabase."""
    token = st.session_state.get("_nueva_actividad_form_token", 0)
    c1, c2 = st.columns(2)
    tipo = c1.selectbox("Tipo de actividad", TIPOS_ACTIVIDAD)
    modalidad = c2.selectbox("Modalidad", MODALIDADES)
    nombre = st.text_input("Nombre de la actividad (opcional)", 
                          placeholder="Ej. Marca personal")
    clave_fecha = f"nueva_actividad_fecha_{token}"
    fecha = st.date_input(
        "Fecha",
        value=hoy(),
        format="DD/MM/YYYY",
        key=clave_fecha,
    )
    descripcion = st.text_area("Descripción (opcional)", 
                              placeholder="Detalles adicionales...",
                              height=80)
    
    if st.button("Crear actividad", key="btn_crear_actividad"):
        if crear_actividad(tipo, nombre.strip(), fecha, modalidad, descripcion.strip(), str(fecha.year)):
            st.session_state["_nueva_actividad_form_token"] = token + 1
            st.session_state.flash = f"Actividad creada para el {fecha_txt(fecha)}."
            st.rerun()
        else:
            st.error("No se pudo crear la actividad. Intenta de nuevo.")


@st.dialog("Editar actividad", width="large")
def dialogo_editar_actividad() -> None:
    actividades = sorted(
        st.session_state.actividades,
        key=lambda actividad: (actividad["fecha"], actividad["id"]),
        reverse=True,
    )
    if not actividades:
        st.info("No hay actividades para editar.")
        return

    por_id = {actividad["id"]: actividad for actividad in actividades}
    actividad_id = st.selectbox(
        "Actividad",
        list(por_id),
        format_func=lambda aid: (
            f"{fecha_txt(por_id[aid]['fecha'])} · {por_id[aid]['nombre']} · "
            f"{periodo_de_actividad(por_id[aid])}"
        ),
        key="editar_periodo_actividad_id",
    )
    actividad = por_id[actividad_id]
    token = st.session_state.get("_editar_periodo_token", 0)
    c1, c2 = st.columns(2)
    tipo = c1.selectbox(
        "Tipo de actividad",
        TIPOS_ACTIVIDAD,
        index=TIPOS_ACTIVIDAD.index(actividad["tipo"]) if actividad["tipo"] in TIPOS_ACTIVIDAD else 0,
        key=f"editar_actividad_tipo_{actividad_id}_{token}",
    )
    modalidad = c2.selectbox(
        "Modalidad",
        MODALIDADES,
        index=MODALIDADES.index(actividad["modalidad"]) if actividad["modalidad"] in MODALIDADES else 0,
        key=f"editar_actividad_modalidad_{actividad_id}_{token}",
    )
    nombre = st.text_input(
        "Nombre de la actividad",
        value=actividad["nombre"],
        key=f"editar_actividad_nombre_{actividad_id}_{token}",
    ).strip()
    fecha = st.date_input(
        "Fecha",
        value=actividad["fecha"],
        format="DD/MM/YYYY",
        key=f"editar_actividad_fecha_{actividad_id}_{token}",
    )
    descripcion = st.text_area(
        "Descripción (opcional)",
        value=actividad.get("descripcion", ""),
        key=f"editar_actividad_descripcion_{actividad_id}_{token}",
        height=80,
    ).strip()

    if st.button("Guardar cambios", key="btn_guardar_actividad"):
        if not nombre:
            st.error("Ingresa un nombre para la actividad.")
        else:
            periodo_nuevo = str(fecha.year)
            try:
                actualizar_actividad_en_db(
                    actividad_id,
                    {
                        "nombre": nombre,
                        "tipo": tipo,
                        "modalidad": modalidad,
                        "fecha": fecha.isoformat(),
                        "periodo": periodo_nuevo,
                        "descripcion": descripcion,
                    },
                )
            except Exception as exc:
                st.error(f"No se pudo actualizar la actividad en Supabase: {exc}")
            else:
                actividad.update({
                    "nombre": nombre,
                    "tipo": tipo,
                    "modalidad": modalidad,
                    "fecha": fecha,
                    "periodo": periodo_nuevo,
                    "descripcion": descripcion,
                })
                st.session_state["_asis_periodo_solicitado"] = periodo_nuevo
                st.session_state["_editar_periodo_token"] = token + 1
                registrar_log(
                    "Actualización de actividad",
                    f"Se actualizaron los datos de '{nombre}' (fecha {fecha_txt(fecha)}, período {periodo_nuevo}).",
                )
                st.session_state.flash = f"Actividad '{nombre}' actualizada."
                st.rerun()



@st.dialog("Eliminar actividad", width="large")
def dialogo_eliminar_actividad(actividades: list[dict]) -> None:
    if not actividades:
        st.info("No hay actividades en este período para eliminar.")
        return

    actividades = sorted(actividades, key=lambda act: (act["fecha"], act["id"]), reverse=True)
    por_id = {act["id"]: act for act in actividades}
    actividad_id = st.selectbox(
        "Actividad del período seleccionado",
        list(por_id),
        format_func=lambda aid: f"{fecha_txt(por_id[aid]['fecha'])} · {por_id[aid]['nombre']}",
        key="eliminar_actividad_id",
    )
    actividad = por_id[actividad_id]
    st.warning(
        f"Se eliminará «{actividad['nombre']}» y todas sus marcas de asistencia. "
        "Esta acción no se puede deshacer."
    )
    confirmar = st.checkbox(
        "Confirmo que deseo eliminar esta actividad y sus asistencias.",
        key=f"confirmar_eliminar_actividad_{actividad_id}",
    )
    if st.button(
        "Eliminar actividad definitivamente",
        key=f"btn_eliminar_actividad_{actividad_id}",
        disabled=not confirmar,
    ):
        try:
            eliminar_actividad_en_db(actividad_id)
        except Exception as exc:
            st.error(f"No se pudo eliminar la actividad: {exc}")
        else:
            st.session_state.actividades = [
                act for act in st.session_state.actividades if act["id"] != actividad_id
            ]
            st.session_state.asistencias = {
                marca for marca in st.session_state.asistencias if marca[0] != actividad_id
            }
            st.session_state.ausencias = {
                marca for marca in st.session_state.ausencias if marca[0] != actividad_id
            }
            st.session_state.pop("_asis_periodo_solicitado", None)
            registrar_log(
                "Eliminación de actividad",
                f"Se eliminó '{actividad['nombre']}' ({fecha_txt(actividad['fecha'])}, período {periodo_de_actividad(actividad)}) y sus marcas de asistencia.",
            )
            invalidar_cache_historial()
            st.session_state.flash = f"Actividad '{actividad['nombre']}' eliminada."
            st.rerun()


@st.dialog("Revocar beca")
def dialogo_revocar(pid: int) -> None:
    st.caption(participante(pid)["nombre"])
    motivo = st.text_input("Motivo de la revocación", placeholder="Ej. No cumple la asistencia mínima")
    if st.button("Revocar beca", key=f"btn_revocar_{pid}"):
        if not motivo.strip():
            st.error("Indica el motivo para dejar registro.")
        else:
            try:
                revocar_beca(pid, motivo.strip())
            except Exception as exc:
                st.error(f"No se pudo revocar la beca en Supabase: {exc}")
            else:
                st.session_state.flash = f"Beca revocada a {participante(pid)['nombre']}."
                st.rerun()


@st.dialog("Eliminar participante")
def dialogo_eliminar_participante(pid: int) -> None:
    p = participante(pid)
    st.warning(
        f"Se eliminará permanentemente a {p['nombre']} y sus becas. "
        "Sus marcas de asistencia y pagos históricos se conservarán como registros históricos."
    )
    st.caption(
        "La participante ya no aparecerá en la lista. Para incorporarla nuevamente, "
        "deberá registrarse otra vez."
    )
    if st.button("Eliminar definitivamente", key=f"btn_confirmar_eliminar_part_{pid}"):
        try:
            advertencia = eliminar_participante(pid)
        except Exception as exc:
            detalle = str(exc)
            st.error(f"No se pudo eliminar a la participante: {detalle}")
            if "PGRST202" in detalle or "schema cache" in detalle.casefold():
                st.info(
                    "Supabase aún no reconoce la función necesaria para conservar las "
                    "asistencias. Ejecuta en el SQL Editor la migración "
                    "`supabase/migrations/20261211000000_conservar_asistencia_al_eliminar_participante.sql` "
                    "y vuelve a intentar."
                )
            elif "23503" in detalle or "foreign key constraint" in detalle.casefold():
                st.info(
                    "Hay una relación de la base de datos que bloquea la eliminación. "
                    "Ejecuta en Supabase la migración "
                    "`supabase/migrations/20261211000000_conservar_asistencia_al_eliminar_participante.sql`."
                )
            else:
                st.info(
                    "Verifica que se haya aplicado en Supabase la migración "
                    "`supabase/migrations/20261211000000_conservar_asistencia_al_eliminar_participante.sql`."
                )
        else:
            mensaje = (
                f"{p['nombre']} fue eliminada. Sus pagos y asistencias históricas "
                "se conservaron."
            )
            if advertencia:
                mensaje = f"{mensaje} {advertencia}"
            st.session_state.flash = mensaje
            st.rerun()


@st.dialog("Renovar beca")
def dialogo_renovar(pid: int) -> None:
    st.caption(participante(pid)["nombre"])
    c1, c2 = st.columns(2)
    inicio = c1.date_input("Nuevo inicio", value=hoy(), format="DD/MM/YYYY")
    termino = c2.date_input("Nuevo término", value=sumar_meses(hoy(), 6), format="DD/MM/YYYY")
    if st.button("Renovar beca", key=f"btn_renovar_{pid}"):
        if termino <= inicio:
            st.error("El término debe ser posterior al inicio.")
        else:
            try:
                asignar_beca(pid, "Renovación de beca", inicio, termino)
            except Exception as exc:
                st.error(f"No se pudo renovar la beca en Supabase: {exc}")
            else:
                st.session_state.flash = f"Beca renovada a {participante(pid)['nombre']}."
                st.rerun()


# ─────────────────────────────────── PÁGINAS ─────────────────────────────────
def pagina_panel() -> None:
    h = hoy()
    s = st.session_state
    P, filas = s.participantes, filas_pagos()
    activas = sum(estado_participante(p["estado"], estado_pago(p)) == "Activa" for p in P)
    alerta = [
        f for f in filas
        if f["vence"] and f["estado"] != "Becado (exento)"
        and not f["periodo_beca"]
        and 0 <= (f["vence"] - h).days <= DIAS_ALERTA
    ]
    vencidas = [
        f for f in filas
        if f["estado"] == "Vencido" and not f["periodo_beca"]
    ]
    por_vencer_total = len(alerta)
    ultimas = [(p, beca_actual(p["id"])) for p in P]
    becas_act = sum(beca_vigente(p, b, h) for p, b in ultimas)
    becas_rev = sum(bool(b and b["estado"] == "Revocada") for _, b in ultimas)
    k = (h.year, h.month)
    ing_mes, don_mes = total_mes(s.pagos, k), total_mes(s.donaciones, k)
    periodo_asistencia, actividades_periodo = actividades_del_periodo_seleccionado()
    periodo_asistencia_txt = (
        f"período {periodo_asistencia}" if periodo_asistencia != "Todos" else "todos los períodos"
    )

    nombre_usuario = st.session_state.get("usuario_nombre", NOMBRE_USUARIA)
    hero("Panel general", f"¡Hola, {nombre_usuario}!", "Resumen de participantes, membresías e ingresos de la fundación.",
         [("Participantes activas", activas), ("Por vencer", por_vencer_total), ("Vencidas", len(vencidas))])
    if not s.pagos_db_ok:
        st.warning(
            f"No se pudieron cargar los pagos desde Supabase: {s.pagos_db_error}. "
            "Los ingresos y las vigencias pueden aparecer incompletos."
        )
        if st.button("Reintentar carga de pagos", key="btn_reintentar_pagos_panel"):
            try:
                s.pagos = cargar_pagos_db(cliente_supabase())
                s.membresias = crear_membresias(s.pagos)
            except Exception as exc:
                s.pagos_db_error = str(exc)
                st.error(f"La conexión de pagos sigue fallando: {exc}")
            else:
                s.pagos_db_ok, s.pagos_db_error = True, None
                st.rerun()
    if not s.donaciones_db_ok:
        st.warning(f"No se pudieron cargar las donaciones de Supabase: {s.donaciones_db_error}")
        if st.button("Reintentar carga de donaciones", key="btn_reintentar_donaciones"):
            try:
                s.donaciones = cargar_donaciones_db(cliente_supabase())
            except Exception as exc:
                s.donaciones_db_error = str(exc)
                st.error(f"La conexión de donaciones sigue fallando: {exc}")
            else:
                s.donaciones_db_ok, s.donaciones_db_error = True, None
                st.rerun()

    ingresos_mes = plata(ing_mes + don_mes) if s.pagos_db_ok else "No disponible"
    detalle_ingresos = (
        f"Membresías {plata(ing_mes)} · Donac. {plata(don_mes)}"
        if s.pagos_db_ok
        else "No se pudieron cargar los pagos"
    )
    metricas = [
        ("users", "Participantes activas", str(activas), "De las participantes registradas"),
        ("clock", f"Por vencer ({DIAS_ALERTA} días)", str(por_vencer_total),
         "Membresías próximas a vencer"),
        ("check", f"Asistencia · {periodo_asistencia}", f"{asistencia_promedio(actividades_periodo)}%",
         f"sobre actividades desde el ingreso; {periodo_asistencia_txt}"),
        ("award", "Becas activas", str(becas_act), f"{becas_rev} revocadas"),
        ("trend", "Ingresos del mes", ingresos_mes, detalle_ingresos),
    ]
    for col, m in zip(st.columns(5), metricas):
        celda(col, mc(*m))

    izq, der = st.columns([1.6, 1])
    with izq, st.container(key="card_ingresos"):
        meses = ultimos_meses(6)
        html('<div class="sub">Ingresos de los últimos 6 meses</div><div class="muted">Membresías y donaciones en pesos chilenos (CLP)</div>')
        html(grafico_barras([etiqueta_mes(m) for m in meses],
                            [("Membresías", [total_mes(s.pagos, m) for m in meses], C_GOLD2),
                             ("Donaciones", [total_mes(s.donaciones, m) for m in meses], C_INK)]))
    with der, st.container(key="card_por_vencer"):
        relevantes = [
            f for f in filas
            if f["vence"]
            and f["estado"] != "Becado (exento)"
            and not f["periodo_beca"]
            and vencimiento_en_alerta(f["vence"], h, DIAS_ALERTA)
        ]
        proximas = sorted(
            (f for f in relevantes if f["vence"] >= h),
            key=lambda f: f["vence"],
        )
        vencidas_lista = sorted(
            (f for f in relevantes if f["vence"] < h),
            key=lambda f: f["vence"],
            reverse=True,
        )
        prox = proximas + vencidas_lista
        html(
            f'<div class="sub">Membresías por vencer o vencidas ({len(prox)})</div>'
            f'<div class="muted">Próximos {DIAS_ALERTA} días y vencimientos pendientes</div>'
        )
        if not prox:
            st.caption("No hay membresías próximas ni vencidas.")
        for f in prox[:6]:
            d = (f["vence"] - h).days
            if d < 0:
                etiqueta, clase = "Vencida", "c-vencido"
            elif d == 0:
                etiqueta, clase = "Vence hoy", "c-dias-alerta"
            else:
                etiqueta, clase = f"{d} días", "c-dias-alerta" if d <= DIAS_ALERTA else ""
            html(f'<div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid #F3ECCF">'
                 f'<span style="font-size:14px">{escape(f["p"]["nombre"])}</span><span class="chip {clase}">{etiqueta}</span></div>')
        recordatorios_membresia = proximas + vencidas_lista
        if st.button(
            "Enviar recordatorio",
            key="btn_recordatorio",
            width="stretch",
            disabled=not recordatorios_membresia,
        ):
            enviados = 0
            errores = []
            for registro in recordatorios_membresia:
                participante = registro["p"]
                nombre = participante.get("nombre", "participante")
                correo = str(participante.get("correo") or "").strip()
                dias = (registro["vence"] - h).days
                if not email_valido(correo):
                    errores.append(f"{nombre}: correo ausente o inválido")
                    continue
                if dias < 0:
                    ok, detalle = enviar_correos.enviar_recordatorio_membresia_vencida(
                        correo,
                        configuracion=configuracion,
                        nombre=nombre,
                        fecha_vencimiento=registro["vence"],
                    )
                else:
                    ok, detalle = enviar_correos.enviar_recordatorio_membresia(
                        nombre, correo, dias, configuracion=configuracion
                    )
                if ok:
                    enviados += 1
                else:
                    errores.append(f"{nombre}: {detalle}")
                    # La autenticación no cambia entre destinatarias; detener evita
                    # repetir el mismo error y llenar el panel con avisos duplicados.
                    if "HTTP 401" in detalle:
                        break
            if enviados:
                st.success(f"Se enviaron {enviados} recordatorio(s) por correo.")
            if errores:
                st.warning("No se enviaron estos recordatorios: " + "; ".join(errores))
            if not enviados and not errores:
                st.info("No hay participantes con correo válido para notificar.")
    with der, st.container(key="card_becas_por_terminar"):
        becas_relevantes = []
        for p in P:
            if p.get("rol") != "Becada":
                continue
            beca = beca_actual(p["id"])
            if not beca_en_alerta_o_vencida(beca, h, DIAS_ALERTA):
                continue
            dias_restantes = (beca["termino"] - h).days
            becas_relevantes.append((p, beca, dias_restantes))
        becas_por_terminar = sorted(
            (registro for registro in becas_relevantes if registro[2] >= 0),
            key=lambda registro: (
                registro[2],
                registro[0]["nombre"].casefold(),
            ),
        ) + sorted(
            (registro for registro in becas_relevantes if registro[2] < 0),
            key=lambda registro: (
                registro[2],
                registro[0]["nombre"].casefold(),
            ),
            reverse=True,
        )
        becas_vencidas_para_correo = [
            registro
            for registro in becas_relevantes
            if registro[2] < 0
            and registro[1]["estado"] == "Activa"
            and registro[0]["id"] not in s.membresias
        ]

        html(
            f'<div class="sub">Becas próximas, vencidas o revocadas ({len(becas_por_terminar)})</div>'
            f'<div class="muted">Plazos próximos {DIAS_ALERTA} días, vencidas o revocadas</div>'
        )
        if not becas_por_terminar:
            st.caption("No hay becas próximas a terminar ni vencidas.")
        for p, beca, dias in becas_por_terminar[:6]:
            if beca["estado"] == "Revocada":
                if dias < 0:
                    etiqueta = "Revocada"
                else:
                    unidad = "día" if dias == 1 else "días"
                    etiqueta = f"Revocada · vence en {dias} {unidad}"
                clase = "c-inact"
            elif dias < 0:
                etiqueta, clase = "Vencida", "c-vencido"
            elif dias == 0:
                etiqueta = "Termina hoy"
                clase = "c-dias-alerta"
            elif dias == 1:
                etiqueta = "1 día"
                clase = "c-dias-alerta"
            else:
                etiqueta = f"{dias} días"
                clase = "c-dias-alerta"
            html(
                '<div style="display:flex;justify-content:space-between;align-items:center;'
                'padding:6px 0;border-bottom:1px solid #F3ECCF">'
                f'<span style="font-size:14px">{escape(p["nombre"])}</span>'
                f'<span class="chip {clase}">{etiqueta}</span></div>'
            )
        if st.button(
            "Enviar aviso de becas vencidas",
            key="btn_notificacion_becas",
            width="stretch",
            disabled=not becas_vencidas_para_correo,
        ):
            enviados = 0
            errores = []
            for participante, beca, _ in becas_vencidas_para_correo:
                nombre = participante.get("nombre", "participante")
                correo = str(participante.get("correo") or "").strip()
                if not email_valido(correo):
                    errores.append(f"{nombre}: correo ausente o inválido")
                    continue
                ok, detalle = enviar_correos.enviar_recordatorio_beca_vencida(
                    correo,
                    configuracion=configuracion,
                    nombre=nombre,
                    fecha_vencimiento=beca["termino"],
                )
                if ok:
                    enviados += 1
                else:
                    errores.append(f"{nombre}: {detalle}")
                    if "HTTP 401" in detalle:
                        break
            if enviados:
                st.success(f"Se enviaron {enviados} aviso(s) de beca vencida por correo.")
            if errores:
                st.warning("No se enviaron estos avisos: " + "; ".join(errores))
            if not enviados and not errores:
                st.info("No hay becas vencidas con un correo válido para notificar.")

def pagina_registro() -> None:
    s = st.session_state
    P = s.participantes
    hero("Gestión", "Registro de participantes", "Alta de mentoras, emprendedoras, becadas y redes de apoyo.",
         [("Registradas", len(P)), ("Mentoras", sum(p["rol"] == "Mentora" for p in P)),
          ("Cartas pendientes", sum(
              p["rol"] == "Mentora" and not p.get("url_carta_compromiso") for p in P
          ))])
    izq, der = st.columns([1.5, 1])
    with izq, st.container(key="card_form"):
        html('<div class="sub">Nueva participante</div>')
        c1, c2 = st.columns(2)
        c1.text_input("Nombre completo", placeholder="Ej. María Pérez", key="f_nombre")
        c2.text_input("Correo electrónico", placeholder="nombre@correo.com", key="f_correo")
        c1.text_input("Teléfono", placeholder="+56 9 0000 0000", key="f_tel")
        c2.selectbox("País", PAISES, key="f_pais")
        c1.selectbox("Rol", ROLES, index=None, placeholder="Elige un rol", key="f_rol")
        st.text_area("Descripción profesional", placeholder="Trayectoria y especialidad", height=100, key="f_desc")
        es_mentora = s.get("f_rol") == "Mentora"
        st.file_uploader(
            "Carta de compromiso (obligatoria para mentoras)" if es_mentora else "Carta de compromiso (opcional)",
            type=CARTA_TIPOS, key=f"f_carta_{s.carta_n}",
            help="Puedes subirla ahora o después desde la lista de participantes.")
        if s.get("f_rol") == "Becada":
            st.markdown("**Asignación de beca**")
            st.text_input("Motivo de la beca", placeholder="Describe el motivo", key="f_beca_motivo")
            c1, c2 = st.columns(2)
            c1.date_input("Inicio de vigencia", value=hoy(), format="DD/MM/YYYY", key="f_beca_inicio")
            c2.date_input(
                "Término de vigencia", value=sumar_meses(hoy(), 6),
                format="DD/MM/YYYY", key="f_beca_termino",
            )
            if not s.get("becas_db_ok", False):
                st.warning("Primero ejecuta la migración de Becas en Supabase; la aplicación no guardará una becada sin registrar su vigencia.")
        st.button("Guardar participante", key="btn_guardar_part", on_click=guardar_participante)
        msg = s.pop("f_msg", None)
        if msg:
            (st.success if msg[0] == "ok" else st.error)(msg[1])
    with der, st.container(key="card_clasif"):
        sel = s.get("f_rol")
        cajas = "".join(f'<div class="clasif {"sel" if r == sel else ""}"><span class="chip">{r}</span>'
                        f'<div>{SIGUIENTE_PASO[r][1]}</div></div>' for r in ROLES)
        html(f'<div class="sub" style="margin-bottom:8px">Clasificación y siguiente paso</div>{cajas}'
             '<div class="info">El sistema valida el correo: formato correcto y sin duplicados.</div>')

def pagina_participantes() -> None:
    s = st.session_state
    P = s.participantes
    if "_descripcion_participantes_sincronizada" not in s:
        try:
            sincronizar_descripciones_participantes()
        except Exception as exc:
            s["_descripcion_participantes_sincronizada"] = False
            s["_descripcion_participantes_error"] = str(exc)
        else:
            s["_descripcion_participantes_sincronizada"] = True
            s.pop("_descripcion_participantes_error", None)

    participantes_por_correo = {}
    for persona in P:
        correo = str(persona.get("correo") or "").strip().casefold()
        if correo:
            participantes_por_correo.setdefault(correo, []).append(persona)
    duplicados = {
        correo: personas
        for correo, personas in participantes_por_correo.items()
        if len(personas) > 1
    }

    h = hoy()
    filas = {fila["p"]["id"]: fila for fila in filas_pagos()}
    activas = sum(estado_participante(p["estado"], estado_pago(p)) == "Activa" for p in P)
    por_vencer = sum(
        fila["vence"] is not None
        and fila["estado"] != "Becado (exento)"
        and not fila["periodo_beca"]
        and 0 <= (fila["vence"] - h).days <= DIAS_ALERTA
        for fila in filas.values()
    )
    cartas_pendientes = sum(
        p["rol"] == "Mentora" and not p.get("url_carta_compromiso") for p in P
    )
    hero(
        "Participantes",
        "Gestión de Participantes Registradas",
        "Consulta y administra los datos ingresados desde Registro.",
        [
            ("Registradas", len(P)),
            ("Activas", activas),
            ("Participantes por vencer", por_vencer),
            ("Cartas de compromiso pendientes", cartas_pendientes),
        ],
    )
    if duplicados:
        st.warning(
            "Se encontraron registros con el mismo correo. Consolida cada grupo para "
            "conservar el registro con carta cuando exista y transferir pagos, becas y asistencias."
        )
        for correo, personas in duplicados.items():
            nombre = personas[0]["nombre"]
            if st.button(
                f"Consolidar duplicados de {nombre}",
                key=f"btn_consolidar_participantes_{personas[0]['id']}",
            ):
                try:
                    respuesta = cliente_supabase().rpc(
                        "consolidar_participantes_duplicadas_por_correo",
                        {"p_correo": correo},
                    ).execute()
                    resultado = (respuesta.data or [])[0]
                    id_canonico = int(resultado["canonical_id"])
                    ids_duplicados = {int(pid) for pid in resultado["merged_ids"]}
                    if not ids_duplicados:
                        raise RuntimeError("Supabase no encontró registros duplicados para consolidar.")
                except Exception as exc:
                    st.error(f"No se pudieron consolidar los registros: {exc}")
                    if "PGRST202" in str(exc) or "schema cache" in str(exc).casefold():
                        st.info(
                            "Ejecuta en Supabase la migración "
                            "`supabase/migrations/20261206021500_consolidar_participantes_duplicadas.sql` "
                            "y vuelve a intentar."
                        )
                else:
                    for pago in s.pagos:
                        if pago.get("participante_id") in ids_duplicados:
                            pago["participante_id"] = id_canonico
                    for beca in s.becas:
                        if beca.get("participante_id") in ids_duplicados:
                            beca["participante_id"] = id_canonico

                    marcas = {}
                    for aid, pid in s.ausencias:
                        marcas[(aid, id_canonico if pid in ids_duplicados else pid)] = False
                    for aid, pid in s.asistencias:
                        marcas[(aid, id_canonico if pid in ids_duplicados else pid)] = True
                    s.asistencias = {clave for clave, presente in marcas.items() if presente}
                    s.ausencias = {clave for clave, presente in marcas.items() if not presente}

                    participante_canonico = next(
                        persona for persona in personas if persona["id"] == id_canonico
                    )
                    s.participantes = [
                        participante_canonico if persona["id"] == id_canonico else persona
                        for persona in s.participantes
                        if persona["id"] not in ids_duplicados
                    ]
                    s.membresias = crear_membresias(s.pagos)
                    invalidar_cache_historial()
                    s.flash = (
                        f"Se consolidaron los registros de {nombre}; "
                        "pagos, becas y asistencias se conservaron."
                    )
                    st.rerun()

    if s.get("_becas_participantes_sync_error"):
        st.warning(
            "No se pudo sincronizar el rol o estado de algunas participantes con beca: "
            + " · ".join(s["_becas_participantes_sync_error"])
        )
        if st.button("Reintentar sincronización", key="btn_reintentar_roles_becadas"):
            s["_becas_participantes_sync_error"] = sincronizar_estado_participantes_beca()
            if not s["_becas_participantes_sync_error"]:
                s["flash"] = "Los estados de las becas y participantes están sincronizados."
            st.rerun()
    with st.container(key="lista_participantes"):
        html(f'<div class="sub">Listado de participantes ({len(P)})</div>')
        f1, f2, f3 = st.columns([1.5, 1, .8])
        q = f1.text_input("Buscar", placeholder="Buscar por nombre o correo", key="q_part", label_visibility="collapsed")
        rol_f = f2.selectbox("Rol", ["Todos los roles"] + ROLES, key="q_rol", label_visibility="collapsed")
        if s.get("_descripcion_participantes_error"):
            st.warning(
                "No se pudieron sincronizar las descripciones desde Supabase. "
                f"{s['_descripcion_participantes_error']}"
            )
        consulta = q.strip().casefold()
        lista = [
            p for p in reversed(P)
            if (rol_f == "Todos los roles" or p["rol"] == rol_f)
            and (
                not consulta
                or consulta in p["nombre"].casefold()
                or consulta in p["correo"].casefold()
                or consulta in (p.get("telefono") or "").casefold()
            )
        ]
        avisos_verificacion_cartas = verificar_cartas_participantes(P)
        if avisos_verificacion_cartas:
            st.warning(
                "No se pudieron verificar algunas cartas guardadas; sus registros no se cambiaron."
            )
            with st.expander("Ver detalles de verificación"):
                st.write(avisos_verificacion_cartas)
            if st.button(
                "Reintentar verificación de cartas",
                key="btn_reintentar_verificacion_cartas",
            ):
                s["_cartas_verificadas"] = set()
                st.rerun()
        cartas_accesibles = {
            p["id"]: tiene_carta_para_ver(p)
            for p in lista
        }
        filas_exportacion = []
        for p in lista:
            fila_pago = filas.get(p["id"], {})
            beca = beca_actual(p["id"])
            if beca is None:
                estado_beca_export = "Sin asignación formal" if p["rol"] == "Becada" else "—"
            elif beca["estado"] == "Revocada":
                estado_beca_export = "Revocada"
            elif beca_vigente(p, beca, h):
                estado_beca_export = "Vigente"
            else:
                estado_beca_export = "Fuera de vigencia"
            filas_exportacion.append({
                "id": p["id"],
                "nombre": p["nombre"],
                "correo": p["correo"],
                "telefono": p.get("telefono") or "",
                "pais": p.get("pais") or "",
                "rol": p["rol"],
                "estado": estado_participante(p["estado"], fila_pago.get("estado") or estado_pago(p)),
                "descripcion": p.get("descripcion") or "",
                "inicio": fila_pago.get("inicio"),
                "vence": fila_pago.get("vence"),
                "motivo_beca": beca.get("motivo", "") if beca else "",
                "estado_beca": estado_beca_export,
                "inicio_beca": beca.get("inicio") if beca else None,
                "fin_beca": beca.get("termino") if beca else None,
                "carta": "Cargada" if cartas_accesibles[p["id"]] else "No cargada",
            })
        f3.download_button(
            "Exportar CSV",
            data=lambda filas=filas_exportacion: crear_excel_participantes(filas),
            file_name=f"participantes_{h.isoformat()}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="dl_participantes_excel",
            width="stretch",
            disabled=not lista,
            help="Descarga las participantes que coinciden con la búsqueda y el filtro de rol.",
            on_click="ignore",
        )
        if not lista:
            st.caption("No hay participantes que coincidan con la búsqueda.")

        for inicio in range(0, len(lista), 2):
            columnas = st.columns(2)
            for columna, p in zip(columnas, lista[inicio:inicio + 2]):
                beca = beca_actual(p["id"])
                beca_en_tarjeta = beca if p.get("rol") == "Becada" else None
                beca_expirada = beca_vencida(beca_en_tarjeta, h)
                beca_revocada = bool(beca and beca.get("estado") == "Revocada")
                beca_no_vigente = beca_inactiva(beca_en_tarjeta, h)
                fila_pago = filas.get(p["id"], {})
                estado_pago_actual = fila_pago.get("estado") or estado_pago(p)
                membresia_vencida = estado_pago_actual == "Vencido"
                membresia_vigente = estado_pago_actual in {"Pagado", "Por vencer"}
                participante_inactivo = membresia_vencida or (
                    beca_no_vigente and not membresia_vigente
                )
                sufijo_tarjeta = "_participante_inactivo" if participante_inactivo else ""
                with columna, st.container(
                    key=f"card_participante_{p['id']}{sufijo_tarjeta}"
                ):
                    estado_visible = estado_participante(
                        p["estado"],
                        estado_pago_actual,
                    )
                    if membresia_vencida:
                        estado_visible = "Membresía vencida"
                    elif not membresia_vigente and beca_expirada:
                        estado_visible = "Beca inactiva"
                    elif not membresia_vigente and beca_revocada:
                        estado_visible = "Beca revocada"
                    etiquetas_rol = chip(p["rol"])
                    if participante_inactivo:
                        etiquetas_rol += f" {chip('Inactiva')}"
                    st.markdown(
                        f"**{escape(p['nombre'])}** · {etiquetas_rol}",
                        unsafe_allow_html=True,
                    )
                    c_editar, c_eliminar = st.columns(2)
                    if c_editar.button(
                        "Editar", key=f"mini_editar_part_{p['id']}", width="stretch"
                    ):
                        s["_edicion_participante_token"] = s.get("_edicion_participante_token", 0) + 1
                        dialogo_editar_participante(p["id"])
                    if c_eliminar.button(
                        "Eliminar", key=f"mini_eliminar_part_{p['id']}", width="stretch"
                    ):
                        dialogo_eliminar_participante(p["id"])
                    st.caption(estado_visible)

                    c_correo, c_telefono = st.columns(2)
                    c_correo.caption("Correo electrónico")
                    c_correo.write(p["correo"])
                    c_telefono.caption("Teléfono")
                    c_telefono.write(p.get("telefono") or "—")

                    st.caption("País")
                    st.write(p.get("pais") or "—")
                    fecha_inicio = (
                        beca_en_tarjeta.get("inicio")
                        if beca_en_tarjeta
                        else fila_pago.get("inicio")
                    )
                    fecha_vencimiento = (
                        beca_en_tarjeta.get("termino")
                        if beca_en_tarjeta
                        else fila_pago.get("vence")
                    )
                    clase_vencimiento = (
                        " alerta"
                        if vencimiento_en_alerta(fecha_vencimiento, h, DIAS_ALERTA)
                        else ""
                    )
                    texto_vencimiento = formatear_etiqueta_vencimiento(
                        fecha_vencimiento,
                        h,
                        DIAS_ALERTA,
                    )
                    html(
                        '<div class="fechas-participante">'
                        f'<div class="fecha-participante"><span>Inicio</span>'
                        f'<strong>{fecha_txt(fecha_inicio)}</strong></div>'
                        f'<div class="fecha-participante{clase_vencimiento}">'
                        f'<span>{texto_vencimiento}</span>'
                        f'<strong>{fecha_txt(fecha_vencimiento)}</strong></div>'
                        '</div>'
                    )
                    motivo_beca = str(beca.get("motivo") or "").strip() if beca else ""
                    if motivo_beca and p["rol"] == "Becada":
                        html(
                            f'<div class="info"><b>Motivo de la beca</b><br>'
                            f'{escape(motivo_beca)}</div>'
                        )
                    if beca_revocada:
                        motivo_revocacion = str(
                            beca.get("motivo_revocacion") or ""
                        ).strip()
                        detalle_revocacion = (
                            escape(motivo_revocacion)
                            if motivo_revocacion
                            else "No hay un motivo de revocación registrado."
                        )
                        fecha_revocacion = beca.get("fecha_revocacion")
                        detalle_fecha_revocacion = (
                            f'<div class="muted" style="margin-top:4px">Revocada el {fecha_txt(fecha_revocacion)}</div>'
                            if fecha_revocacion
                            else ""
                        )
                        html(
                            f'<div class="info info-revocacion"><b>Motivo de revocación</b><br>'
                            f'{detalle_revocacion}{detalle_fecha_revocacion}</div>'
                        )

                    st.markdown("**Descripción profesional**")
                    descripcion = (p.get("descripcion") or "").strip()
                    if descripcion:
                        st.write(descripcion)
                    else:
                        html('<div class="desc-vacia">Sin descripción profesional</div>')

                    carta_accesible = cartas_accesibles[p["id"]]
                    if carta_accesible:
                        if st.button(
                            "Ver carta de compromiso", key=f"mini_carta_{p['id']}", width="stretch"
                        ):
                            dialogo_ver_carta(p["id"])
                    elif st.button(
                        "Subir carta de compromiso", key=f"mini_subir_{p['id']}", width="stretch"
                    ):
                        dialogo_subir_carta(p["id"])


def pagina_pagos() -> None:
    s = st.session_state
    h = hoy()
    filas = filas_pagos() if s.pagos_db_ok else []
    k = (h.year, h.month)
    hero("Finanzas", "Membresías, pagos y donaciones", "Control de vigencias, comprobantes y aportes recibidos.",
         [("Ingresos del mes", plata(total_mes(s.pagos, k))), ("Donaciones del mes", plata(total_mes(s.donaciones, k)))])

    if not s.pagos_db_ok:
        error_pagos = str(s.pagos_db_error)
        st.error(f"No se pudo cargar el historial de pagos desde Supabase: {error_pagos}")
        if (
            "PGRST202" in error_pagos
            or "schema cache" in error_pagos.casefold()
            or "El pago no tiene participante asociado" in error_pagos
        ):
            st.info(
                "Los pagos históricos se conservan, aunque alguno haya quedado sin participante "
                "asociada. Para restaurar su carga completa, aplica en Supabase la migración "
                "`supabase/migrations/20261206120000_restaurar_historial_pagos_desvinculados.sql` "
                "y vuelve a intentar la conexión."
            )
        if st.button("Reintentar conexión de pagos", key="btn_reintentar_pagos"):
            try:
                s.pagos = cargar_pagos_db(cliente_supabase())
                s.membresias = crear_membresias(s.pagos)
            except Exception as exc:
                s.pagos_db_error = str(exc)
                st.error(f"La conexión sigue fallando: {exc}")
            else:
                s.pagos_db_ok, s.pagos_db_error = True, None
                st.rerun()

    b1, b2, b3, b4, _ = st.columns([1, 1, 1.25, 1.2, 0.55])
    if b1.button("+ Registrar pago", key="btn_nuevo_pago", width="stretch", disabled=not s.pagos_db_ok):
        dialogo_pago()
    if b2.button(
        "+ Registrar donación", key="btn_nueva_donacion", width="stretch",
        disabled=not s.donaciones_db_ok,
    ):
        dialogo_donacion()
    if b3.button("Historial financiero", key="btn_hist_fin", width="stretch", disabled=not s.pagos_db_ok):
        dialogo_historial_fin()
    filas_exportacion = filas_historial_financiero(
        s.pagos,
        s.donaciones,
        nombre_participante_pago,
        fecha_txt,
        plata,
    )
    b4.download_button(
        "Exportar CSV",
        data=lambda filas=filas_exportacion: crear_excel_historial_financiero(filas),
        file_name=f"historial_financiero_{h.isoformat()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="dl_historial_fin_csv",
        width="stretch",
        disabled=(
            not s.pagos_db_ok
            or not s.donaciones_db_ok
            or not (s.pagos or s.donaciones)
        ),
        help="Descarga los pagos y donaciones mostrados en el historial financiero.",
        on_click="ignore",
    )

    cuenta = {e: sum(f["estado"] == e for f in filas) for e in ESTADOS}
    for col, m in zip(st.columns(5), [("clock", "Pendientes", str(cuenta["Pendiente"]), "sin pagos registrados"),
                                      ("check", "Al día", str(cuenta["Pagado"]), "membresías vigentes"),
                                      ("clock", "Por vencer", str(cuenta["Por vencer"]), f"vencen en {DIAS_ALERTA} días o menos"),
                                      ("alert", "Vencidas", str(cuenta["Vencido"]), "requieren seguimiento"),
                                      ("award", "Becadas (exentas)", str(cuenta["Becado (exento)"]), "no pagan membresía")]):
        celda(col, mc(*m))

    with st.container(key="card_tabla"):
        c1, c2 = st.columns([1.3, 3])
        filtro = c1.selectbox("Estado", ["Todos los estados"] + ESTADOS, key="f_estado_pago", label_visibility="collapsed")
        celda(c2, f'<div class="info">Aviso en el panel cuando falten {DIAS_ALERTA} días o menos para el vencimiento.</div>')
        anchos = [2, 1.5, 1.1, 1.2, 1.5, 1.2]
        cabecera(anchos, ["Participante", "Rol", "Inicio", "Vencimiento", "Estado", "Comprobante"])
        for f in filas:
            if filtro != "Todos los estados" and f["estado"] != filtro:
                continue
            p = f["p"]
            cols = st.columns(anchos, vertical_alignment="center")
            td(cols[0], escape(p["nombre"]))
            td(cols[1], chip(p["rol"]))
            td(cols[2], fecha_txt(f["inicio"]))
            td(cols[3], fecha_txt(f["vence"]))
            td(cols[4], chip(f["estado"]))
            if ultimo_comprobante(p["id"]):
                if cols[5].button("Ver archivo", key=f"mini_ver_{p['id']}"):
                    dialogo_ver(p["id"])
            else:
                td(cols[5], "—")
            sep()
        if not filas:
            st.caption("Aún no hay pagos registrados para mostrar.")


def pagina_asistencia() -> None:
    s = st.session_state
    acts_all = sorted(s.actividades, key=lambda a: (a["fecha"], a["id"]))
    periodo_seleccionado, acts_periodo = actividades_del_periodo_seleccionado()
    periodos = sorted({periodo_de_actividad(a) for a in acts_all}, reverse=True)
    opciones_periodo = ["Todos", *periodos]
    # El widget puede haberse limpiado al navegar a otra página; restaurarlo
    # desde la selección persistente antes de volver a mostrarlo.
    s["asis_periodo_widget"] = periodo_seleccionado
    hero("Asistencia", "Control de asistencia", "Marca a cada participante por actividad con un clic.",
         [("Actividades", len(acts_periodo)),
          ("Asistencia del período", f"{asistencia_promedio(acts_periodo)}%")])
    if s.get("asistencias_archivadas_error"):
        error_archivo = str(s["asistencias_archivadas_error"])
        if "PGRST205" in error_archivo or "Could not find the table" in error_archivo:
            st.warning(
                "Falta habilitar el historial de asistencia en Supabase. Ejecuta en el "
                "SQL Editor la migración "
                "`supabase/migrations/20261211000000_conservar_asistencia_al_eliminar_participante.sql`. "
                "Luego vuelve a intentar. No se han eliminado las marcas de asistencia."
            )
        else:
            st.warning(
                "No se pudieron cargar las marcas históricas. Verifica los permisos de "
                "Supabase y vuelve a intentar."
            )
        with st.expander("Ver detalle técnico"):
            st.code(error_archivo)
        if st.button("Reintentar carga del historial de asistencia", key="btn_reintentar_asistencia_historica"):
            s.asistencias_archivadas, s.asistencias_archivadas_error = (
                cargar_asistencias_archivadas_desde_db()
            )
            st.rerun()

    c1, c2, c_periodo, c_editar, c_eliminar, c_export = st.columns(
        [1.1, 1.15, 1.05, 1.1, 1.15, 1.15], vertical_alignment="center"
    )
    if c1.button("+ Nueva actividad", key="btn_nueva_actividad", width="stretch"):
        dialogo_actividad()
    if s.get("asis_n") == 8:
        s["asis_n"] = 6
    n = c2.selectbox(
        "Mostrar",
        [2, 4, 6, None],
        index=1,
        key="asis_n",
        format_func=lambda v: "Todas las actividades" if v is None else f"Últimas {v} actividades",
        label_visibility="collapsed",
    )
    c_periodo.selectbox(
        "Período",
        opciones_periodo,
        key="asis_periodo_widget",
        on_change=guardar_periodo_asistencia_seleccionado,
        label_visibility="collapsed",
    )
    if c_editar.button("Editar actividad", key="btn_editar_actividad", width="stretch", disabled=not acts_all):
        dialogo_editar_actividad()
    if c_eliminar.button(
        "Eliminar actividad",
        key="btn_abrir_eliminar_actividad",
        width="stretch",
        disabled=not acts_periodo,
        help="Elimina una actividad del período seleccionado y sus marcas de asistencia.",
    ):
        dialogo_eliminar_actividad(acts_periodo)
    filas_exportacion_asistencia = filas_excel_asistencia(acts_periodo)
    c_export.download_button(
        "Exportar CSV",
        data=lambda filas=filas_exportacion_asistencia: crear_excel_asistencia(filas),
        file_name="asistencia.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="btn_exportar_asistencia",
        width="stretch",
        on_click="ignore",
    )
    if not acts_all:
        st.info("Primero crea una actividad para generar una columna de fecha.")
        return
    if not acts_periodo:
        st.info(f"No hay actividades para el período {periodo_seleccionado}.")
        return
    visibles = acts_periodo if n is None else acts_periodo[-n:]
    asistencias_archivadas_por_id = {}
    ids_actividades_visibles = {actividad["id"] for actividad in visibles}
    for registro in s.get("asistencias_archivadas", []):
        if registro["actividad_id"] not in ids_actividades_visibles:
            continue
        participante_historico = asistencias_archivadas_por_id.setdefault(
            registro["participante_id_historico"],
            {
                "nombre": registro["participante_nombre"],
                "rol": registro.get("participante_rol") or "",
                "marcas": {},
            },
        )
        participante_historico["marcas"][registro["actividad_id"]] = registro["asistio"]
    actividades_validas = {
        p["id"]: {
            actividad["id"]
            for actividad in actividades_desde_ingreso(
                p,
                acts_all,
                fecha_ingreso_alternativa=s.membresias.get(p["id"], {}).get("inicio"),
            )
        }
        for p in s.participantes
    }
    widths = [2.4] + [1] * len(visibles)
    with st.container(key="card_asis"):
        st.caption(
            "Los círculos grises indican actividades anteriores al ingreso y no se pueden marcar. "
            "Las marcas de participantes eliminadas aparecen como registros históricos y no se pueden editar."
        )
        header = st.columns(widths, vertical_alignment="center")
        celda(header[0], '<div class="att-head">Participante</div>')
        for col, a in zip(header[1:], visibles):
            celda(col, f'<div class="att-title"><div class="t">{escape(a["nombre"])}</div>{fecha_corta(a["fecha"])}<br>'
                       f'<span class="chip" style="font-size:11px">{escape(a["tipo"])} · {escape(a["modalidad"])}</span></div>')
        html('<div class="hline"></div>')
        for p in s.participantes:
            cols = st.columns(widths, vertical_alignment="center")
            celda(cols[0], f'<div style="font-weight:700;padding:6px 0;font-size:14px">{escape(p["nombre"])}'
                           f'<div class="muted" style="font-weight:400">{chip(p["rol"])} · {escape(p.get("pais", "Chile"))}</div></div>')
            for col, a in zip(cols[1:], visibles):
                if a["id"] not in actividades_validas[p["id"]]:
                    col.button(
                        "\u00a0",
                        key=f"attx_{a['id']}_{p['id']}",
                        disabled=True,
                        help="No corresponde: la actividad fue antes del ingreso de la participante.",
                    )
                    continue
                m = marca(a["id"], p["id"])
                pref, lbl = {"presente": ("attp", "✓"), "ausente": ("atta", "✕"), "sin marcar": ("attn", "\u00a0")}[m]
                col.button(lbl, key=f"{pref}_{a['id']}_{p['id']}", on_click=ciclar_asistencia, args=(a["id"], p["id"]))
            sep()
        for id_historico, registro in sorted(
            asistencias_archivadas_por_id.items(),
            key=lambda item: item[1]["nombre"].casefold(),
        ):
            cols = st.columns(widths, vertical_alignment="center")
            celda(
                cols[0],
                f'<div style="font-weight:700;padding:6px 0;font-size:14px">{escape(registro["nombre"])}'
                f'<div class="muted" style="font-weight:400">{escape(registro["rol"])} · '
                "Participante eliminada · Registro histórico</div></div>",
            )
            for col, a in zip(cols[1:], visibles):
                asistio = registro["marcas"].get(a["id"])
                if asistio is None:
                    continue
                clase, simbolo = ("present", "✓") if asistio else ("absent", "✕")
                col.markdown(
                    f'<div class="att-archived-mark {clase}">{simbolo}</div>',
                    unsafe_allow_html=True,
                )
            sep()
        pie = st.columns(widths, vertical_alignment="center")
        celda(pie[0], '<div class="att-head" style="padding:8px 0">Presentes</div>')
        for col, a in zip(pie[1:], visibles):
            elegibles = [p for p in s.participantes if a["id"] in actividades_validas[p["id"]]]
            historicos = [
                registro
                for registro in s.get("asistencias_archivadas", [])
                if registro["actividad_id"] == a["id"]
            ]
            pres = (
                sum(marca(a["id"], p["id"]) == "presente" for p in elegibles)
                + sum(registro["asistio"] for registro in historicos)
            )
            celda(col, f'<div class="att-title">{pres} / {len(elegibles) + len(historicos)}</div>')


def formulario_beca() -> None:
    if not st.session_state.get("becas_db_ok", False):
        st.warning("No se pueden registrar becas hasta que la tabla Becas esté disponible en Supabase.")
        return
    n = st.session_state.beca_n
    con_beca = {
        p["id"]
        for p in st.session_state.participantes
        if (beca := beca_actual(p["id"])) and beca_vigente(p, beca, hoy())
    }
    elegibles = [p["id"] for p in st.session_state.participantes if p["id"] not in con_beca]
    pid = st.selectbox("Participante", elegibles, index=None, placeholder="Elige a la participante", key=f"b_p{n}",
                       format_func=lambda i: f"{participante(i)['nombre']} · {participante(i)['rol']}")
    motivo = st.text_input("Motivo", placeholder="Describe el motivo", key=f"b_m{n}")
    st.markdown("**Vigencia de la beca**")
    inicio = st.date_input(
        "Inicio",
        value=hoy(),
        format="DD/MM/YYYY",
        key=f"b_i{n}",
        help="Primer día en que estará vigente la beca.",
    )
    termino = st.date_input(
        "Término",
        value=sumar_meses(hoy(), 6),
        format="DD/MM/YYYY",
        key=f"b_t{n}",
        help="Debe ser posterior a la fecha de inicio.",
    )
    if st.button("Asignar beca", key="btn_beca_asignar", width="stretch"):
        if pid is None or not motivo.strip():
            st.error("Elige a la participante e indica el motivo.")
        elif termino <= inicio:
            st.error("El término debe ser posterior al inicio.")
        else:
            try:
                asignar_beca(pid, motivo.strip(), inicio, termino)
            except Exception as exc:
                st.error(f"No se pudo guardar la beca en Supabase: {exc}")
            else:
                st.session_state.beca_n += 1
                st.session_state.flash = f"Beca asignada a {participante(pid)['nombre']}."
                st.rerun()


def pagina_becas() -> None:
    s = st.session_state
    registros = becas_para_listado(s.participantes, s.becas)
    registros.sort(key=lambda x: (not beca_vigente(x[0], x[1], hoy()), x[0]["id"]))
    activas = sum(beca_vigente(p, b, hoy()) for p, b in registros)
    hero("Becas", "Gestión de becas", "Asignación, vigencia y seguimiento de asistencia de las becadas.",
         [("Becas activas", activas), ("Inactivas", len(registros) - activas)])
    if not s.becas_db_ok:
        st.error(f"No se pudieron cargar las asignaciones de beca desde Supabase: {s.becas_db_error}")
        st.caption("Ejecuta la migración `supabase/migrations/20261113000000_create_becas.sql` en el SQL Editor de Supabase.")
        if st.button("Reintentar conexión de becas", key="btn_reintentar_becas"):
            try:
                s.becas = cargar_becas_db(cliente_supabase())
            except Exception as exc:
                s.becas_db_error = str(exc)
                st.error(f"La conexión sigue fallando: {exc}")
            else:
                s.becas_db_ok, s.becas_db_error = True, None
                st.rerun()
    if s.get("_becas_participantes_sync_error"):
        st.warning(
            "Algunas participantes con beca no pudieron sincronizar su rol o estado: "
            + " · ".join(s["_becas_participantes_sync_error"])
        )

    izq, der = st.columns([2.15, 1])
    with izq, st.container(key="card_becas_tabla"):
        html('<div class="sub">Becadas</div>')
        anchos = [1.9, 1.1, 2.1, 1.3, 1.1, 1.1]
        cabecera(anchos, ["Nombre", "Asignación", "Vigencia (inicio – fin)", "% asistencia", "Rol / estado", "Acción"])
        if not registros:
            st.caption("Todavía no hay becas registradas.")
        for p, b in registros:
            if b is None:
                est = "Becado (exento)"
                etiqueta_rol = "Becada"
                estado_detalle = "Sin asignación formal"
                asignacion = "Por rol"
                vigencia = "Sin período formal"
            else:
                est = estado_beca(b, p)
                beca_revocada = b["estado"] == "Revocada"
                rol_becada = p.get("rol") == "Becada"
                etiqueta_rol = (
                    "Beca revocada"
                    if rol_becada and beca_revocada
                    else "Becada" if rol_becada else p["rol"]
                )
                if not rol_becada:
                    estado_detalle = (
                        "Beca revocada · fuera del rol actual"
                        if beca_revocada
                        else "Fuera del rol actual"
                    )
                elif est == "Activa":
                    estado_detalle = "Beca vigente"
                elif beca_revocada and b.get("fecha_revocacion"):
                    estado_detalle = f"Revocada el {fecha_corta(b['fecha_revocacion'])}"
                else:
                    estado_detalle = detalle_inactiva(b)
                asignacion = fecha_corta(b["asignacion"])
                vigencia = f'{fecha_corta(b["inicio"])} – {fecha_corta(b["termino"])}'
            actividades_beca = actividades_desde_ingreso(
                p,
                actividades_de_beca(s.actividades, b, hoy()),
                fecha_ingreso_alternativa=s.membresias.get(p["id"], {}).get("inicio"),
            )
            pct = pct_asistencia(p["id"], actividades_beca)
            cols = st.columns(anchos, vertical_alignment="center")
            td(cols[0], escape(p["nombre"]))
            td(cols[1], asignacion, "nw")
            td(cols[2], vigencia, "nw")
            celda(cols[3], f'<div class="td">{barra(pct)}</div>')
            celda(
                cols[4],
                f'<div class="beca-rol-estado">{chip(etiqueta_rol)}'
                f'<span class="muted">{escape(estado_detalle)}</span></div>',
            )
            if b is None:
                td(cols[5], "Sin registro formal")
            elif est == "Activa":
                if cols[5].button("Revocar", key=f"mini_rev_{p['id']}"):
                    dialogo_revocar(p["id"])
            elif p.get("rol") == "Becada" and cols[5].button(
                "Renovar", key=f"mini_ren_{p['id']}", help=detalle_inactiva(b)
            ):
                dialogo_renovar(p["id"])
            elif p.get("rol") != "Becada":
                td(cols[5], "Histórica")
            sep()
        if any(b is None for _, b in registros):
            st.info("Sin asignación formal se muestra la asistencia histórica sobre todas las actividades; con período formal, se calcula solo dentro de la vigencia.")
        st.caption("«Inactiva»: beca revocada o con la vigencia terminada. «Sin datos» indica que no hay asistencias marcadas para ese período.")
    with der, st.container(key="card_becas_form"):
        html('<div class="sub">Asignar nueva beca</div><div class="muted">Para revocar o renovar usa los botones de la tabla.</div>')
        formulario_beca()


def nivel_chip(pct: int | None) -> str:
    if pct is None:
        return '<span class="chip c-inact">Sin datos</span>'
    if pct >= 80:
        return '<span class="chip c-pagado">Óptimo</span>'
    if pct >= 50:
        return '<span class="chip c-vencer">Regular</span>'
    return '<span class="chip c-vencido">En riesgo</span>'


def pagina_seguimiento() -> None:
    s = st.session_state
    P = s.participantes
    periodo, acts = actividades_del_periodo_seleccionado()
    actividades_por_participante = {
        p["id"]: actividades_desde_ingreso(
            p,
            acts,
            fecha_ingreso_alternativa=s.membresias.get(p["id"], {}).get("inicio"),
        )
        for p in P
    }
    resumenes = {
        p["id"]: resumen_asistencia(p["id"], actividades_por_participante[p["id"]])
        for p in P
    }
    pcts = {pid: resumen[2] for pid, resumen in resumenes.items()}
    validos_activas = [
        pcts[p["id"]]
        for p in P
        if estado_participante(p["estado"], estado_pago(p)) == "Activa"
        and pcts[p["id"]] is not None
    ]
    periodo_txt = f"período {periodo}" if periodo != "Todos" else "todos los períodos"
    hero(
        "Seguimiento",
        "Seguimiento e impacto",
        f"Participación de cada persona en las actividades de {periodo_txt}.",
        [
            (f"Asistencia promedio · {periodo}",
             f"{round(sum(validos_activas) / len(validos_activas)) if validos_activas else 0}%"),
            ("En riesgo (<50%)", sum(v < 50 for v in validos_activas)),
            ("Óptimas (≥80%)", sum(v >= 80 for v in validos_activas)),
        ],
    )
    with st.container(key="card_seg"):
        f1, _ = st.columns([1.3, 3])
        rol_f = f1.selectbox("Rol", ["Todos los roles"] + ROLES, key="seg_rol", label_visibility="collapsed")
        anchos = [2, 1.5, 1.8, 1.3, 2.4, 1.2]
        cabecera(anchos, ["Participante", "Rol", "Estado actual", "Presentes", "Asistencia del período", "Nivel"])
        for p in sorted(P, key=lambda x: (pcts[x["id"]] is None, pcts[x["id"]] if pcts[x["id"]] is not None else 0)):
            if rol_f != "Todos los roles" and p["rol"] != rol_f:
                continue
            presentes, total_actividades, pct = resumenes[p["id"]]
            cols = st.columns(anchos, vertical_alignment="center")
            td(cols[0], escape(p["nombre"]))
            td(cols[1], chip(p["rol"]))
            td(cols[2], escape(estado_participante(p["estado"], estado_pago(p))))
            td(cols[3], f"{presentes}/{total_actividades}")
            celda(cols[4], f'<div class="td">{barra(pct)}</div>')
            td(cols[5], nivel_chip(pcts[p["id"]]))
            sep()
        st.caption(
            f"Presentes y porcentaje usan las actividades de {periodo_txt} desde el ingreso de cada participante; "
            "las anteriores al ingreso se excluyen. El promedio superior considera participantes activas. "
            "Ordenado de menor a mayor asistencia para detectar rápido a quién acompañar."
        )

def pagina_reportes() -> None:
    s = st.session_state
    h = hoy()
    P = s.participantes
    periodo_asistencia, actividades_periodo = actividades_del_periodo_seleccionado()
    periodo_asistencia_txt = (
        f"período {periodo_asistencia}"
        if periodo_asistencia != "Todos"
        else "todos los períodos"
    )
    k = (h.year, h.month)
    activas = [p for p in P if estado_participante(p["estado"], estado_pago(p)) == "Activa"]
    hero("Reportes", "Resumen rápido", "Indicadores clave del mes. El análisis completo está en Data Studio.")

    for col, m in zip(st.columns(4), [
        ("users", "Participantes registradas", str(len(P)), f"{len(activas)} activas"),
        ("trend", "Ingresos del mes", plata(total_mes(s.pagos, k) + total_mes(s.donaciones, k)), "membresías + donaciones"),
        ("check", f"Asistencia · {periodo_asistencia}",
         f"{asistencia_promedio(actividades_periodo)}%",
         f"sobre actividades desde el ingreso; {periodo_asistencia_txt}"),
        ("alert", "Membresías vencidas",
         str(sum(p["id"] in s.membresias and estado_pago(p) == "Vencido" for p in P)),
         "al día de hoy"),
    ]):
        celda(col, mc(*m))

    with st.container(key="card_rep_desc"):
        html('<div class="sub">Análisis detallado</div>'
             '<div class="muted">Gráficos, cruces y exportaciones se consultan en el informe de Data Studio.</div>')
        st.link_button("Abrir informe en Data Studio", URL_DATASTUDIO)

def clase_accion(accion: str) -> str:
    a = accion.lower()
    if "pago" in a or "donaci" in a:
        return "c-vencer"
    if "beca" in a:
        return "c-exento"
    if "actividad" in a or "asistencia" in a:
        return "c-activa"
    return "c-ink"


def pagina_historial() -> None:
    s = st.session_state
    logs = []
    error_historial = None
    cache_historial = s.get("_historial_acciones_cache")
    if cache_historial and time.monotonic() - cache_historial["cargado"] < 10:
        filas_historial = cache_historial["filas"]
    else:
        try:
            respuesta = cliente_supabase().table("historial_acciones").select("*").order("created_at", desc=True).execute()
            filas_historial = respuesta.data or []
            s["_historial_acciones_cache"] = {
                "cargado": time.monotonic(),
                "filas": filas_historial,
            }
        except Exception as exc:
            filas_historial = []
            error_historial = str(exc)

    for fila in filas_historial:
        ts = fecha_hora_local(fila.get("created_at")) or ahora()
        responsable = str(fila.get("usuario_responsable") or "").strip()
        correo_actual = str(s.get("usuario_email") or "").strip()
        if responsable and correo_actual and responsable.casefold() == correo_actual.casefold():
            responsable = str(s.get("usuario_nombre") or correo_actual).strip()
        logs.append({
            "id": fila.get("id", f"db_{len(logs)}"),
            "ts": ts,
            "accion": fila.get("tipo_accion") or "Acción",
            "detalle": fila.get("detalle") or "",
            "responsable": responsable or "Responsable no registrado",
            "url_comprobante": fila.get("url_comprobante"),
            "archivo_nombre": None,
            "archivo_bytes": None,
        })

    # Conserva a la vista pagos previos a la creación de historial_acciones.
    detalles_db = {x["detalle"] for x in logs if x["accion"] == "Registro de pago"}
    for pago in s.get("pagos", []):
        nombre = nombre_participante_pago(pago)
        detalle = f"Se registró pago de {plata(pago['monto'])} para {nombre}."
        if detalle in detalles_db:
            continue
        ts = fecha_hora_local(pago.get("creado_en")) or datetime.combine(pago["fecha"], datetime.min.time())
        logs.append({
            "id": f"pago_{pago['id']}", "ts": ts, "accion": "Registro de pago",
            "detalle": detalle, "url_comprobante": pago.get("comprobante_url"),
            "responsable": pago.get("_responsable") or "Responsable no registrado",
            "archivo_nombre": None, "archivo_bytes": None,
        })

    logs = fusionar_logs_locales(logs, s.get("historial_logs", []))
    logs.sort(key=lambda x: x["ts"], reverse=True)
    h = hoy()
    hero("Auditoría", "Historial de acciones", "Registro cronológico de lo que hace el equipo, con respaldos descargables.",
         [("Acciones registradas", len(logs)), ("Hoy", sum(x["ts"].date() == h for x in logs))])

    with st.container(key="card_hist_filtros"):
        f1, f2, f3 = st.columns([1.3, 2, 1], vertical_alignment="center")
        tipos = sorted({x["accion"] for x in logs})
        tipo = f1.selectbox("Tipo de acción", ["Todas las acciones"] + tipos, key="hist_tipo", label_visibility="collapsed")
        q = f2.text_input("Buscar", placeholder="Buscar en el detalle (nombre, monto, motivo…)", key="hist_q", label_visibility="collapsed")
        filas_historial_exportacion = [
            [
                x["ts"].date(),
                x["ts"].time(),
                x["accion"],
                x.get("responsable", "Responsable no registrado"),
                x["detalle"],
            ]
            for x in logs
        ]
        f3.download_button(
            "Exportar Excel",
            data=lambda filas=filas_historial_exportacion: crear_excel_historial(filas),
            file_name="historial_acciones.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="dl_hist_excel",
            width="stretch",
            on_click="ignore",
        )

    vistos = [x for x in logs if (tipo == "Todas las acciones" or x["accion"] == tipo) and (not q or q.lower() in x["detalle"].lower() or q.lower() in x.get("responsable", "").lower())][:100]
    with st.container(key="card_hist"):
        if error_historial:
            st.warning(f"No se pudo cargar historial_acciones desde Supabase: {error_historial}")
        if not vistos:
            st.info("No hay acciones que coincidan con el filtro.")
        dia_actual = None
        for indice, x in enumerate(vistos):
            clave_archivo = f"dl_hist_{x['id']}_{indice}"
            d = x["ts"].date()
            if d != dia_actual:
                dia_actual = d
                etq = "Hoy" if d == h else "Ayer" if d == h - timedelta(days=1) else fecha_larga(d)
                html(f'<div class="dg">{etq}</div><div class="hline"></div>')
            c1, c2, c3, c4 = st.columns([0.7, 1.9, 4.2, 1.5], vertical_alignment="center")
            td(c1, f'<b>{x["ts"].strftime("%H:%M")}</b>', "nw")
            td(c2, f'<span class="chip {clase_accion(x["accion"])}">{escape(x["accion"])}</span>')
            actor = escape(x.get("responsable") or "Responsable no registrado")
            td(c3, f'{escape(x["detalle"])}<div class="muted" style="font-size:12px;margin-top:4px">Realizado por: <b>{actor}</b></div>')
            if x.get("url_comprobante"):
                url = str(x["url_comprobante"])
                if url.startswith(("https://", "http://")):
                    c4.link_button("Ver comprobante", url, width="stretch")
                else:
                    id_archivo = str(x["id"])
                    preparado = s.get("_historial_archivo_id") == id_archivo
                    if preparado:
                        c4.download_button(
                            "Descargar respaldo",
                            s["_historial_archivo_bytes"],
                            file_name=s["_historial_archivo_nombre"],
                            key=clave_archivo,
                            width="stretch",
                        )
                    elif c4.button(
                        "Preparar descarga",
                        key=f"prepare_{clave_archivo}",
                        width="stretch",
                    ):
                        bucket_archivo = (
                            SUPABASE_LETTERS_BUCKET
                            if x["accion"] == "Subida de Carta de Compromiso"
                            else SUPABASE_PAYMENTS_BUCKET
                        )
                        try:
                            with st.spinner("Preparando archivo..."):
                                datos = descargar_comprobante(
                                    cliente_supabase(), bucket_archivo, url
                                )
                        except Exception as exc:
                            st.error(f"No se pudo preparar el respaldo: {exc}")
                        else:
                            s["_historial_archivo_id"] = id_archivo
                            s["_historial_archivo_bytes"] = datos
                            s["_historial_archivo_nombre"] = (
                                url.rsplit("/", 1)[-1] or "comprobante"
                            )
                            st.rerun()
            elif x["archivo_bytes"] and x["archivo_nombre"]:
                c4.download_button("Descargar respaldo", x["archivo_bytes"], file_name=x["archivo_nombre"], key=clave_archivo)
            else:
                td(c4, '<span class="muted">Sin archivo</span>')
            sep()


# ─────────────────────────────── NAVEGACIÓN Y MAIN ───────────────────────────
def pagina_acceso() -> None:
    hero("Acceso seguro", "Bienvenida", "Inicia sesión con la cuenta autorizada de tu equipo.")
    aviso = st.session_state.pop("auth_notice", None)
    if aviso:
        st.warning(aviso)

    if not supabase_url or not supabase_key:
        st.error("Faltan SUPABASE_URL o SUPABASE_KEY en el archivo .env.")
        return

    with st.container(key="card_login"):
        html('<div class="sub">Iniciar sesión</div>'
             '<div class="muted">Las cuentas deben estar creadas y confirmadas en Supabase Auth.</div>')
        with st.form("form_acceso"):
            correo = st.text_input("Correo electrónico", key="login_correo", autocomplete="email")
            contrasena = st.text_input("Contraseña", type="password", key="login_contrasena",
                                       autocomplete="current-password")
            ingresar = st.form_submit_button("Ingresar", width="stretch")

    if not ingresar:
        return

    try:
        cliente = iniciar_sesion_supabase(supabase_url, supabase_key, correo, contrasena)
    except ValueError as exc:
        st.error(str(exc))
    except AuthApiError:
        st.error("No se pudo iniciar sesión. Revisa las credenciales y confirma que la cuenta esté habilitada.")
    except AuthRetryableError:
        st.error("Supabase no respondió a tiempo. Espera unos segundos y vuelve a pulsar Ingresar.")
    except (HTTPError, SupabaseException) as exc:
        detalle = str(exc)
        for secreto in (supabase_url, supabase_key):
            if secreto:
                detalle = detalle.replace(secreto, "[oculto]")
        st.error(f"No se pudo conectar con Supabase Auth ({type(exc).__name__}): {detalle}")
    except RuntimeError as exc:
        st.error(f"No se pudo iniciar la sesión: {exc}")
    else:
        st.session_state["_cliente_supabase"] = cliente
        st.session_state["usuario_email"] = correo.strip()
        try:
            usuario = cliente.auth.get_user().user
            metadatos = getattr(usuario, "user_metadata", None) or {}
            if isinstance(metadatos, dict):
                for campo in ("display_name", "full_name", "name"):
                    nombre = metadatos.get(campo)
                    if isinstance(nombre, str) and nombre.strip():
                        st.session_state["usuario_nombre"] = nombre.strip()
                        break
        except (AuthApiError, HTTPError, SupabaseException):
            pass
        st.session_state.pop("login_contrasena", None)
        st.rerun()


def cerrar_sesion() -> None:
    cliente = st.session_state.get("_cliente_supabase")
    aviso = None
    if isinstance(cliente, Client):
        try:
            cliente.auth.sign_out()
        except (AuthApiError, HTTPError, SupabaseException) as exc:
            aviso = f"La sesión local se cerró, pero Supabase no confirmó el cierre ({type(exc).__name__})."

    st.session_state.clear()
    if aviso:
        st.session_state["auth_notice"] = aviso


if not isinstance(st.session_state.get("_cliente_supabase"), Client):
    pagina_acceso()
    st.stop()

iniciar_datos()
if st.session_state.get("becas_db_ok") and st.session_state.get("_becas_sync_version") != 2:
    st.session_state["_becas_participantes_sync_error"] = sincronizar_estado_participantes_beca()
    st.session_state["_becas_sync_version"] = 2
st.session_state.setdefault("pagina", "Panel")
st.session_state.setdefault("carta_n", 0)
st.session_state.setdefault("beca_n", 0)


def ir(destino: str) -> None:
    st.session_state.pagina = destino


with st.sidebar:
    logo = b64("logo.png")
    if logo:
        html(f'<div class="logo-box"><img src="{logo}" alt="Créete el Cuento"></div>')
    else:
        html('<div class="logo-box">Créete el Cuento</div>')
    for grupo, items in NAV_GRUPOS:
        html(f'<div class="nav-g">{grupo}</div>')
        for nombre, icono_nav in items:
            activa = st.session_state.pagina == nombre
            st.button(
                nombre,
                key=f"nav_{nombre}",
                icon=f":material/{icono_nav}:",
                on_click=ir,
                args=(nombre,),
                type="primary" if activa else "secondary",
                width="stretch",
            )
    usuario = st.session_state.get("usuario_email", NOMBRE_USUARIA)
    iniciales = "".join(w[0] for w in usuario.strip("[]").split()[:2]).upper() or "CC"
    html(f'<div class="user-card"><div class="av">{escape(iniciales)}</div><div class="user-info"><b>{escape(usuario)}</b><span>Sesión autorizada</span></div></div>')
    st.button("Cerrar sesión", key="btn_logout", width="stretch", on_click=cerrar_sesion)

if "flash" in st.session_state:
    st.toast(st.session_state.pop("flash"))

PAGINAS = {
    "Panel": pagina_panel,
    "Registro": pagina_registro,
    "Participantes": pagina_participantes,
    "Pagos": pagina_pagos,
    "Asistencia": pagina_asistencia,
    "Becas": pagina_becas,
    "Seguimiento": pagina_seguimiento,
    "Reportes": pagina_reportes,
    "Historial": pagina_historial,
}
PAGINAS[st.session_state.pagina]()
for error_historial in st.session_state.pop("_historial_errores", []):
    st.warning(error_historial)
