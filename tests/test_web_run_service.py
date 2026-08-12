"""Pruebas de corridas web sin depender de FastAPI."""

from __future__ import annotations

import shutil
import unittest
from pathlib import Path

from academic_consolidator.application.dto import UploadedInputFile
from academic_consolidator.application.services.web_run_service import WebRunService
from academic_consolidator.infrastructure.storage.run_workspace import prepare_report_filename


class WebRunServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base_dir = Path(__file__).resolve().parents[1] / "data" / "web_runs"
        if self.base_dir.exists():
            shutil.rmtree(self.base_dir)

    def tearDown(self) -> None:
        if self.base_dir.exists():
            shutil.rmtree(self.base_dir)

    def test_prepare_report_filename_normalizes_extension(self) -> None:
        self.assertEqual(prepare_report_filename("reporte final"), "reporte_final.xlsx")
        self.assertEqual(prepare_report_filename("resumen.xlsx"), "resumen.xlsx")
        self.assertEqual(prepare_report_filename(""), "reporte_academico_web.xlsx")

    def test_run_uploaded_files_creates_manifest_and_report(self) -> None:
        service = WebRunService()
        result = service.run_uploaded_files(
            [
                UploadedInputFile(
                    original_name="curso_8a.csv",
                    content=(
                        "CODIGO,ESTUDIANTE,MAT,ING,DEF\n"
                        "3001,Camila Torres,4.9,4.8,4.85\n"
                        "3002,Julian Rojas,2.4,3.2,3.1\n"
                    ).encode("utf-8"),
                )
            ],
            report_name="reporte_web",
        )

        manifest = service.load_manifest(result.run_id)
        self.assertTrue(result.output_path.exists())
        self.assertEqual(manifest["run_id"], result.run_id)
        self.assertEqual(manifest["files_detected"], 1)
        self.assertEqual(manifest["students_analyzed"], 2)
        self.assertEqual(service.get_report_path(result.run_id), result.output_path)

    def test_run_uploaded_files_ignores_exact_duplicate_uploads(self) -> None:
        service = WebRunService()
        csv_bytes = (
            "CODIGO,ESTUDIANTE,MAT,ING,DEF\n"
            "3001,Camila Torres,4.9,4.8,4.85\n"
            "3002,Julian Rojas,2.4,3.2,3.1\n"
        ).encode("utf-8")

        result = service.run_uploaded_files(
            [
                UploadedInputFile(original_name="curso_8a.csv", content=csv_bytes),
                UploadedInputFile(original_name="curso_8a_copia.csv", content=csv_bytes),
            ],
            report_name="reporte_web",
        )

        manifest = service.load_manifest(result.run_id)
        input_files = sorted(path.name for path in (self.base_dir / result.run_id / "input").iterdir())
        self.assertEqual(input_files, ["curso_8a.csv"])
        self.assertEqual(manifest["files_detected"], 1)
        self.assertEqual(manifest["students_analyzed"], 2)

    def test_clear_saved_runs_removes_previous_web_artifacts(self) -> None:
        service = WebRunService()
        service.run_uploaded_files(
            [
                UploadedInputFile(
                    original_name="curso_8a.csv",
                    content=(
                        "CODIGO,ESTUDIANTE,MAT,ING,DEF\n"
                        "3001,Camila Torres,4.9,4.8,4.85\n"
                    ).encode("utf-8"),
                )
            ],
            report_name="reporte_web",
        )

        summary = service.clear_saved_runs()

        self.assertEqual(summary["removed_run_dirs"], 1)
        self.assertEqual(summary["removed_output_dirs"], 1)
        self.assertFalse(any((self.base_dir).glob("run_*")))


if __name__ == "__main__":
    unittest.main()
