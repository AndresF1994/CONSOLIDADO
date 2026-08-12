"""Pruebas del pipeline principal reestructurado."""

from __future__ import annotations

import csv
import shutil
import unittest
from pathlib import Path

from academic_consolidator.application.dto import AnalysisRequest
from academic_consolidator.application.use_cases.run_report_pipeline import run_report_pipeline


class ReportServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base_dir = Path(__file__).resolve().parent / ".tmp" / self._testMethodName
        if self.base_dir.exists():
            shutil.rmtree(self.base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        if self.base_dir.exists():
            shutil.rmtree(self.base_dir)

    def test_pipeline_builds_expected_alerts_and_levels(self) -> None:
        input_dir = self.base_dir / "input"
        input_dir.mkdir()

        with (input_dir / "curso_9a.csv").open("w", encoding="utf-8", newline="") as handler:
            writer = csv.writer(handler)
            writer.writerow(["CODIGO", "ESTUDIANTE", "MAT", "ING", "DEF"])
            writer.writerow(["1001", "Ana Perez", "4.8", "4.6", "4.7"])
            writer.writerow(["1002", "Luis Gomez", "2.4", "3.0", "3.2"])

        response = run_report_pipeline(
            AnalysisRequest(
                input_dir=input_dir,
                output_path=self.base_dir / "reporte.xlsx",
                export_report=False,
            )
        )

        superior_frame = response.artifacts.level_frames["superior"]
        bajo_frame = response.artifacts.level_frames["bajo"]
        alertas_frame = response.artifacts.subject_alerts

        self.assertEqual(len(superior_frame.index), 1)
        self.assertEqual(len(bajo_frame.index), 1)
        self.assertEqual(len(alertas_frame.index), 2)
        self.assertEqual(sorted(alertas_frame["tipo_alerta"].tolist()), ["bajo", "critico"])
        self.assertIsNone(response.report_path)

    def test_pipeline_can_export_excel_report(self) -> None:
        input_dir = self.base_dir / "input"
        input_dir.mkdir()

        with (input_dir / "curso_10b.csv").open("w", encoding="utf-8", newline="") as handler:
            writer = csv.writer(handler)
            writer.writerow(["CODIGO", "ESTUDIANTE", "SOC", "DEF"])
            writer.writerow(["2001", "Maria Ruiz", "4.1", "4.1"])

        output_path = self.base_dir / "reportes" / "reporte.xlsx"
        response = run_report_pipeline(
            AnalysisRequest(
                input_dir=input_dir,
                output_path=output_path,
                export_report=True,
            )
        )

        self.assertEqual(response.report_path, output_path.resolve())
        self.assertTrue(output_path.exists())


if __name__ == "__main__":
    unittest.main()
