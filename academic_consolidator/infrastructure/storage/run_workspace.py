"""Utilidades de almacenamiento para corridas iniciadas desde la web."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from academic_consolidator.application.dto import AnalysisResponse, UploadedInputFile
from academic_consolidator.infrastructure.settings import WEB_RUNS_DIR, WEB_RUNS_OUTPUT_DIR, WEB_RUNS_UPLOAD_DIR


@dataclass(slots=True)
class RunWorkspace:
    """Rutas base de una corrida web."""

    run_id: str
    source_root: Path
    input_dir: Path
    output_dir: Path
    manifest_path: Path


def ensure_web_directories() -> None:
    """Crea la estructura base requerida para corridas web."""

    WEB_RUNS_DIR.mkdir(parents=True, exist_ok=True)
    WEB_RUNS_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    WEB_RUNS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def prepare_run_workspace(run_id: str | None = None) -> RunWorkspace:
    """Prepara la estructura de carpetas para una nueva corrida."""

    ensure_web_directories()
    current_run_id = run_id or _generate_run_id()
    source_root = WEB_RUNS_DIR / current_run_id
    input_dir = source_root / "input"
    output_dir = WEB_RUNS_OUTPUT_DIR / current_run_id
    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    return RunWorkspace(
        run_id=current_run_id,
        source_root=source_root,
        input_dir=input_dir,
        output_dir=output_dir,
        manifest_path=source_root / "manifest.json",
    )


def save_uploaded_files(target_dir: Path, files: list[UploadedInputFile]) -> list[Path]:
    """Guarda archivos subidos preservando nombres y omitiendo duplicados binarios exactos."""

    target_dir.mkdir(parents=True, exist_ok=True)
    saved_paths: list[Path] = []
    used_names: dict[str, int] = {}
    seen_hashes: set[str] = set()
    for uploaded_file in files:
        content_hash = hashlib.sha256(uploaded_file.content).hexdigest()
        if content_hash in seen_hashes:
            continue
        seen_hashes.add(content_hash)
        safe_name = _deduplicate_name(_sanitize_filename(uploaded_file.original_name), used_names)
        output_path = target_dir / safe_name
        output_path.write_bytes(uploaded_file.content)
        saved_paths.append(output_path)
    return saved_paths


def prepare_report_filename(report_name: str | None) -> str:
    """Devuelve un nombre de reporte seguro con extension xlsx."""

    if not report_name or not report_name.strip():
        return "reporte_academico_web.xlsx"

    clean_name = re.sub(r"[^A-Za-z0-9._-]+", "_", report_name.strip()).strip("._")
    if not clean_name:
        clean_name = "reporte_academico_web"
    if not clean_name.lower().endswith(".xlsx"):
        clean_name = f"{clean_name}.xlsx"
    return clean_name


def build_manifest_payload(
    run_id: str,
    input_dir: Path,
    output_path: Path,
    analysis: AnalysisResponse,
) -> dict[str, object]:
    """Construye el manifiesto serializable de una corrida web."""

    summary_rows = analysis.artifacts.summary_rows.fillna("").to_dict(orient="records")
    issues_rows = analysis.artifacts.issues.fillna("").to_dict(orient="records")
    files_processed = sum(1 for item in analysis.loaded_items if not item.dataframe.empty)
    return {
        "run_id": run_id,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "input_dir": str(input_dir.resolve()),
        "output_path": str(output_path.resolve()),
        "download_url": f"/api/v1/analysis/runs/{run_id}/report",
        "files_detected": len(analysis.loaded_items),
        "files_processed": files_processed,
        "students_analyzed": _extract_metric(summary_rows, "estudiantes_analizados"),
        "subject_alerts": _extract_metric(summary_rows, "alertas_por_asignatura"),
        "issues_count": len(issues_rows),
        "summary_rows": summary_rows,
        "issues": issues_rows,
    }


def write_manifest(manifest_path: Path, payload: dict[str, object]) -> Path:
    """Persiste un manifiesto JSON auditable."""

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")
    return manifest_path


def read_manifest(run_id: str) -> dict[str, object]:
    """Lee el manifiesto asociado a una corrida."""

    manifest_path = WEB_RUNS_DIR / run_id / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"No existe el manifiesto para la corrida '{run_id}'.")
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def resolve_report_path(run_id: str) -> Path:
    """Resuelve el archivo Excel generado para una corrida."""

    output_dir = WEB_RUNS_OUTPUT_DIR / run_id
    if not output_dir.exists():
        raise FileNotFoundError(f"No existe salida registrada para la corrida '{run_id}'.")

    reports = sorted(path for path in output_dir.iterdir() if path.is_file() and path.suffix.lower() == ".xlsx")
    if not reports:
        raise FileNotFoundError(f"No se encontro un reporte Excel para la corrida '{run_id}'.")
    return reports[0]


def clear_web_runs_storage() -> dict[str, int]:
    """Elimina artefactos de corridas web previas dentro del directorio permitido."""

    ensure_web_directories()

    removed_run_dirs = 0
    removed_output_dirs = 0
    removed_upload_files = 0

    for path in sorted(WEB_RUNS_DIR.iterdir()):
        if not path.is_dir():
            continue
        if path.name in {"outputs", "uploads"}:
            continue
        if path.name.startswith("run_"):
            shutil.rmtree(path, ignore_errors=True)
            removed_run_dirs += 1

    for path in sorted(WEB_RUNS_OUTPUT_DIR.iterdir()):
        if not path.is_dir():
            continue
        shutil.rmtree(path, ignore_errors=True)
        removed_output_dirs += 1

    for path in sorted(WEB_RUNS_UPLOAD_DIR.iterdir()):
        if not path.is_file():
            continue
        path.unlink(missing_ok=True)
        removed_upload_files += 1

    return {
        "removed_run_dirs": removed_run_dirs,
        "removed_output_dirs": removed_output_dirs,
        "removed_upload_files": removed_upload_files,
    }


def _sanitize_filename(name: str) -> str:
    raw_name = Path(name or "archivo").name
    if not raw_name:
        raw_name = "archivo"
    sanitized = re.sub(r"[^A-Za-z0-9._-]+", "_", raw_name).strip("._")
    return sanitized or "archivo"


def _deduplicate_name(name: str, used_names: dict[str, int]) -> str:
    stem = Path(name).stem or "archivo"
    suffix = Path(name).suffix
    count = used_names.get(name, 0) + 1
    used_names[name] = count
    if count == 1:
        return name
    return f"{stem}_{count}{suffix}"


def _generate_run_id() -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"run_{timestamp}_{uuid4().hex[:8]}"


def _extract_metric(summary_rows: list[dict[str, object]], indicator: str) -> int:
    for row in summary_rows:
        if row.get("indicador") == indicator:
            return int(row.get("valor", 0))
    return 0
