"""Entidades y artefactos del dominio."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd


@dataclass(slots=True)
class FileIssue:
    """Representa una incidencia detectada durante el procesamiento."""

    file_name: str
    course: str
    severity: str
    message: str


@dataclass(slots=True)
class LoadedCourseData:
    """Contenedor estandarizado de un consolidado cargado."""

    file_path: Path
    source_type: str
    course: str
    dataframe: pd.DataFrame
    subject_columns: list[str]
    issues: list[FileIssue] = field(default_factory=list)


@dataclass(slots=True)
class AnalysisArtifacts:
    """Coleccion de tablas finales listas para exportar o exponer por API."""

    summary_rows: pd.DataFrame
    level_frames: dict[str, pd.DataFrame]
    subject_alerts: pd.DataFrame
    course_summary: pd.DataFrame
    top_low_subjects: pd.DataFrame
    issues: pd.DataFrame
