"""Extraccion robusta de consolidados PDF a CSV independientes por archivo."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from academic_consolidator.utils import clean_line, normalize_header

LOGGER = logging.getLogger(__name__)

LEGEND_PATTERN = re.compile(r"^[A-Z]{2,}\d{1,2}\s*:", re.IGNORECASE)
SUBJECT_CODE_PATTERN = re.compile(r"^[A-Z]{2,}\d{1,2}$")
NUMBER_PATTERN = re.compile(r"^\d+(?:[.,]\d+)?$")
ROW_PATTERN_TEMPLATE = r"^\s*(?P<numero>\d+)\s+(?P<codigo>\S+)\s+(?P<estudiante>.+?)\s+(?P<notas>(?:\d+(?:[.,]\d+)?\s+){{{subject_count}}})(?P<definitiva>\d+(?:[.,]\d+)?)\s+(?P<rank>\d+)\s*$"


class PdfExtractionError(Exception):
    """Error controlado cuando no es posible extraer filas confiables de un PDF."""


@dataclass(slots=True)
class PdfMetadata:
    """Metadatos superiores del consolidado."""

    curso: str
    director: str
    periodo: str


@dataclass(slots=True)
class ParsedPdfRow:
    """Fila intermedia validada antes de construir el dataframe final."""

    numero: str
    codigo: str
    estudiante: str
    materias: dict[str, str]
    definitiva: str
    rank: str
    source: str


@dataclass(slots=True)
class ProcessSummary:
    """Resumen de ejecucion para un lote de PDFs."""

    successful_pdfs: int
    failed_pdfs: int
    total_csvs_generated: int
    total_rows_exported: int


@dataclass(slots=True)
class RowExtractionResult:
    """Resultado bruto de extraccion antes del armado del dataframe."""

    rows: list[ParsedPdfRow]
    subject_columns: list[str]
    discarded_rows: int
    warnings: list[str]
    strategy: str


@dataclass(slots=True)
class PageSnapshot:
    """Representa una pagina ya extraida del PDF."""

    page_number: int
    text: str
    tables: list[list[list[Any]]]


@dataclass(slots=True)
class ConsolidatedSection:
    """Bloque de un consolidado individual dentro de un PDF."""

    source_pdf: Path
    section_index: int
    metadata: PdfMetadata
    pages: list[PageSnapshot]


def process_folder(input_dir: Path, output_dir: Path, debug: bool = False) -> ProcessSummary:
    """Procesa todos los PDFs de una carpeta y genera un CSV por cada archivo."""

    logger = _configure_logging(debug)
    input_dir = input_dir.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    pdf_files = sorted(path for path in input_dir.iterdir() if path.is_file() and path.suffix.lower() == ".pdf")
    if not pdf_files:
        raise FileNotFoundError(f"No se encontraron archivos PDF en: {input_dir}")

    successful_pdfs = 0
    failed_pdfs = 0
    total_csvs_generated = 0
    total_rows_exported = 0

    for pdf_path in pdf_files:
        try:
            dataframes = process_pdf(pdf_path, output_dir, logger=logger, debug=debug)
            successful_pdfs += 1
            total_csvs_generated += len(dataframes)
            total_rows_exported += sum(len(dataframe) for dataframe in dataframes)
        except Exception as exc:
            failed_pdfs += 1
            logger.error("Error procesando '%s': %s", pdf_path.name, exc)

    logger.info(
        "Resumen final: PDFs exitosos=%s | PDFs con error=%s | CSVs generados=%s | total de filas exportadas=%s",
        successful_pdfs,
        failed_pdfs,
        total_csvs_generated,
        total_rows_exported,
    )
    return ProcessSummary(successful_pdfs, failed_pdfs, total_csvs_generated, total_rows_exported)


def process_pdf(pdf_path: Path, output_dir: Path, logger: logging.Logger | None = None, debug: bool = False) -> list[pd.DataFrame]:
    """Procesa un PDF individual y guarda un CSV por cada consolidado detectado."""

    logger = logger or LOGGER
    logger.info("Procesando PDF: %s", pdf_path.name)
    sections = split_pdf_into_sections(pdf_path)
    if not sections:
        raise PdfExtractionError(f"No se detectaron consolidados dentro de '{pdf_path.name}'.")

    dataframes: list[pd.DataFrame] = []
    used_names: dict[str, int] = {}
    for section in sections:
        extraction = extract_rows(section, logger=logger, debug=debug)
        cleaned_rows, clean_warnings = clean_rows(extraction.rows, extraction.subject_columns)
        valid_rows, validation_warnings = validate_rows(cleaned_rows, extraction.subject_columns)

        warnings = [*extraction.warnings, *clean_warnings, *validation_warnings]
        for warning in warnings:
            logger.warning("%s | %s | %s", pdf_path.name, section.metadata.curso or f"seccion_{section.section_index}", warning)

        dataframe = build_dataframe(section.metadata, valid_rows, extraction.subject_columns)
        if dataframe.empty:
            raise PdfExtractionError(
                f"No se obtuvieron filas validas para exportar en '{pdf_path.name}' para el curso '{section.metadata.curso}'."
            )

        output_name = build_output_name(section, used_names)
        save_csv(dataframe, output_dir / output_name)
        logger.info(
            "Seccion procesada: %s | curso=%s | estrategia=%s | filas extraidas=%s | filas descartadas=%s | exportadas=%s | salida=%s",
            pdf_path.name,
            section.metadata.curso,
            extraction.strategy,
            len(extraction.rows),
            extraction.discarded_rows + len(cleaned_rows) - len(valid_rows),
            len(dataframe),
            output_name,
        )

        if debug:
            logger.debug("Preview de '%s' [%s]:\n%s", pdf_path.name, section.metadata.curso, preview_dataframe(dataframe))

        dataframes.append(dataframe)

    return dataframes


def split_pdf_into_sections(pdf_path: Path) -> list[ConsolidatedSection]:
    """Divide un PDF en bloques, uno por consolidado detectado."""

    pdfplumber = _import_pdfplumber()
    page_snapshots: list[PageSnapshot] = []
    with pdfplumber.open(pdf_path) as pdf:
        table_settings = {
            "vertical_strategy": "text",
            "horizontal_strategy": "text",
            "intersection_y_tolerance": 8,
            "snap_tolerance": 3,
        }
        for page_number, page in enumerate(pdf.pages, start=1):
            page_snapshots.append(
                PageSnapshot(
                    page_number=page_number,
                    text=page.extract_text() or "",
                    tables=page.extract_tables(table_settings=table_settings) or [],
                )
            )

    sections: list[ConsolidatedSection] = []
    current_pages: list[PageSnapshot] = []
    current_metadata: PdfMetadata | None = None

    for page in page_snapshots:
        page_metadata = extract_metadata_from_text(page.text, pdf_path)
        starts_new_section = current_metadata is None or _is_new_section(current_metadata, page_metadata, page.text)
        if starts_new_section and current_pages:
            sections.append(
                ConsolidatedSection(
                    source_pdf=pdf_path,
                    section_index=len(sections) + 1,
                    metadata=current_metadata or PdfMetadata(pdf_path.stem, "", ""),
                    pages=current_pages,
                )
            )
            current_pages = []

        current_metadata = page_metadata if starts_new_section or current_metadata is None else current_metadata
        current_pages.append(page)

    if current_pages:
        sections.append(
            ConsolidatedSection(
                source_pdf=pdf_path,
                section_index=len(sections) + 1,
                metadata=current_metadata or PdfMetadata(pdf_path.stem, "", ""),
                pages=current_pages,
            )
        )

    return sections


def extract_metadata_from_text(text: str, pdf_path: Path) -> PdfMetadata:
    """Extrae curso, director y periodo desde un bloque de texto."""

    lines = _split_text_lines(text)
    joined_text = "\n".join(lines)
    header_line = next((line for line in lines if "CURSO:" in normalize_header(line)), joined_text)
    curso = _search_metadata(joined_text, "CURSO")
    director = _search_metadata(header_line, "DIRECTOR") or _search_metadata(joined_text, "DIRECTOR")
    periodo = _search_metadata(header_line, "PER[IÍ]ODO") or _search_metadata(joined_text, "PER[IÍ]ODO")
    return PdfMetadata(curso=curso or pdf_path.stem, director=director or "", periodo=periodo or "")


def extract_rows(section: ConsolidatedSection, logger: logging.Logger | None = None, debug: bool = False) -> RowExtractionResult:
    """Extrae filas de estudiantes usando tabla y fallback linea por linea."""

    logger = logger or LOGGER

    table_result = _extract_rows_from_tables(section, logger=logger, debug=debug)
    line_result = _extract_rows_from_lines(section, logger=logger, debug=debug)

    if _prefer_line_result(table_result, line_result):
        if table_result.rows:
            logger.info(
                "Usando fallback por lineas en '%s' [%s] por mejor calidad de salida.",
                section.source_pdf.name,
                section.metadata.curso,
            )
        return line_result

    if table_result.rows:
        return table_result

    if line_result.rows:
        logger.info(
            "Sin filas confiables por tabla en '%s' [%s]; activando fallback por lineas.",
            section.source_pdf.name,
            section.metadata.curso,
        )
        return line_result

    raise PdfExtractionError(
        f"No fue posible extraer filas desde '{section.source_pdf.name}' para el curso '{section.metadata.curso}' con ninguna estrategia."
    )


def clean_rows(rows: list[ParsedPdfRow], subject_columns: list[str]) -> tuple[list[ParsedPdfRow], list[str]]:
    """Limpia ruido remanente y descarta duplicados exactos por pagina."""

    cleaned: list[ParsedPdfRow] = []
    warnings: list[str] = []
    seen_keys: set[tuple[str, str, str]] = set()

    for row in rows:
        estudiante = re.sub(r"\s+", " ", row.estudiante).strip(" -")
        if not estudiante:
            warnings.append(f"Fila descartada por nombre vacio. Numero={row.numero} codigo={row.codigo}")
            continue

        materias = {subject: row.materias.get(subject, "").strip() for subject in subject_columns}
        row_key = (row.numero, row.codigo.strip(), estudiante.upper())
        if row_key in seen_keys:
            warnings.append(f"Fila duplicada descartada. Numero={row.numero} codigo={row.codigo}")
            continue

        seen_keys.add(row_key)
        cleaned.append(
            ParsedPdfRow(
                numero=row.numero.strip(),
                codigo=row.codigo.strip(),
                estudiante=estudiante,
                materias=materias,
                definitiva=row.definitiva.strip(),
                rank=row.rank.strip(),
                source=row.source,
            )
        )

    return cleaned, warnings


def validate_rows(rows: list[ParsedPdfRow], subject_columns: list[str]) -> tuple[list[ParsedPdfRow], list[str]]:
    """Valida que cada fila tenga identificadores y cantidad numerica consistente."""

    valid_rows: list[ParsedPdfRow] = []
    warnings: list[str] = []

    for row in rows:
        if not row.numero.isdigit():
            warnings.append(f"Fila descartada: numero invalido en codigo={row.codigo} fuente={row.source}")
            continue
        if not row.codigo:
            warnings.append(f"Fila descartada: codigo vacio en numero={row.numero} fuente={row.source}")
            continue
        if not row.estudiante:
            warnings.append(f"Fila descartada: estudiante vacio en numero={row.numero} fuente={row.source}")
            continue

        numeric_values = [row.materias.get(subject, "") for subject in subject_columns]
        numeric_values.extend([row.definitiva, row.rank])
        if len(numeric_values) != len(subject_columns) + 2:
            warnings.append(f"Fila descartada: cantidad de columnas numericas inconsistente en numero={row.numero}")
            continue
        if any(not NUMBER_PATTERN.fullmatch(value) for value in numeric_values[:-1]):
            warnings.append(f"Fila descartada: nota no numerica en numero={row.numero} codigo={row.codigo}")
            continue
        if not row.rank.isdigit():
            warnings.append(f"Fila descartada: rank invalido en numero={row.numero} codigo={row.codigo}")
            continue

        valid_rows.append(row)

    return valid_rows, warnings


def build_dataframe(metadata: PdfMetadata, rows: list[ParsedPdfRow], subject_columns: list[str]) -> pd.DataFrame:
    """Construye el dataframe final listo para exportacion CSV."""

    records: list[dict[str, str]] = []
    for row in rows:
        record: dict[str, str] = {
            "curso": metadata.curso,
            "director": metadata.director,
            "periodo": metadata.periodo,
            "numero": row.numero,
            "codigo": row.codigo,
            "estudiante": row.estudiante,
        }
        for subject in subject_columns:
            record[subject] = row.materias.get(subject, "")
        record["definitiva"] = row.definitiva
        record["rank"] = row.rank
        records.append(record)

    ordered_columns = ["curso", "director", "periodo", "numero", "codigo", "estudiante", *subject_columns, "definitiva", "rank"]
    return pd.DataFrame(records, columns=ordered_columns)


def save_csv(dataframe: pd.DataFrame, output_path: Path) -> None:
    """Guarda un dataframe en CSV UTF-8 sin mezclar informacion de otros PDFs."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    dataframe.to_csv(output_path, index=False, encoding="utf-8")


