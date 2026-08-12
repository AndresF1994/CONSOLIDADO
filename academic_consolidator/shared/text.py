"""Utilidades de texto compartidas entre interfaces e infraestructura."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path


def normalize_header(value: object) -> str:
    """Normaliza encabezados removiendo ruido comun sin alterar la semantica."""

    text = "" if value is None else str(value)
    text = text.strip().strip('"').strip("'")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"\s+", " ", text)
    return text.upper()


def clean_line(value: str) -> str:
    """Elimina comillas externas y espacios sobrantes."""

    return value.strip().strip('"').rstrip()


def safe_course_name(file_path: Path, raw_course: str | None) -> str:
    """Devuelve un curso legible aun si el metadato no existe."""

    if raw_course and raw_course.strip():
        return raw_course.strip()
    return file_path.stem
