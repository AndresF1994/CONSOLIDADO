"""Servicios de dominio para clasificacion y agregacion."""

from __future__ import annotations

from collections import Counter

import pandas as pd

from academic_consolidator.domain.constants import CRITICAL_ALERT_THRESHOLD, LOW_ALERT_THRESHOLD, PERFORMANCE_LEVELS
from academic_consolidator.domain.entities import AnalysisArtifacts, LoadedCourseData


def build_analysis(loaded_items: list[LoadedCourseData]) -> AnalysisArtifacts:
    """Construye los artefactos consolidados a partir de cursos cargados."""

    valid_courses = [item for item in loaded_items if not item.dataframe.empty and item.subject_columns]
    issue_rows = _issues_to_frame(loaded_items)

    if not valid_courses:
        empty_frame = pd.DataFrame()
        return AnalysisArtifacts(
            summary_rows=pd.DataFrame([{"mensaje": "No se encontraron archivos validos para procesar."}]),
            level_frames={level: empty_frame.copy() for level, _, _ in PERFORMANCE_LEVELS},
            subject_alerts=empty_frame.copy(),
            course_summary=empty_frame.copy(),
            top_low_subjects=empty_frame.copy(),
            issues=issue_rows,
        )

    classified_frames: list[pd.DataFrame] = []
    alert_frames: list[pd.DataFrame] = []
    for course_data in valid_courses:
        course_frame = course_data.dataframe.copy()
        course_frame["NIVEL_DESEMPENO"] = course_frame["DEF"].apply(classify_performance)
        classified_frames.append(course_frame)
        alert_frames.append(build_subject_alerts(course_data))

    all_students = pd.concat(classified_frames, ignore_index=True)
    subject_alerts = pd.concat(alert_frames, ignore_index=True) if alert_frames else pd.DataFrame()

    level_frames = {
        level: _select_student_columns(all_students[all_students["NIVEL_DESEMPENO"] == level])
        for level, _, _ in PERFORMANCE_LEVELS
    }

    return AnalysisArtifacts(
        summary_rows=build_summary_rows(loaded_items, all_students, subject_alerts),
        level_frames=level_frames,
        subject_alerts=subject_alerts,
        course_summary=build_course_summary(all_students, subject_alerts),
        top_low_subjects=build_top_low_subjects(subject_alerts),
        issues=issue_rows,
    )


def classify_performance(value: float) -> str | None:
    """Clasifica el promedio definitivo sin redondear."""

    if pd.isna(value):
        return None

    for label, lower_bound, upper_bound in PERFORMANCE_LEVELS:
        lower_ok = value >= lower_bound
        upper_ok = upper_bound is None or value < upper_bound
        if lower_ok and upper_ok:
            return label
    return None


def build_subject_alerts(course_data: LoadedCourseData) -> pd.DataFrame:
    """Convierte notas por asignatura en alertas detalladas."""

    alerts: list[dict[str, object]] = []
    for _, row in course_data.dataframe.iterrows():
        for subject in course_data.subject_columns:
            grade = row.get(subject)
            if pd.isna(grade):
                continue
            if grade < CRITICAL_ALERT_THRESHOLD:
                alert_type = "critico"
            elif grade < LOW_ALERT_THRESHOLD:
                alert_type = "bajo"
            else:
                continue

            alerts.append(
                {
                    "curso": row["CURSO"],
                    "estudiante": row["ESTUDIANTE"],
                    "codigo": row["CODIGO"],
                    "asignatura": subject,
                    "nota": grade,
                    "tipo_alerta": alert_type,
                }
            )

    alerts_frame = pd.DataFrame(alerts)
    if alerts_frame.empty:
        return alerts_frame

    student_alert_counts = (
        alerts_frame.groupby(["curso", "codigo", "estudiante"], dropna=False)
        .size()
        .reset_index(name="cantidad_asignaturas_menor_3_3")
    )

    alerts_frame = alerts_frame.merge(
        student_alert_counts,
        on=["curso", "codigo", "estudiante"],
        how="left",
    )

    return alerts_frame.sort_values(
        by=["cantidad_asignaturas_menor_3_3", "curso", "estudiante", "asignatura", "nota"],
        ascending=[True, True, True, True, True],
    ).reset_index(drop=True)


def build_course_summary(all_students: pd.DataFrame, subject_alerts: pd.DataFrame) -> pd.DataFrame:
    """Resume cantidades por curso y nivel de desempeno."""

    rows: list[dict[str, object]] = []
    for course, course_frame in all_students.groupby("CURSO"):
        level_counter = Counter(course_frame["NIVEL_DESEMPENO"].dropna())
        total_alerts = int((subject_alerts["curso"] == course).sum()) if not subject_alerts.empty else 0
        rows.append(
            {
                "curso": course,
                "total_estudiantes": int(len(course_frame)),
                "superior": int(level_counter.get("superior", 0)),
                "alto": int(level_counter.get("alto", 0)),
                "basico": int(level_counter.get("basico", 0)),
                "bajo": int(level_counter.get("bajo", 0)),
                "total_alertas_asignatura": total_alerts,
            }
        )
    return pd.DataFrame(rows).sort_values("curso").reset_index(drop=True)


def build_top_low_subjects(subject_alerts: pd.DataFrame) -> pd.DataFrame:
    """Cuenta materias con mayor numero de alertas por curso."""

    if subject_alerts.empty:
        return pd.DataFrame(columns=["curso", "asignatura", "cantidad_alertas"])

    return (
        subject_alerts.groupby(["curso", "asignatura"], dropna=False)
        .size()
        .reset_index(name="cantidad_alertas")
        .sort_values(["curso", "cantidad_alertas", "asignatura"], ascending=[True, False, True])
        .reset_index(drop=True)
    )


def build_summary_rows(
    loaded_items: list[LoadedCourseData],
    all_students: pd.DataFrame,
    subject_alerts: pd.DataFrame,
) -> pd.DataFrame:
    """Crea un resumen tabular para la salida principal."""

    processed_files = sum(1 for item in loaded_items if not item.dataframe.empty)
    rows = [
        {"seccion": "meta", "indicador": "archivos_detectados", "valor": len(loaded_items)},
        {"seccion": "meta", "indicador": "archivos_procesados", "valor": processed_files},
        {"seccion": "meta", "indicador": "estudiantes_analizados", "valor": int(len(all_students))},
        {"seccion": "meta", "indicador": "alertas_por_asignatura", "valor": int(len(subject_alerts))},
    ]
    for level, _, _ in PERFORMANCE_LEVELS:
        rows.append(
            {
                "seccion": "desempeno_global",
                "indicador": level,
                "valor": int((all_students["NIVEL_DESEMPENO"] == level).sum()),
            }
        )
    return pd.DataFrame(rows)


def _select_student_columns(dataframe: pd.DataFrame) -> pd.DataFrame:
    selected_columns = [
        column for column in ["CURSO", "CODIGO", "ESTUDIANTE", "DEF", "NIVEL_DESEMPENO"] if column in dataframe.columns
    ]
    return dataframe[selected_columns].sort_values(["CURSO", "DEF", "ESTUDIANTE"], ascending=[True, False, True]).reset_index(
        drop=True
    )


def _issues_to_frame(loaded_items: list[LoadedCourseData]) -> pd.DataFrame:
    issue_rows = [
        {
            "archivo": issue.file_name,
            "curso": issue.course,
            "severidad": issue.severity,
            "mensaje": issue.message,
        }
        for item in loaded_items
        for issue in item.issues
    ]
    return pd.DataFrame(issue_rows)