def preview_dataframe(dataframe: pd.DataFrame, limit: int = 5) -> str:
    """Devuelve una vista corta util para debug."""

    if dataframe.empty:
        return "<sin filas>"
    return dataframe.head(limit).to_string(index=False)


def _extract_rows_from_tables(section: ConsolidatedSection, logger: logging.Logger, debug: bool) -> RowExtractionResult:
    parsed_rows: list[ParsedPdfRow] = []
    warnings: list[str] = []
    subject_columns = _extract_subject_columns_from_section(section)
    discarded_rows = 0

    for page in section.pages:
        if debug:
            logger.debug(
                "Pagina %s de '%s' [%s]: %s tabla(s) detectada(s).",
                page.page_number,
                section.source_pdf.name,
                section.metadata.curso,
                len(page.tables),
            )
        for table_index, table in enumerate(page.tables, start=1):
            if not table:
                continue

            header, header_idx = _find_header_row(table)
            if not header:
                continue

            if not subject_columns:
                subject_columns = _extract_subject_columns(header)
            if not subject_columns:
                continue

            for raw_row in table[header_idx + 1 :]:
                if _is_empty_row(raw_row):
                    continue
                row_text = " ".join(clean_line(str(cell or "")) for cell in raw_row if clean_line(str(cell or "")))
                if _should_skip_line(row_text):
                    discarded_rows += 1
                    continue

                parsed = _parse_tabular_row(raw_row, subject_columns, source=f"page={page.page_number},table={table_index}")
                if parsed is None:
                    discarded_rows += 1
                    warnings.append(
                        f"Fila tabular descartada por estructura no confiable en {section.source_pdf.name}: {row_text}"
                    )
                    continue
                parsed_rows.append(parsed)

    return RowExtractionResult(parsed_rows, subject_columns, discarded_rows, warnings, "pdfplumber-table")


