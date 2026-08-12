"""Orquestacion del flujo de carga, analisis y exportacion."""

from __future__ import annotations

from academic_consolidator.application.dto import AnalysisRequest, AnalysisResponse
from academic_consolidator.domain.services import build_analysis
from academic_consolidator.infrastructure.exporters.excel_report_exporter import export_report
from academic_consolidator.infrastructure.loaders.consolidated_loader import load_input_files


class AcademicReportService:
    """Servicio principal reutilizable desde CLI, API o futuros workers."""

    def analyze_directory(self, request: AnalysisRequest) -> AnalysisResponse:
        """Ejecuta el analisis y opcionalmente exporta el resultado."""

        loaded_items = load_input_files(request.input_dir.resolve())
        artifacts = build_analysis(loaded_items)
        report_path = None
        if request.export_report and request.output_path is not None:
            report_path = export_report(artifacts, request.output_path.resolve())
        return AnalysisResponse(loaded_items=loaded_items, artifacts=artifacts, report_path=report_path)
