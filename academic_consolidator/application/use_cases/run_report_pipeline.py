"""Caso de uso principal del proyecto."""

from __future__ import annotations

from academic_consolidator.application.dto import AnalysisRequest, AnalysisResponse
from academic_consolidator.application.services.report_service import AcademicReportService


def run_report_pipeline(request: AnalysisRequest, service: AcademicReportService | None = None) -> AnalysisResponse:
    """Ejecuta el pipeline completo usando el servicio indicado."""

    report_service = service or AcademicReportService()
    return report_service.analyze_directory(request)