def _extract_rows_from_lines(section: ConsolidatedSection, logger: logging.Logger, debug: bool) -> RowExtractionResult:
    text_lines: list[str] = []
    warnings: list[str] = []
    parsed_rows: list[ParsedPdfRow] = []
    discarded_rows = 0

    for page in section.pages:
        page_lines = _split_text_lines(page.text)
        if debug:
            logger.debug(
                "Pagina %s de '%s' [%s]: %s linea(s) en fallback.",
                page.page_number,
                section.source_pdf.name,
                section.metadata.curso,
                len(page_lines),
            )
        text_lines.extend(page_lines)

    header_index, header_line = _find_header_line(text_lines)
    if header_line is None:
        return RowExtractionResult([], [], discarded_rows, ["No se detecto encabezado tabular."], "line-fallback")

    subject_columns = _extract_subject_columns(_split_header_line(header_line))
    if not subject_columns:
        return RowExtractionResult([], [], discarded_rows, ["No se detectaron materias en el encabezado."], "line-fallback")

    subject_columns = _resolve_subject_columns_for_lines(text_lines[header_index + 1 :], subject_columns)
    row_pattern = re.compile(ROW_PATTERN_TEMPLATE.format(subject_count=len(subject_columns)))

    for raw_line in text_lines[header_index + 1 :]:
        line = clean_line(raw_line)
        if not line:
            continue
        if _should_skip_line(line):
            discarded_rows += 1
            continue
        if _looks_like_header(line):
            discarded_rows += 1
            continue

        match = row_pattern.match(re.sub(r"\s+", " ", line))
        if not match:
            discarded_rows += 1
            warnings.append(f"Fila por lineas descartada por patron no confiable: {line}")
            continue

        grades = re.findall(r"\d+(?:[.,]\d+)?", match.group("notas"))
        materias = {subject: grade for subject, grade in zip(subject_columns, grades, strict=False)}
        parsed_rows.append(
            ParsedPdfRow(
                numero=match.group("numero"),
                codigo=match.group("codigo"),
                estudiante=match.group("estudiante"),
                materias=materias,
                definitiva=match.group("definitiva"),
                rank=match.group("rank"),
                source="line-fallback",
            )
        )

    return RowExtractionResult(parsed_rows, subject_columns, discarded_rows, warnings, "line-fallback")


