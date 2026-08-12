"""DTOs de aplicacion para la orquestacion del pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from academic_consolidator.domain.entities import AnalysisArtifacts, LoadedCourseData


@dataclass(slots=True)
class AnalysisRequest:
    """Parametros del caso de uso principal."""

    input_dir: Path
    output_path: Path | None = None
    export_report: bool = True


@dataclass(slots=True)
class AnalysisResponse:
    """Resultado consolidado del pipeline."""

    loaded_items: list[LoadedCourseData]
    artifacts: AnalysisArtifacts
    report_path: Path | None


@dataclass(slots=True)
class UploadedInputFile:
    """Archivo binario recibido desde una interfaz externa."""

    original_name: str
    content: bytes


@dataclass(slots=True)
class WebRunResult:
    """Resultado de una corrida web con artefactos descargables."""

    run_id: str
    input_dir: Path
    output_path: Path
    analysis: AnalysisResponse
    manifest_path: Path
