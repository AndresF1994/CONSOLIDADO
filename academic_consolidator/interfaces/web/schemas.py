"""Esquemas HTTP para la API web."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Respuesta de verificacion basica del servicio."""

    status: str = "ok"
    service: str
    version: str


class ThresholdItem(BaseModel):
    """Regla individual de clasificacion o alerta."""

    name: str
    lower_bound: float | None = None
    upper_bound: float | None = None
    comparator: str
    value: float | None = None


class ThresholdResponse(BaseModel):
    """Coleccion de reglas vigentes del dominio."""

    performance_levels: list[ThresholdItem]
    alerts: list[ThresholdItem]


class RunAnalysisRequest(BaseModel):
    """Payload para ejecutar el pipeline desde la API."""

    input_dir: str = Field(..., description="Directorio local con archivos CSV, XLSX, XLS o PDF.")
    output_path: str | None = Field(default=None, description="Ruta local del Excel final.")
    export_report: bool = True


class RunAnalysisResponse(BaseModel):
    """Respuesta resumida del pipeline."""

    input_dir: str
    output_path: str | None
    files_detected: int
    files_processed: int
    students_analyzed: int
    subject_alerts: int
    issues_count: int
    summary_rows: list[dict[str, Any]]
    issues: list[dict[str, Any]] = Field(default_factory=list)
    run_id: str | None = None
    download_url: str | None = None


class WebRunRequest(BaseModel):
    """Payload para ejecutar una corrida web basada en una carpeta existente."""

    input_dir: str = Field(..., description="Directorio local con archivos CSV, XLSX, XLS o PDF.")
    report_name: str | None = Field(default=None, description="Nombre opcional del Excel generado.")


class WebRunResponse(BaseModel):
    """Respuesta resumida de una corrida web descargable."""

    run_id: str
    input_dir: str
    output_path: str
    download_url: str
    files_detected: int
    files_processed: int
    students_analyzed: int
    subject_alerts: int
    issues_count: int
    summary_rows: list[dict[str, Any]]
    issues: list[dict[str, Any]] = Field(default_factory=list)


class CleanupRunsResponse(BaseModel):
    """Resumen de limpieza de corridas web persistidas."""

    removed_run_dirs: int
    removed_output_dirs: int
    removed_upload_files: int
    message: str