def _find_header_row(table: list[list[Any]]) -> tuple[list[str] | None, int]:
    for index, row in enumerate(table):
        normalized = [normalize_header(clean_line(str(cell or ""))) for cell in row]
        if "ESTUDIANTE" in " ".join(normalized) and any(token.startswith("DEF") for token in normalized):
            return [clean_line(str(cell or "")) for cell in row], index
    return None, -1


def _find_header_line(lines: list[str]) -> tuple[int, str | None]:
    for index, line in enumerate(lines):
        if _looks_like_header(line):
            return index, line
    return -1, None


def _looks_like_header(line: str) -> bool:
    normalized = normalize_header(line)
    return "ESTUDIANTE" in normalized and "DEF" in normalized and ("CODIGO" in normalized or "CÓDIGO" in line)


def _split_header_line(header_line: str) -> list[str]:
    return [token for token in re.split(r"\s{2,}", clean_line(header_line)) if token]


def _extract_subject_columns(header_tokens: list[str]) -> list[str]:
    header_text = " ".join(clean_line(token) for token in header_tokens if clean_line(token))
    return _extract_subject_columns_from_header_text(header_text)


def _parse_tabular_row(raw_row: list[Any], subject_columns: list[str], source: str) -> ParsedPdfRow | None:
    cells = [clean_line(str(cell or "")) for cell in raw_row]
    normalized_cells = [normalize_header(cell).replace(".", "") for cell in cells]
    if any(token == "ESTUDIANTE" for token in normalized_cells):
        return None

    non_empty_cells = [cell for cell in cells if cell]
    required_length = len(subject_columns) + 5
    if len(non_empty_cells) < required_length:
        return None

    numero = non_empty_cells[0]
    codigo = non_empty_cells[1]
    rank = non_empty_cells[-1]
    definitiva = non_empty_cells[-2]
    grade_values = non_empty_cells[-(len(subject_columns) + 2) : -2]
    estudiante_parts = non_empty_cells[2 : -(len(subject_columns) + 2)]
    estudiante = " ".join(estudiante_parts).strip()

    if len(grade_values) != len(subject_columns):
        return None

    return ParsedPdfRow(
        numero=numero,
        codigo=codigo,
        estudiante=estudiante,
        materias={subject: grade for subject, grade in zip(subject_columns, grade_values, strict=False)},
        definitiva=definitiva,
        rank=rank,
        source=source,
    )


