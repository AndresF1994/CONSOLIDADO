"""Compatibilidad para importaciones historicas de configuracion."""

from academic_consolidator.domain.constants import CRITICAL_ALERT_THRESHOLD, LOW_ALERT_THRESHOLD, PERFORMANCE_LEVELS
from academic_consolidator.infrastructure.settings import (
    ADMIN_COLUMN_ALIASES,
    CSV_ENCODING_CANDIDATES,
    DEFAULT_INPUT_DIR,
    DEFAULT_OUTPUT_PATH,
    PROJECT_ROOT,
    SUPPORTED_INPUT_SUFFIXES,
)

__all__ = [
    "ADMIN_COLUMN_ALIASES",
    "CRITICAL_ALERT_THRESHOLD",
    "CSV_ENCODING_CANDIDATES",
    "DEFAULT_INPUT_DIR",
    "DEFAULT_OUTPUT_PATH",
    "LOW_ALERT_THRESHOLD",
    "PERFORMANCE_LEVELS",
    "PROJECT_ROOT",
    "SUPPORTED_INPUT_SUFFIXES",
]
