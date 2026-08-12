"""Compatibilidad para importaciones historicas del modulo analyzer."""

from academic_consolidator.domain.services import (
    build_analysis,
    build_course_summary,
    build_subject_alerts,
    build_summary_rows,
    build_top_low_subjects,
    classify_performance,
)

__all__ = [
    "build_analysis",
    "build_course_summary",
    "build_subject_alerts",
    "build_summary_rows",
    "build_top_low_subjects",
    "classify_performance",
]