def _split_text_lines(text: str) -> list[str]:
    return [line.strip() for line in text.replace("\x0c", "\n").splitlines()]


def _should_skip_line(line: str) -> bool:
    normalized = normalize_header(line)
    if not normalized:
        return True
    if LEGEND_PATTERN.match(normalized):
        return True
    if normalized.startswith("CONSOLIDADO DE VALORACIONES"):
        return True
    if normalized.startswith("CURSO:") or normalized.startswith("DIRECTOR:") or normalized.startswith("PERIODO:"):
        return True
    if normalized.startswith("PROMEDIO") or normalized.startswith("TOTAL"):
        return True
    if _looks_like_summary_line(line):
        return True
    return False


def _looks_like_summary_line(line: str) -> bool:
    compact = re.sub(r"\s+", " ", clean_line(line))
    return bool(re.match(r"^\d+(?:[.,]\d+)?(?:\s+\d+(?:[.,]\d+)?){4,}$", compact))


def _is_empty_row(raw_row: list[Any]) -> bool:
    return not any(clean_line(str(cell or "")) for cell in raw_row)


def _search_metadata(text: str, label: str) -> str:
    match = re.search(
        rf"{label}\s*:\s*(.+?)(?=\s+(?:CURSO|DIRECTOR|PER[IÍ]ODO)\s*:|\r?\n|$)",
        text,
        flags=re.IGNORECASE,
    )
    if not match:
        return ""
    return re.sub(r"\s+", " ", match.group(1)).strip()


