"""Compatibilidad para importaciones historicas del cargador."""

from academic_consolidator.infrastructure.loaders.consolidated_loader import (
    ConsolidatedFileError,
    discover_input_files,
    load_csv_file,
    load_excel_file,
    load_input_files,
    load_pdf_placeholder,
)

__all__ = [
    "ConsolidatedFileError",
    "discover_input_files",
    "load_csv_file",
    "load_excel_file",
    "load_input_files",
    "load_pdf_placeholder",
]
