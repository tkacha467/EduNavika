"""
Question Quality Validation & Pilot Protocol Preparation Service (Phase E.5).

Separates automated structural validation from human academic review:
structural validation never auto-approves items or marks them formally eligible.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import List, Optional
from sqlalchemy.orm import Session

from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus
from backend.app.domain.longitudinal.state_machine import SUPPORTED_SCORING_POLICIES
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import LearningContent, Topic
from backend.app.models.longitudinal_models import AssessmentProtocol
from backend.app.services.longitudinal_service import LongitudinalAssessmentService

_WS_RE = re.compile(r"\s+")


def _normalize_text(text: str) -> str:
    return _WS_RE.sub(" ", (text or "").strip().lower())


@dataclass
class QuestionValidationResult:
    is_structurally_valid: bool
    errors: List[str] = field(default_factory=list)


class QuestionQualityValidator:
    """Automated structural quality gate for candidate longitudinal MCQ items."""

    @staticmethod
    def validate_candidate(
        db: Session,
        *,
        topic_id: Optional[str],
        question_text: Optional[str],
        option_a: Optional[str],
        option_b: Optional[str],
        option_c: Optional[str],
        option_d: Optional[str],
        correct_option: Optional[str],
        explanation: Optional[str],
        source_content_id: Optional[str],
        language: Optional[str],
        generation_version: Optional[str],
        scoring_policy: str = "NORMALIZED_BINARY_NO_NEGATIVE",
        exclude_question_id: Optional[str] = None,
    ) -> QuestionValidationResult:
        errors: List[str] = []

        if not question_text or len(question_text.strip()) < 5:
            errors.append("MISSING_OR_SHORT_QUESTION_TEXT")

        opts = [option_a, option_b, option_c, option_d]
        if any(not o or not str(o).strip() for o in opts):
            errors.append("MISSING_OR_EMPTY_OPTIONS")
        else:
            norm_opts = [_normalize_text(str(o)) for o in opts]
            if len(set(norm_opts)) != 4:
                errors.append("DUPLICATE_OPTIONS")

        if not correct_option:
            errors.append("MISSING_ANSWER_KEY")
        elif str(correct_option).upper() not in ("A", "B", "C", "D"):
            errors.append("INVALID_CORRECT_OPTION")

        if not explanation or not explanation.strip():
            errors.append("MISSING_EXPLANATION")

        if not topic_id or not db.query(Topic).filter(Topic.id == topic_id).first():
            errors.append("MISSING_OR_INVALID_TOPIC")

        if not source_content_id or not db.query(LearningContent).filter(LearningContent.id == source_content_id).first():
            errors.append("MISSING_SOURCE_PROVENANCE")

        if not language or not language.strip():
            errors.append("MISSING_LANGUAGE_METADATA")

        if not generation_version or not generation_version.strip():
            errors.append("MISSING_OR_INVALID_VERSION")

        if scoring_policy not in SUPPORTED_SCORING_POLICIES:
            errors.append("UNSUPPORTED_SCORING_TYPE")

        if question_text and topic_id:
            norm_q = _normalize_text(question_text)
            dup_q = db.query(MCQQuestion.question_text).filter(MCQQuestion.topic_id == topic_id)
            if exclude_question_id:
                dup_q = dup_q.filter(MCQQuestion.id != exclude_question_id)
            existing = dup_q.all()
            if any(_normalize_text(row[0]) == norm_q for row in existing):
                errors.append("DUPLICATE_QUESTION_IN_TOPIC")

        return QuestionValidationResult(is_structurally_valid=len(errors) == 0, errors=errors)

    @staticmethod
    def create_draft_candidate(
        db: Session,
        *,
        topic_id: str,
        question_text: str,
        option_a: str,
        option_b: str,
        option_c: str,
        option_d: str,
        correct_option: str,
        explanation: str,
        source_content_id: str,
        language: str,
        learning_objective: str,
        generation_model: str = "human_author_draft",
        generation_version: str = "v1.0-draft",
        difficulty: QuestionDifficulty = QuestionDifficulty.MEDIUM,
    ) -> MCQQuestion:
        """
        Validate structurally and persist as DRAFT (never auto-approved or
        marked formal_assessment_eligible=True without human academic review).
        """
        res = QuestionQualityValidator.validate_candidate(
            db,
            topic_id=topic_id,
            question_text=question_text,
            option_a=option_a,
            option_b=option_b,
            option_c=option_c,
            option_d=option_d,
            correct_option=correct_option,
            explanation=explanation,
            source_content_id=source_content_id,
            language=language,
            generation_version=generation_version,
        )
        if not res.is_structurally_valid:
            raise ValueError(f"Structural validation failed: {', '.join(res.errors)}")

        q = MCQQuestion(
            topic_id=topic_id,
            question_text=question_text.strip(),
            option_a=option_a.strip(),
            option_b=option_b.strip(),
            option_c=option_c.strip(),
            option_d=option_d.strip(),
            correct_option=OptionKey[str(correct_option).upper()],
            explanation=explanation.strip(),
            difficulty=difficulty,
            source_content_id=source_content_id,
            generation_model=generation_model,
            generation_version=generation_version,
            status=QuestionStatus.DRAFT,
            language=language.strip().lower(),
            learning_objective=learning_objective.strip(),
            formal_assessment_eligible=False,
        )
        db.add(q)
        db.flush()
        return q


def ensure_pilot_10_item_protocol(db: Session) -> AssessmentProtocol:
    """
    Idempotently create a separate 10-item formal / 15-item R2 provisional pilot
    protocol version without modifying v1.0-provisional.
    """
    ver = "v1.0-pilot-10items"
    existing = db.query(AssessmentProtocol).filter(AssessmentProtocol.version == ver).first()
    if existing:
        return existing
    svc = LongitudinalAssessmentService()
    return svc.create_protocol(
        db,
        version=ver,
        name="Provisional 10-Item Pilot Protocol (v1.0)",
        r1_item_count=10,
        r3_item_count=10,
        r4_item_count=10,
        r5_item_count=10,
        r2_min_practice_attempts=15,
        r2_require_completed_event=True,
        r3_mastery_threshold=0.60,
        r4_min_delay_hours=120,
        r4_target_delay_hours=168,
        r4_max_delay_hours=240,
        r5_min_delay_hours=432,
        r5_target_delay_hours=504,
        r5_max_delay_hours=672,
        question_selection_policy="STRICT_RESEARCH",
        is_active=True,
    )
