"""Configuracion y convenciones de infraestructura del proyecto."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
MODERN_INPUT_DIR = DATA_DIR / "input"
MODERN_OUTPUT_DIR = DATA_DIR / "output"
WEB_RUNS_DIR = DATA_DIR / "web_runs"
WEB_RUNS_UPLOAD_DIR = WEB_RUNS_DIR / "uploads"
WEB_RUNS_OUTPUT_DIR = WEB_RUNS_DIR / "outputs"
LEGACY_INPUT_DIR = PROJECT_ROOT / "datos"
LEGACY_OUTPUT_DIR = PROJECT_ROOT / "reportes"

SUPPORTED_INPUT_SUFFIXES = {".csv", ".xlsx", ".xls", ".pdf"}
CSV_ENCODING_CANDIDATES = ("utf-8-sig", "utf-8", "cp1252", "latin-1")

ADMIN_COLUMN_ALIASES = {
    "NO": {"NO", "NO.", "NUMERO"},
    "CODIGO": {"CODIGO", "CÓDIGO", "COD"},
    "ESTUDIANTE": {"ESTUDIANTE"},
    "DEF": {"DEF", "DEF.", "DEFINITIVA"},
    "RANK": {"RANK", "RANK.", "PUESTO"},
    "CURSO": {"CURSO"},
    "DIRECTOR": {"DIRECTOR"},
    "PERIODO": {"PERIODO", "PERÍODO"},
}


def resolve_default_input_dir() -> Path:
    """Selecciona una carpeta por defecto sin romper la compatibilidad existente."""

    if LEGACY_INPUT_DIR.exists() and any(
        path.is_file() and path.suffix.lower() in SUPPORTED_INPUT_SUFFIXES for path in LEGACY_INPUT_DIR.iterdir()
    ):
        return LEGACY_INPUT_DIR
    return MODERN_INPUT_DIR if MODERN_INPUT_DIR.exists() else LEGACY_INPUT_DIR


def resolve_default_output_path() -> Path:
    """Selecciona la ruta de salida por defecto."""

    if LEGACY_OUTPUT_DIR.exists():
        return LEGACY_OUTPUT_DIR / "reporte_academico.xlsx"
    return MODERN_OUTPUT_DIR / "reporte_academico.xlsx"


DEFAULT_INPUT_DIR = resolve_default_input_dir()
DEFAULT_OUTPUT_PATH = resolve_default_output_path()
