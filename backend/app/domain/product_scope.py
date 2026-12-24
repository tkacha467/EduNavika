"""Centralized EduNavika Product Scope Policy (PR-03A).

Authoritative scope:
- Standard 11-12 Science ONLY.
- JEE Main & JEE Advanced: Physics, Chemistry, Mathematics.
- NEET UG: Physics, Chemistry, Biology.
- Legacy Standard 10 records are preserved read-only for history and excluded
  from active registration, onboarding, curriculum, and research workflows.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple


SUPPORTED_GRADES: Tuple[int, ...] = (11, 12)
COMPETITIVE_EXAM_CODES: Tuple[str, ...] = ("JEE_MAIN", "JEE_ADVANCED", "NEET_UG")

EXAM_SUBJECT_ELIGIBILITY: Dict[str, Tuple[str, ...]] = {
    "JEE_MAIN": ("Physics", "Chemistry", "Mathematics"),
    "JEE_ADVANCED": ("Physics", "Chemistry", "Mathematics"),
    "NEET_UG": ("Physics", "Chemistry", "Biology"),
}

ALL_SUPPORTED_SUBJECTS: Tuple[str, ...] = ("Physics", "Chemistry", "Mathematics", "Biology")


class OutOfScopeGradeError(ValueError):
    """Raised when an operation attempts to enroll or default to a grade outside (11, 12)."""


class ProductScopePolicy:
    """Single source of truth for active product grade and exam-subject scope."""

    @staticmethod
    def is_supported_grade(grade_number: Optional[int]) -> bool:
        return grade_number in SUPPORTED_GRADES

    @staticmethod
    def validate_supported_grade(grade_number: Optional[int]) -> int:
        if grade_number is None or int(grade_number) not in SUPPORTED_GRADES:
            raise OutOfScopeGradeError(
                f"Grade {grade_number!r} is outside EduNavika's active scope. "
                "Only Standard 11 and Standard 12 Science are supported."
            )
        return int(grade_number)

    @staticmethod
    def is_subject_eligible_for_exam(subject_name: str, exam_code: str) -> bool:
        allowed = EXAM_SUBJECT_ELIGIBILITY.get((exam_code or "").strip().upper())
        if not allowed:
            return False
        target = (subject_name or "").strip().lower()
        return any(s.lower() == target for s in allowed)

    @staticmethod
    def eligible_subjects_for_exam(exam_code: str) -> Tuple[str, ...]:
        return EXAM_SUBJECT_ELIGIBILITY.get((exam_code or "").strip().upper(), ())

    @staticmethod
    def build_student_scope_context(grade_number: Optional[int]) -> Dict[str, Any]:
        in_scope = ProductScopePolicy.is_supported_grade(grade_number)
        return {
            "grade_number": grade_number,
            "in_supported_scope": in_scope,
            "requires_profile_correction": not in_scope,
            "eligible_exams": list(COMPETITIVE_EXAM_CODES) if in_scope else [],
            "supported_subjects": list(ALL_SUPPORTED_SUBJECTS) if in_scope else [],
            "legacy_archived_grade": bool(grade_number == 10),
        }


def get_active_supported_standard(db: Any, standard_id: str) -> Optional[Any]:
    """Return Standard only when is_active=True and grade_number in SUPPORTED_GRADES (11, 12)."""
    from backend.app.models.curriculum_models import Standard

    return (
        db.query(Standard)
        .filter(
            Standard.id == standard_id,
            Standard.is_active == True,
            Standard.grade_number.in_(list(SUPPORTED_GRADES)),
        )
        .first()
    )


def get_active_supported_subject(db: Any, subject_id: str) -> Optional[Any]:
    """Return Subject only when active and linked to an active Standard 11-12."""
    from backend.app.models.curriculum_models import Standard, Subject

    return (
        db.query(Subject)
        .join(Standard, Subject.standard_id == Standard.id)
        .filter(
            Subject.id == subject_id,
            Subject.is_active == True,
            Standard.is_active == True,
            Standard.grade_number.in_(list(SUPPORTED_GRADES)),
        )
        .first()
    )


def get_active_supported_chapter(db: Any, chapter_id: str) -> Optional[Any]:
    """Return Chapter only when active and nested under an active Standard 11-12 hierarchy."""
    from backend.app.models.curriculum_models import Chapter, Standard, Subject

    return (
        db.query(Chapter)
        .join(Subject, Chapter.subject_id == Subject.id)
        .join(Standard, Subject.standard_id == Standard.id)
        .filter(
            Chapter.id == chapter_id,
            Chapter.is_active == True,
            Subject.is_active == True,
            Standard.is_active == True,
            Standard.grade_number.in_(list(SUPPORTED_GRADES)),
        )
        .first()
    )


def get_active_supported_topic(db: Any, topic_id: str) -> Optional[Any]:
    """Return Topic only when active and nested under an active Standard 11-12 hierarchy."""
    from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic

    return (
        db.query(Topic)
        .join(Chapter, Topic.chapter_id == Chapter.id)
        .join(Subject, Chapter.subject_id == Subject.id)
        .join(Standard, Subject.standard_id == Standard.id)
        .filter(
            Topic.id == topic_id,
            Topic.is_active == True,
            Chapter.is_active == True,
            Subject.is_active == True,
            Standard.is_active == True,
            Standard.grade_number.in_(list(SUPPORTED_GRADES)),
        )
        .first()
    )
