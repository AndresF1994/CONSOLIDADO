"""Elementos del dominio para el analisis academico."""

from academic_consolidator.domain.constants import (
    CRITICAL_ALERT_THRESHOLD,
    LOW_ALERT_THRESHOLD,
    PERFORMANCE_LEVELS,
)
from academic_consolidator.domain.entities import AnalysisArtifacts, FileIssue, LoadedCourseData
from academic_consolidator.domain.services import (
    build_analysis,
    build_course_summary,
    build_subject_alerts,
    build_summary_rows,
    build_top_low_subjects,
    classify_performance,
)

__all__ = [
    "AnalysisArtifacts",
    "CRITICAL_ALERT_THRESHOLD",
    "FileIssue",
    "LOW_ALERT_THRESHOLD",
    "LoadedCourseData",
    "PERFORMANCE_LEVELS",
    "build_analysis",
    "build_course_summary",
    "build_subject_alerts",
    "build_summary_rows",
    "build_top_low_subjects",
    "classify_performance",
]
