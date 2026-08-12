"""Servicios de aplicacion para corridas iniciadas desde la interfaz web."""

from __future__ import annotations

from academic_consolidator.application.dto import AnalysisRequest, UploadedInputFile, WebRunResult
from academic_consolidator.application.use_cases.run_report_pipeline import run_report_pipeline
from academic_consolidator.infrastructure.storage.run_workspace import (
    RunWorkspace,
    build_manifest_payload,
    clear_web_runs_storage,
    ensure_web_directories,
    prepare_report_filename,
    prepare_run_workspace,
    read_manifest,
    resolve_report_path,
    save_uploaded_files,
    write_manifest,
)


class WebRunService:
    """Orquesta corridas web con archivos subidos o carpetas existentes."""

    def __init__(self) -> None:
        ensure_web_directories()

    def run_uploaded_files(self, files: list[UploadedInputFile], report_name: str | None = None) -> WebRunResult:
        """Guarda archivos subidos, ejecuta el pipeline y persiste un manifiesto."""

        if not files:
            raise ValueError("Debes cargar al menos un archivo para ejecutar el analisis.")

        workspace = prepare_run_workspace()
        save_uploaded_files(workspace.input_dir, files)
        return self._execute_analysis(workspace, workspace.input_dir, report_name)

    def run_existing_directory(self, input_dir: str, report_name: str | None = None) -> WebRunResult:
        """Ejecuta el pipeline sobre una carpeta local existente."""

        workspace = prepare_run_workspace()
        return self._execute_analysis(workspace, workspace.source_root.__class__(input_dir), report_name)

    def load_manifest(self, run_id: str) -> dict[str, object]:
        """Lee el manifiesto persistido de una corrida."""

        return read_manifest(run_id)

    def get_report_path(self, run_id: str):
        """Resuelve la ruta del reporte generado para descarga."""

        return resolve_report_path(run_id)

    def clear_saved_runs(self) -> dict[str, int]:
        """Limpia corridas web persistidas y devuelve un resumen."""

        return clear_web_runs_storage()

    def _execute_analysis(self, workspace: RunWorkspace, input_dir, report_name: str | None) -> WebRunResult:
        output_path = workspace.output_dir / prepare_report_filename(report_name)
        analysis = run_report_pipeline(
            AnalysisRequest(
                input_dir=input_dir,
                output_path=output_path,
                export_report=True,
            )
        )
        manifest = build_manifest_payload(workspace.run_id, input_dir, output_path, analysis)
        write_manifest(workspace.manifest_path, manifest)
        return WebRunResult(
            run_id=workspace.run_id,
            input_dir=input_dir.resolve(),
            output_path=output_path.resolve(),
            analysis=analysis,
            manifest_path=workspace.manifest_path,
        )
