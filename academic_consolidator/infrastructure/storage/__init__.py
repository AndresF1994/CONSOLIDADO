"""Persistencia ligera para corridas web."""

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

__all__ = [
    "RunWorkspace",
    "build_manifest_payload",
    "clear_web_runs_storage",
    "ensure_web_directories",
    "prepare_report_filename",
    "prepare_run_workspace",
    "read_manifest",
    "resolve_report_path",
    "save_uploaded_files",
    "write_manifest",
]