def _extract_subject_columns_from_section(section: ConsolidatedSection) -> list[str]:
    for page in section.pages[:2]:
        for line in _split_text_lines(page.text):
            if _looks_like_header(line):
                subjects = _extract_subject_columns_from_header_text(line)
                if subjects:
                    return subjects
    return []


def _extract_subject_columns_from_header_text(header_text: str) -> list[str]:
    normalized = normalize_header(header_text).replace(".", "")
    start = normalized.find("ESTUDIANTE")
    end = normalized.find("DEF")
    if start == -1 or end == -1 or end <= start:
        return []

    segment = normalized[start + len("ESTUDIANTE") : end]
    subjects = re.findall(r"[A-Z]{2,}\d{1,2}", segment)
    return [subject for subject in subjects if SUBJECT_CODE_PATTERN.fullmatch(subject)]


def _resolve_subject_columns_for_lines(candidate_lines: list[str], subject_columns: list[str]) -> list[str]:
    """Ajusta el numero de materias cuando el encabezado y las filas no coinciden exactamente."""

    if len(subject_columns) <= 1:
        return subject_columns

    normalized_lines = [
        re.sub(r"\s+", " ", clean_line(line))
        for line in candidate_lines
        if clean_line(line) and not _should_skip_line(line) and not _looks_like_header(line)
    ]
    if not normalized_lines:
        return subject_columns

    best_count = len(subject_columns)
    best_matches = -1
    min_count = max(1, len(subject_columns) - 2)
    for count in range(len(subject_columns), min_count - 1, -1):
        row_pattern = re.compile(ROW_PATTERN_TEMPLATE.format(subject_count=count))
        matches = sum(1 for line in normalized_lines[:20] if row_pattern.match(line))
        if matches > best_matches:
            best_matches = matches
            best_count = count

    return subject_columns[:best_count]


def _import_pdfplumber() -> Any:
    try:
        import pdfplumber
    except ImportError as exc:  # pragma: no cover
        raise PdfExtractionError(
            "Falta la dependencia 'pdfplumber'. Instala requirements-pdf.txt antes de procesar PDFs."
        ) from exc
    return pdfplumber


def _configure_logging(debug: bool) -> logging.Logger:
    logger = logging.getLogger("pdf_csv_consolidator")
    logger.setLevel(logging.DEBUG if debug else logging.INFO)
    logger.handlers.clear()

    handler = logging.StreamHandler()
    handler.setLevel(logging.DEBUG if debug else logging.INFO)
    handler.setFormatter(logging.Formatter("%(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    return logger


def _prefer_line_result(table_result: RowExtractionResult, line_result: RowExtractionResult) -> bool:
    if not line_result.rows:
        return False
    if not table_result.rows:
        return True
    return len(line_result.rows) >= len(table_result.rows) - 1


def _is_new_section(current_metadata: PdfMetadata, page_metadata: PdfMetadata, page_text: str) -> bool:
    return (
        normalize_header(current_metadata.curso) != normalize_header(page_metadata.curso)
        or normalize_header(current_metadata.periodo) != normalize_header(page_metadata.periodo)
        or normalize_header(current_metadata.director) != normalize_header(page_metadata.director)
    )


def build_output_name(section: ConsolidatedSection, used_names: dict[str, int]) -> str:
    """Construye un nombre de archivo estable para una seccion exportada."""

    course = _slug_name(section.metadata.curso) or _slug_name(section.source_pdf.stem)
    base_name = course
    if not base_name:
        base_name = f"{_slug_name(section.source_pdf.stem)}_seccion_{section.section_index}"

    count = used_names.get(base_name, 0) + 1
    used_names[base_name] = count
    if count == 1:
        return f"{base_name}.csv"
    return f"{base_name}_{count}.csv"


def _slug_name(value: str) -> str:
    normalized = normalize_header(value)
    slug = re.sub(r"[^A-Z0-9]+", "_", normalized).strip("_")
    return slug
