"""Pruebas basicas para el parser PDF->CSV."""

from __future__ import annotations

import unittest

from pathlib import Path

from pdf_csv_consolidator.exporter import (
    ConsolidatedSection,
    PageSnapshot,
    ParsedPdfRow,
    PdfMetadata,
    _extract_subject_columns,
    _is_new_section,
    _looks_like_summary_line,
    _parse_tabular_row,
    _resolve_subject_columns_for_lines,
    _search_metadata,
    _should_skip_line,
    build_output_name,
    build_dataframe,
    clean_rows,
    validate_rows,
)


class PdfCsvExporterTests(unittest.TestCase):
    def test_extract_subject_columns_from_header(self) -> None:
        header = [
            "NO.",
            "CÓDIGO",
            "ESTUDIANTE",
            "FIS11",
            "SOC11",
            "COMP11",
            "DEF.",
            "RANK.",
        ]
        self.assertEqual(_extract_subject_columns(header), ["FIS11", "SOC11", "COMP11"])

    def test_summary_and_legend_lines_are_detected(self) -> None:
        self.assertTrue(_looks_like_summary_line("3.5 4.1 4.3 4.3 4.4 4.1 4.2 4.043"))
        self.assertTrue(_should_skip_line("FIS11: CIENCIAS NATURALES - FISICA"))
        self.assertTrue(_should_skip_line("Curso: 11.B Director: ANDRES Periodo: 2026 - 1"))

    def test_validate_rows_discards_corrupt_numeric_values(self) -> None:
        row = ParsedPdfRow(
            numero="1",
            codigo="1101",
            estudiante="PEREZ GOMEZ ANA MARIA",
            materias={"FIS11": "4.5", "SOC11": "ERROR"},
            definitiva="4.2",
            rank="1",
            source="unit-test",
        )
        valid_rows, warnings = validate_rows([row], ["FIS11", "SOC11"])
        self.assertEqual(valid_rows, [])
        self.assertEqual(len(warnings), 1)

    def test_clean_rows_preserves_compound_names_and_deduplicates(self) -> None:
        rows = [
            ParsedPdfRow(
                numero="1",
                codigo="1101",
                estudiante="ORTEGA   DE LA CRUZ   DANIEL ALEJANDRO",
                materias={"FIS11": "2.9"},
                definitiva="3.592",
                rank="32",
                source="unit-test",
            ),
            ParsedPdfRow(
                numero="1",
                codigo="1101",
                estudiante="ORTEGA DE LA CRUZ DANIEL ALEJANDRO",
                materias={"FIS11": "2.9"},
                definitiva="3.592",
                rank="32",
                source="unit-test",
            ),
        ]
        cleaned_rows, warnings = clean_rows(rows, ["FIS11"])
        self.assertEqual(len(cleaned_rows), 1)
        self.assertEqual(cleaned_rows[0].estudiante, "ORTEGA DE LA CRUZ DANIEL ALEJANDRO")
        self.assertEqual(len(warnings), 1)

    def test_parse_tabular_row_keeps_compound_name(self) -> None:
        parsed = _parse_tabular_row(
            ["34", "1108022303", "ORTEGA DE LA CRUZ DANIEL ALEJANDRO", "2.9", "3.4", "3.592", "32"],
            ["FIS11", "SOC11"],
            "unit-test",
        )
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.estudiante, "ORTEGA DE LA CRUZ DANIEL ALEJANDRO")
        self.assertEqual(parsed.materias["FIS11"], "2.9")
        self.assertEqual(parsed.rank, "32")

    def test_build_dataframe_uses_expected_columns(self) -> None:
        metadata = PdfMetadata(curso="11.B", director="ANDRES", periodo="2026 - 1")
        rows = [
            ParsedPdfRow(
                numero="1",
                codigo="1101",
                estudiante="CASAÑAS VARGAS ZAIRA SELENA",
                materias={"FIS11": "4.7", "SOC11": "4.6"},
                definitiva="4.667",
                rank="2",
                source="unit-test",
            )
        ]
        dataframe = build_dataframe(metadata, rows, ["FIS11", "SOC11"])
        self.assertEqual(
            list(dataframe.columns),
            ["curso", "director", "periodo", "numero", "codigo", "estudiante", "FIS11", "SOC11", "definitiva", "rank"],
        )
        self.assertEqual(dataframe.iloc[0]["estudiante"], "CASAÑAS VARGAS ZAIRA SELENA")

    def test_new_section_is_detected_when_course_changes(self) -> None:
        current = PdfMetadata(curso="10A", director="RICARDO", periodo="2026 - 2")
        next_meta = PdfMetadata(curso="10B", director="RICARDO", periodo="2026 - 2")
        self.assertTrue(_is_new_section(current, next_meta, "Curso: 10.B Director: RICARDO Periodo: 2026 - 2"))

    def test_output_name_uses_course_and_disambiguates_duplicates(self) -> None:
        section = ConsolidatedSection(
            source_pdf=Path("consolidados.pdf"),
            section_index=1,
            metadata=PdfMetadata(curso="11.B", director="", periodo=""),
            pages=[PageSnapshot(page_number=1, text="", tables=[])],
        )
        used_names: dict[str, int] = {}
        self.assertEqual(build_output_name(section, used_names), "11_B.csv")
        self.assertEqual(build_output_name(section, used_names), "11_B_2.csv")

    def test_search_metadata_reads_single_line_header(self) -> None:
        header = "Curso: 1.A Director: YULI TATIANA RUIZ MUÑOZ Período: 2026 - 2"
        self.assertEqual(_search_metadata(header, "CURSO"), "1.A")
        self.assertEqual(_search_metadata(header, "DIRECTOR"), "YULI TATIANA RUIZ MUÑOZ")
        self.assertEqual(_search_metadata(header, "PER[IÍ]ODO"), "2026 - 2")

    def test_resolve_subject_columns_trims_when_rows_have_one_less_grade(self) -> None:
        subject_columns = ["FIS10", "SOC10", "COMP10", "ART10", "EFI10", "ERE10", "EMP10", "FIL10", "CAS10", "ING10", "MAT10", "TEI10"]
        lines = [
            "1 1112101169 FLOREZ PAZ MARIANA 4.7 4.4 4.9 4.4 4.3 4.6 3.8 4.7 4.7 4.4 4.3 4.473 1",
            "2 1108012401 FERNANDEZ SOTOMAYOR JUAN DAVID 4.8 4.3 4.9 4.6 4.0 5.0 3.3 4.1 4.8 4.5 3.5 4.345 2",
        ]
        resolved = _resolve_subject_columns_for_lines(lines, subject_columns)
        self.assertEqual(len(resolved), 11)
        self.assertEqual(resolved[-1], "MAT10")


if __name__ == "__main__":
    unittest.main()
