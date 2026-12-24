"""
Shared Curriculum Topic & Profile Resolution Service for EduNavika.
Resolves client topic identifiers (UUIDs, titles, normalized names, chapter names, subject aliases)
to canonical Topic database records without circular import issues.
"""

from typing import Optional, List
import logging
from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, OperationalError
from backend.app.models import StudentProfile, User, UserRole, Topic, Chapter, Subject, Standard

logger = logging.getLogger("topic_resolver")


def resolve_topic(db: Session, topic_id: Optional[str]) -> Optional[Topic]:
    """
    Resolve a topic identifier strictly within active Standard 11-12 Science hierarchy.
    PR-03B.2D: Removes all hardcoded Standard 10 UUID fallback mappings.
    Fails safely (returns None) when no active supported topic matches.
    """
    if not topic_id or not str(topic_id).strip():
        return None

    from backend.app.domain.product_scope import SUPPORTED_GRADES, get_active_supported_topic

    raw = str(topic_id).strip()
    norm = raw.replace("&", "and").replace("—", "-").replace("–", "-").replace("?", "-").strip()
    norm_lower = norm.lower()

    # 1. Exact UUID match (active Standard 11-12 hierarchy only)
    exact_id = get_active_supported_topic(db, raw)
    if exact_id:
        return exact_id

    base_q = (
        db.query(Topic)
        .join(Chapter, Topic.chapter_id == Chapter.id)
        .join(Subject, Chapter.subject_id == Subject.id)
        .join(Standard, Subject.standard_id == Standard.id)
        .filter(
            Topic.is_active == True,
            Chapter.is_active == True,
            Subject.is_active == True,
            Standard.is_active == True,
            Standard.grade_number.in_(list(SUPPORTED_GRADES)),
        )
    )

    # 2. Exact title match (case-insensitive)
    topic = base_q.filter(func.lower(Topic.title) == func.lower(raw)).first()
    if topic:
        return topic

    # 3. Normalized title match
    topic = base_q.filter(func.lower(Topic.title) == func.lower(norm)).first()
    if topic:
        return topic

    # 4. Partial title match
    topic = base_q.filter(Topic.title.ilike(f"%{norm}%")).first()
    if topic:
        return topic

    # 5. Reverse substring match within active Standard 11-12 topics only
    for t in base_q.all():
        t_clean = (t.title or "").replace("&", "and").replace("—", "-").replace("–", "-").replace("?", "-").lower().strip()
        if (len(t_clean) >= 4 and t_clean in norm_lower) or (len(norm_lower) >= 4 and norm_lower in t_clean):
            return t

    # 6. Active Standard 11-12 chapter match -> first active topic
    active_chapters = (
        db.query(Chapter)
        .join(Subject, Chapter.subject_id == Subject.id)
        .join(Standard, Subject.standard_id == Standard.id)
        .filter(
            Chapter.is_active == True,
            Subject.is_active == True,
            Standard.is_active == True,
            Standard.grade_number.in_(list(SUPPORTED_GRADES)),
        )
        .all()
    )
    for c in active_chapters:
        c_clean = (c.title or "").replace("&", "and").replace("—", "-").replace("–", "-").replace("?", "-").lower().strip()
        if (len(c_clean) >= 4 and c_clean in norm_lower) or (len(norm_lower) >= 4 and norm_lower in c_clean):
            first_top = (
                base_q.filter(Topic.chapter_id == c.id)
                .order_by(Topic.topic_order.asc())
                .first()
            )
            if first_top:
                return first_top

    # 7. Active Standard 11-12 subject match -> first active topic
    matching_subj = (
        db.query(Subject)
        .join(Standard, Subject.standard_id == Standard.id)
        .filter(
            (Subject.name.ilike(f"%{norm_lower}%")) | (Subject.code.ilike(f"%{norm_lower}%")),
            Subject.is_active == True,
            Standard.is_active == True,
            Standard.grade_number.in_(list(SUPPORTED_GRADES)),
        )
        .first()
    )
    if matching_subj:
        return (
            base_q.filter(Chapter.subject_id == matching_subj.id)
            .order_by(Chapter.chapter_number.asc(), Topic.topic_order.asc())
            .first()
        )

    return None


def get_or_create_student_profile(db: Session, student_id: str) -> Optional[StudentProfile]:
    """Finds or auto-provisions a StudentProfile for the student."""
    if not student_id:
        return None

    # 1. Direct match by StudentProfile.id
    student = db.query(StudentProfile).filter(StudentProfile.id == student_id).first()
    if student:
        return student

    # 2. Match by StudentProfile.user_id
    student = db.query(StudentProfile).filter(StudentProfile.user_id == student_id).first()
    if student:
        return student

    # 3. Match User by ID
    user = db.query(User).filter(User.id == student_id).first()

    # 4. If student_id is a known demo/default alias or matches default student account
    KNOWN_DEMO_ALIASES = {
        "demo", "default", "me", "default-student", "student-001",
        "ea169b32-edfa-4f07-a5f9-be4cc8816c43"
    }
    if not user and student_id in KNOWN_DEMO_ALIASES:
        user = (
            db.query(User).filter(User.email == "student@edunavika.local").first()
            or db.query(User).filter(User.role == UserRole.STUDENT).first()
        )

    if user:
        existing_profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        if existing_profile:
            return existing_profile

        try:
            from backend.app.domain.product_scope import SUPPORTED_GRADES
            first_std = (
                db.query(Standard)
                .filter(Standard.is_active == True, Standard.grade_number.in_(SUPPORTED_GRADES))
                .order_by(Standard.grade_number.asc())
                .first()
            )
            new_profile = StudentProfile(
                id=student_id if (len(student_id) <= 36 and not student_id.startswith("http")) else None,
                user_id=user.id,
                standard_id=first_std.id if first_std else None,
                enrollment_number=f"EN-{user.id[:8]}",
                division="A",
                preferred_language="en",
            )
            db.add(new_profile)
            db.commit()
            db.refresh(new_profile)
            return new_profile
        except (IntegrityError, OperationalError):
            db.rollback()
            return db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()

    return None

    return None
