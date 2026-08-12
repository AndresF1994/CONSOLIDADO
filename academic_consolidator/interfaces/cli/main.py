"""CLI principal del proyecto."""

from __future__ import annotations

import argparse
from pathlib import Path

from academic_consolidator.application.dto import AnalysisRequest
from academic_consolidator.application.use_cases.run_report_pipeline import run_report_pipeline
from academic_consolidator.infrastructure.settings import DEFAULT_INPUT_DIR, DEFAULT_OUTPUT_PATH


def build_parser() -> argparse.ArgumentParser:
    """Configura los argumentos del CLI."""

    parser = argparse.ArgumentParser(
        prog="academic_consolidator",
        description="Analiza consolidados academicos y genera reportes en Excel.",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=DEFAULT_INPUT_DIR,
        help="Carpeta con archivos CSV, XLSX, XLS o PDF.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Ruta del archivo Excel de salida.",
    )
    parser.add_argument(
        "--no-export",
        action="store_true",
        help="Ejecuta el analisis sin escribir el archivo Excel final.",
    )
    return parser


def main() -> int:
    """Punto de entrada principal."""

    parser = build_parser()
    args = parser.parse_args()

    response = run_report_pipeline(
        AnalysisRequest(
            input_dir=args.input_dir,
            output_path=args.output,
            export_report=not args.no_export,
        )
    )

    if response.report_path is not None:
        print(f"Reporte generado en: {response.report_path}")
    else:
        print("Analisis ejecutado sin exportacion de reporte.")

    if not response.artifacts.issues.empty:
        print("Se registraron incidencias. Revisa la hoja 'resumen_general' o la respuesta de la API.")
    return 0
