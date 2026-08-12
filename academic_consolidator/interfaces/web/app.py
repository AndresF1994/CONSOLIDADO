"""Aplicacion web base para exponer el analizador por HTTP."""

from pathlib import Path
from typing import TYPE_CHECKING, Any

from academic_consolidator import __version__
from academic_consolidator.application.dto import AnalysisRequest, UploadedInputFile
from academic_consolidator.application.services.web_run_service import WebRunService
from academic_consolidator.application.use_cases.run_report_pipeline import run_report_pipeline
from academic_consolidator.domain.constants import CRITICAL_ALERT_THRESHOLD, LOW_ALERT_THRESHOLD, PERFORMANCE_LEVELS
if TYPE_CHECKING:  # pragma: no cover
    from fastapi import FastAPI


STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app() -> "FastAPI":
    """Construye la aplicacion FastAPI desacoplada de la logica de negocio."""

    try:
        from fastapi import FastAPI, File, Form, HTTPException, UploadFile
        from fastapi.responses import FileResponse, HTMLResponse
        from fastapi.staticfiles import StaticFiles
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Instala 'requirements-web.txt' para habilitar la API web.") from exc
    try:
        from academic_consolidator.interfaces.web.schemas import (
            CleanupRunsResponse,
            HealthResponse,
            RunAnalysisRequest,
            RunAnalysisResponse,
            ThresholdItem,
            ThresholdResponse,
            WebRunRequest,
            WebRunResponse,
        )
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Instala 'requirements-web.txt' para habilitar la API web.") from exc

    web_run_service = WebRunService()
    app = FastAPI(
        title="Academic Consolidator API",
        version=__version__,
        description="API y UI base para analizar consolidados academicos y generar reportes auditables.",
    )
    app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def web_home() -> HTMLResponse:
        return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse(service="academic_consolidator", version=__version__)

    @app.get("/api/v1/config/thresholds", response_model=ThresholdResponse, tags=["config"])
    def get_thresholds() -> ThresholdResponse:
        return ThresholdResponse(
            performance_levels=[
                ThresholdItem(name=label, lower_bound=lower_bound, upper_bound=upper_bound, comparator="range")
                for label, lower_bound, upper_bound in PERFORMANCE_LEVELS
            ],
            alerts=[
                ThresholdItem(name="alerta_baja_por_asignatura", comparator="<", value=LOW_ALERT_THRESHOLD),
                ThresholdItem(name="alerta_critica_por_asignatura", comparator="<", value=CRITICAL_ALERT_THRESHOLD),
            ],
        )

    @app.post("/api/v1/analysis/run", response_model=RunAnalysisResponse, tags=["analysis"])
    def run_analysis(payload: RunAnalysisRequest) -> RunAnalysisResponse:
        try:
            response = run_report_pipeline(
                AnalysisRequest(
                    input_dir=Path(payload.input_dir),
                    output_path=Path(payload.output_path) if payload.output_path else None,
                    export_report=payload.export_report,
                )
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:  # pragma: no cover
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        summary_frame = response.artifacts.summary_rows.fillna("")
        return RunAnalysisResponse(
            input_dir=str(payload.input_dir),
            output_path=str(response.report_path) if response.report_path else None,
            files_detected=len(response.loaded_items),
            files_processed=sum(1 for item in response.loaded_items if not item.dataframe.empty),
            students_analyzed=_extract_metric(summary_frame.to_dict(orient="records"), "estudiantes_analizados"),
            subject_alerts=_extract_metric(summary_frame.to_dict(orient="records"), "alertas_por_asignatura"),
            issues_count=int(len(response.artifacts.issues.index)),
            summary_rows=summary_frame.to_dict(orient="records"),
            issues=response.artifacts.issues.fillna("").to_dict(orient="records"),
        )

    @app.post("/api/v1/analysis/from-path", response_model=WebRunResponse, tags=["analysis"])
    def run_web_path_analysis(payload: WebRunRequest) -> WebRunResponse:
        try:
            result = web_run_service.run_existing_directory(payload.input_dir, payload.report_name)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:  # pragma: no cover
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        return _build_web_run_response(result)

    @app.post("/api/v1/analysis/upload", response_model=WebRunResponse, tags=["analysis"])
    async def upload_analysis(
        files: list[UploadFile] = File(...),
        report_name: str | None = Form(default=None),
    ) -> WebRunResponse:
        if not files:
            raise HTTPException(status_code=400, detail="Debes cargar al menos un archivo.")

        uploaded_files: list[UploadedInputFile] = []
        for file in files:
            content = await file.read()
            uploaded_files.append(
                UploadedInputFile(
                    original_name=file.filename or "archivo",
                    content=content,
                )
            )

        try:
            result = web_run_service.run_uploaded_files(uploaded_files, report_name)
        except Exception as exc:  # pragma: no cover
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        return _build_web_run_response(result)

    @app.get("/api/v1/analysis/runs/{run_id}", response_model=WebRunResponse, tags=["analysis"])
    def get_run_result(run_id: str) -> WebRunResponse:
        try:
            manifest = web_run_service.load_manifest(run_id)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        return WebRunResponse(**manifest)

    @app.get("/api/v1/analysis/runs/{run_id}/report", tags=["analysis"])
    def download_run_report(run_id: str) -> FileResponse:
        try:
            report_path = web_run_service.get_report_path(run_id)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        return FileResponse(
            path=report_path,
            filename=report_path.name,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    @app.post("/api/v1/analysis/runs/cleanup", response_model=CleanupRunsResponse, tags=["analysis"])
    def cleanup_saved_runs() -> CleanupRunsResponse:
        summary = web_run_service.clear_saved_runs()
        return CleanupRunsResponse(
            **summary,
            message="Corridas web anteriores eliminadas correctamente.",
        )

    return app


def main() -> int:
    """Levanta el servidor local de desarrollo."""

    try:
        import uvicorn
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Instala 'requirements-web.txt' para ejecutar la API web.") from exc

    uvicorn.run("academic_consolidator.interfaces.web.app:create_app", factory=True, host="127.0.0.1", port=8000)
    return 0


def _extract_metric(summary_rows: list[dict[str, Any]], indicator: str) -> int:
    for row in summary_rows:
        if row.get("indicador") == indicator:
            return int(row.get("valor", 0))
    return 0


def _build_web_run_response(result) -> object:
    try:
        from academic_consolidator.interfaces.web.schemas import WebRunResponse
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Instala 'requirements-web.txt' para habilitar la API web.") from exc

    summary_rows = result.analysis.artifacts.summary_rows.fillna("").to_dict(orient="records")
    issues_rows = result.analysis.artifacts.issues.fillna("").to_dict(orient="records")
    return WebRunResponse(
        run_id=result.run_id,
        input_dir=str(result.input_dir),
        output_path=str(result.output_path),
        download_url=f"/api/v1/analysis/runs/{result.run_id}/report",
        files_detected=len(result.analysis.loaded_items),
        files_processed=sum(1 for item in result.analysis.loaded_items if not item.dataframe.empty),
        students_analyzed=_extract_metric(summary_rows, "estudiantes_analizados"),
        subject_alerts=_extract_metric(summary_rows, "alertas_por_asignatura"),
        issues_count=len(issues_rows),
        summary_rows=summary_rows,
        issues=issues_rows,
    )


try:  # pragma: no cover
    app = create_app()
except RuntimeError:  # pragma: no cover
    app = None


if __name__ == "__main__":
    raise SystemExit(main())
