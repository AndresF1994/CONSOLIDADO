"""Constantes del dominio academico."""

from __future__ import annotations

LOW_ALERT_THRESHOLD = 3.3
CRITICAL_ALERT_THRESHOLD = 2.5

PERFORMANCE_LEVELS = (
    ("superior", 4.7, None),
    ("alto", 4.0, 4.7),
    ("basico", 3.3, 4.0),
    ("bajo", 1.0, 3.3),
)
