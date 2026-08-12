"""CLI del proyecto de conversion de PDF a CSV."""

from __future__ import annotations

import argparse
from pathlib import Path

from pdf_csv_consolidator.exporter import process_folder


def build_parser() -> argparse.ArgumentParser:
    """Construye el parser del convertidor PDF a CSV."""

    parser = argparse.ArgumentParser(
        prog="pdf_csv_consolidator",
        description="Convierte PDFs de consolidado en archivos CSV independientes por consolidado detectado.",
    )
    parser.add_argument(
        "--input-dir",
        "--input_dir",
        type=Path,
        required=True,
        help="Carpeta con los PDFs origen.",
    )
    parser.add_argument(
        "--output-dir",
        "--output_dir",
        type=Path,
        required=True,
        help="Carpeta destino donde se genera exactamente un CSV por cada consolidado detectado.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Activa logging detallado y preview de filas.",
    )
    return parser


def main() -> int:
    """Punto de entrada principal del convertidor."""

    parser = build_parser()
    args = parser.parse_args()
    summary = process_folder(args.input_dir.resolve(), args.output_dir.resolve(), debug=args.debug)
    print(
        "Conversion PDF->CSV completada. "
        f"PDFs exitosos: {summary.successful_pdfs} | "
        f"PDFs con error: {summary.failed_pdfs} | "
        f"CSVs generados: {summary.total_csvs_generated} | "
        f"Filas exportadas: {summary.total_rows_exported}"
    )
    return 0
