"""Carga, validacion y normalizacion de consolidados academicos."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from academic_consolidator.domain.entities import FileIssue, LoadedCourseData
from academic_consolidator.infrastructure.settings import ADMIN_COLUMN_ALIASES, CSV_ENCODING_CANDIDATES, SUPPORTED_INPUT_SUFFIXES
from academic_consolidator.shared.text import clean_line, normalize_header, safe_course_name


class ConsolidatedFileError(Exception):
    """Error controlado para archivos no procesables."""


def discover_input_files(input_dir: Path) -> list[Path]:
    """Lista archivos soportados en la carpeta indicada."""

    if not input_dir.exists():
        raise FileNotFoundError(f"La carpeta de entrada no existe: {input_dir}")

    files = [path for path in sorted(input_dir.iterdir()) if path.is_file() and path.suffix.lower() in SUPPORTED_INPUT_SUFFIXES]
    if not files:
        raise FileNotFoundError(f"No se encontraron archivos soportados en: {input_dir}")
    return files


def load_input_files(input_dir: Path) -> list[LoadedCourseData]:
    """Carga todos los archivos soportados de la carpeta."""

    loaded_items: list[LoadedCourseData] = []
    for file_path in discover_input_files(input_dir):
        suffix = file_path.suffix.lower()
        if suffix == ".csv":
            loaded_items.append(load_csv_file(file_path))
        elif suffix in {".xlsx", ".xls"}:
            loaded_items.append(load_excel_file(file_path))
        else:
            loaded_items.append(load_pdf_placeholder(file_path))
    return loaded_items


def load_pdf_placeholder(file_path: Path) -> LoadedCourseData:
    """Registra un PDF como pendiente de soporte automatizado en este pipeline."""

    issue = FileIssue(
        file_name=file_path.name,
        course=file_path.stem,
        severity="warning",
        message="Archivo PDF detectado. El soporte automatizado para PDF esta pendiente en esta version.",
    )
    return LoadedCourseData(
        file_path=file_path,
        source_type="pdf",
        course=file_path.stem,
        dataframe=pd.DataFrame(),
        subject_columns=[],
        issues=[issue],
    )


def load_csv_file(file_path: Path) -> LoadedCourseData:
    """Carga un consolidado CSV, incluso si fue exportado como texto de ancho fijo."""

    raw_lines = _read_text_lines(file_path)
    header_idx, course_name = _locate_fixed_width_header(raw_lines)

    if header_idx is not None:
        dataframe = _parse_fixed_width_lines(raw_lines, header_idx)
    else:
        dataframe = _parse_standard_csv(file_path)
        course_name = file_path.stem

    normalized_df, subject_columns, issues = _standardize_dataframe(dataframe, file_path, course_name)
    return LoadedCourseData(
        file_path=file_path,
        source_type="csv",
        course=course_name or file_path.stem,
        dataframe=normalized_df,
        subject_columns=subject_columns,
        issues=issues,
    )


def load_excel_file(file_path: Path) -> LoadedCourseData:
    """Carga un consolidado desde Excel."""

    dataframe = pd.read_excel(file_path, engine="openpyxl")
    course_name = file_path.stem
    normalized_df, subject_columns, issues = _standardize_dataframe(dataframe, file_path, course_name)
    return LoadedCourseData(
        file_path=file_path,
        source_type="excel",
        course=course_name,
        dataframe=normalized_df,
        subject_columns=subject_columns,
        issues=issues,
    )


def _read_text_lines(file_path: Path) -> list[str]:
    for encoding in CSV_ENCODING_CANDIDATES:
        try:
            return file_path.read_text(encoding=encoding).splitlines()
        except UnicodeDecodeError:
            continue
    return file_path.read_text(encoding="latin-1", errors="replace").splitlines()


def _locate_fixed_width_header(lines: list[str]) -> tuple[int | None, str | None]:
    course_name: str | None = None
    for idx, line in enumerate(lines):
        normalized_line = normalize_header(clean_line(line))
        if normalized_line.startswith("CURSO:"):
            course_match = re.search(r"CURSO:\s*(.+?)(?:\s{2,}|DIRECTOR:|PERIODO:|$)", clean_line(line), flags=re.IGNORECASE)
            if course_match:
                course_name = course_match.group(1).strip()
        if "ESTUDIANTE" in normalized_line and ("DEF." in normalized_line or " DEF " in f" {normalized_line} " or normalized_line.endswith(" DEF")):
            return idx, course_name
    return None, course_name


def _parse_fixed_width_lines(lines: list[str], header_idx: int) -> pd.DataFrame:
    header_tokens = _split_fixed_width_line(lines[header_idx])
    row_tokens: list[list[str]] = []
    for line in lines[header_idx + 1 :]:
        cleaned = clean_line(line)
        if not cleaned:
            continue
        tokens = _split_fixed_width_line(cleaned)
        tokens = _repair_fixed_width_tokens(tokens, len(header_tokens))
        if len(tokens) != len(header_tokens):
            continue
        row_tokens.append(tokens)

    if not row_tokens:
        raise ConsolidatedFileError("No se detectaron filas de estudiantes despues del encabezado.")

    return pd.DataFrame(row_tokens, columns=header_tokens)


def _split_fixed_width_line(line: str) -> list[str]:
    return [token.strip() for token in re.split(r"\s{2,}", clean_line(line)) if token.strip()]


def _repair_fixed_width_tokens(tokens: list[str], expected_columns: int) -> list[str]:
    if not tokens or not re.fullmatch(r"\d+", tokens[0]):
        return []
    if len(tokens) == expected_columns:
        return tokens
    if len(tokens) == expected_columns - 1 and len(tokens) > 1:
        match = re.match(r"^(\d+)\s+(.+)$", tokens[1])
        if match:
            return [tokens[0], match.group(1), match.group(2), *tokens[2:]]
    return []


def _parse_standard_csv(file_path: Path) -> pd.DataFrame:
    last_error: Exception | None = None
    for encoding in CSV_ENCODING_CANDIDATES:
        for separator in (",", ";", "\t"):
            try:
                dataframe = pd.read_csv(file_path, sep=separator, encoding=encoding)
                if dataframe.shape[1] > 1:
                    return dataframe
            except Exception as exc:  # pragma: no cover
                last_error = exc
    raise ConsolidatedFileError(f"No fue posible interpretar el CSV '{file_path.name}'. Error: {last_error}")


def _standardize_dataframe(
    dataframe: pd.DataFrame,
    file_path: Path,
    course_name: str | None,
) -> tuple[pd.DataFrame, list[str], list[FileIssue]]:
    dataframe = dataframe.copy()
    dataframe.columns = [clean_line(str(column)) for column in dataframe.columns]
    issues: list[FileIssue] = []
    course = safe_course_name(file_path, course_name)

    resolved_admin_columns, admin_issues = _resolve_admin_columns(dataframe.columns, file_path.name, course)
    issues.extend(admin_issues)

    if "ESTUDIANTE" not in resolved_admin_columns or "DEF" not in resolved_admin_columns:
        return pd.DataFrame(), [], issues

    rename_map = {column_name: canonical_name for canonical_name, column_name in resolved_admin_columns.items()}
    dataframe = dataframe.rename(columns=rename_map)
    if "CURSO" in dataframe.columns:
        dataframe["CURSO"] = dataframe["CURSO"].astype("string").fillna("").str.strip()
        non_empty_courses = dataframe.loc[dataframe["CURSO"] != "", "CURSO"]
        if not non_empty_courses.empty:
            course = str(non_empty_courses.iloc[0])
    dataframe["CURSO"] = course

    for required_column in ("CODIGO", "ESTUDIANTE", "DEF"):
        if required_column not in dataframe.columns:
            issues.append(
                FileIssue(
                    file_name=file_path.name,
                    course=course,
                    severity="error",
                    message=f"Falta la columna requerida '{required_column}'.",
                )
            )
            return pd.DataFrame(), [], issues

    subject_columns = [
        column
        for column in dataframe.columns
        if column not in {"NO", "CODIGO", "ESTUDIANTE", "DEF", "RANK", "CURSO", "DIRECTOR", "PERIODO"}
    ]
    if not subject_columns:
        issues.append(
            FileIssue(
                file_name=file_path.name,
                course=course,
                severity="error",
                message="No se detectaron columnas de asignaturas despues de excluir columnas administrativas.",
            )
        )
        return pd.DataFrame(), [], issues

    for column in ["DEF", *subject_columns]:
        original_non_null = dataframe[column].notna().sum()
        dataframe[column] = pd.to_numeric(dataframe[column], errors="coerce")
        converted_non_null = dataframe[column].notna().sum()
        invalid_values = int(original_non_null - converted_non_null)
        if invalid_values > 0:
            issues.append(
                FileIssue(
                    file_name=file_path.name,
                    course=course,
                    severity="warning",
                    message=f"La columna '{column}' contiene {invalid_values} valor(es) no numerico(s) convertidos a vacio.",
                )
            )

    missing_def = int(dataframe["DEF"].isna().sum())
    if missing_def > 0:
        issues.append(
            FileIssue(
                file_name=file_path.name,
                course=course,
                severity="warning",
                message=f"Se detectaron {missing_def} promedio(s) definitivos faltantes.",
            )
        )

    missing_students = int(dataframe["ESTUDIANTE"].isna().sum())
    if missing_students > 0:
        issues.append(
            FileIssue(
                file_name=file_path.name,
                course=course,
                severity="warning",
                message=f"Se detectaron {missing_students} nombre(s) de estudiante faltantes.",
            )
        )

    dataframe["CODIGO"] = dataframe["CODIGO"].astype("string").str.strip()
    dataframe["ESTUDIANTE"] = dataframe["ESTUDIANTE"].astype("string").str.strip()
    return dataframe, subject_columns, issues


def _resolve_admin_columns(columns: pd.Index, file_name: str, course: str) -> tuple[dict[str, str], list[FileIssue]]:
    normalized_lookup: dict[str, list[str]] = {}
    for column in columns:
        normalized_lookup.setdefault(normalize_header(column), []).append(str(column))

    resolved: dict[str, str] = {}
    issues: list[FileIssue] = []
    for canonical_name, aliases in ADMIN_COLUMN_ALIASES.items():
        matches: list[str] = []
        for alias in aliases:
            matches.extend(normalized_lookup.get(normalize_header(alias), []))

        unique_matches = sorted(set(matches))
        if len(unique_matches) == 1:
            resolved[canonical_name] = unique_matches[0]
        elif len(unique_matches) > 1:
            issues.append(
                FileIssue(
                    file_name=file_name,
                    course=course,
                    severity="error",
                    message=f"Ambiguedad en columna administrativa '{canonical_name}': {unique_matches}",
                )
            )

    for required_column in ("ESTUDIANTE", "DEF"):
        if required_column not in resolved:
            issues.append(
                FileIssue(
                    file_name=file_name,
                    course=course,
                    severity="error",
                    message=f"No se encontro una columna administrativa exacta para '{required_column}'.",
                )
            )

    return resolved, issues
