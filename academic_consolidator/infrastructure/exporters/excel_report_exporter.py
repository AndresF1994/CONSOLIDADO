"""Exportacion de resultados hacia Excel."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from academic_consolidator.domain.entities import AnalysisArtifacts


def export_report(artifacts: AnalysisArtifacts, output_path: Path) -> Path:
    """Escribe el archivo Excel final con las hojas requeridas."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        _write_summary_sheet(writer, artifacts)
        artifacts.level_frames["superior"].to_excel(writer, sheet_name="superior", index=False)
        artifacts.level_frames["alto"].to_excel(writer, sheet_name="alto", index=False)
        artifacts.level_frames["basico"].to_excel(writer, sheet_name="basico", index=False)
        artifacts.level_frames["bajo"].to_excel(writer, sheet_name="bajo", index=False)
        artifacts.subject_alerts.to_excel(writer, sheet_name="alertas_por_asignatura", index=False)
    return output_path


def _write_summary_sheet(writer: pd.ExcelWriter, artifacts: AnalysisArtifacts) -> None:
    start_row = 0
    artifacts.summary_rows.to_excel(writer, sheet_name="resumen_general", startrow=start_row, index=False)
    start_row += len(artifacts.summary_rows.index) + 3

    if not artifacts.course_summary.empty:
        artifacts.course_summary.to_excel(writer, sheet_name="resumen_general", startrow=start_row, index=False)
        start_row += len(artifacts.course_summary.index) + 3

    if not artifacts.top_low_subjects.empty:
        artifacts.top_low_subjects.to_excel(writer, sheet_name="resumen_general", startrow=start_row, index=False)
        start_row += len(artifacts.top_low_subjects.index) + 3

    if not artifacts.issues.empty:
        artifacts.issues.to_excel(writer, sheet_name="resumen_general", startrow=start_row, index=False)
