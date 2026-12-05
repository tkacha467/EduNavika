"""
Longitudinal Question Selector (Phase E.3 Batch 2).

Implements deterministic, protocol-versioned item selection with two explicit
policies:
- STRICT_RESEARCH: requires sufficient unseen, approved/published MCQQuestion
  capacity across all formal rounds (R1, R3, R4, R5) before enrollment; never
  silently reuses items or mixes competitive examination Question rows.
- LEARNING_PRACTICE: permits controlled repeated-item fallback when unseen
  items are exhausted, explicitly flagging exposure metadata so repeated-item
  outcomes are never treated as primary untreated research labels.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import Dict, List, Optional, Set
from sqlalchemy.orm import Session

from backend.app.domain.enums import QuestionStatus
from backend.app.models.adaptive_models import LearningEvent
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.longitudinal_models import (
    AssessmentProtocol,
    LongitudinalCycle,
    LongitudinalRoundRecord,
    RoundItemAssignment,
)


@dataclass(frozen=True)
class SelectedItemSpec:
    question: MCQQuestion
    prior_exposure_count: int
    is_repeated_fallback: bool
    fallback_reason: Optional[str]
    exposure_metadata: Dict[str, object]


class LongitudinalQuestionSelector:
    """Deterministic item selector for 5-round longitudinal assessments."""

    @staticmethod
    def _deterministic_rank(seed_prefix: str, question_id: str) -> str:
        return hashlib.sha256(f"{seed_prefix}:{question_id}".encode("utf-8")).hexdigest()

    @classmethod
    def get_eligible_topic_pool(
        cls, db: Session, topic_id: str, *, strict_research: bool = False
    ) -> List[MCQQuestion]:
        """
        Return approved/published MCQQuestions for topic_id only.
        When strict_research=True, also requires formal_assessment_eligible=True
        and verified non-null language metadata.
        Never mixes competitive examination `questions` table rows.
        """
        q = db.query(MCQQuestion).filter(
            MCQQuestion.topic_id == topic_id,
            MCQQuestion.status.in_([QuestionStatus.APPROVED, QuestionStatus.PUBLISHED]),
        )
        if strict_research:
            q = q.filter(
                MCQQuestion.formal_assessment_eligible == True,
                MCQQuestion.language.isnot(None),
                MCQQuestion.language != "",
                MCQQuestion.reviewer_id.isnot(None),
                MCQQuestion.reviewed_at.isnot(None),
            )
        return q.order_by(MCQQuestion.id.asc()).all()

    @classmethod
    def get_student_prior_exposure_counts(
        cls, db: Session, student_id: str, topic_id: str
    ) -> Dict[str, int]:
        """
        Count prior exposures per question_id from both RoundItemAssignment and
        LearningEvent.event_metadata (e.g. R2 practice).
        """
        counts: Dict[str, int] = {}

        prior_assignments = (
            db.query(RoundItemAssignment.question_id)
            .join(
                LongitudinalRoundRecord,
                RoundItemAssignment.round_record_id == LongitudinalRoundRecord.id,
            )
            .join(LongitudinalCycle, LongitudinalRoundRecord.cycle_id == LongitudinalCycle.id)
            .filter(
                LongitudinalCycle.student_id == student_id,
                LongitudinalCycle.topic_id == topic_id,
            )
            .all()
        )
        for (qid,) in prior_assignments:
            counts[qid] = counts.get(qid, 0) + 1

        events = (
            db.query(LearningEvent)
            .filter(
                LearningEvent.student_id == student_id,
                LearningEvent.topic_id == topic_id,
            )
            .all()
        )
        for ev in events:
            meta = ev.event_metadata or {}
            qid = meta.get("question_id")
            if isinstance(qid, str) and qid:
                counts[qid] = counts.get(qid, 0) + 1

        return counts

    @classmethod
    def get_reserved_question_ids_for_cycle(
        cls,
        db: Session,
        *,
        student_id: str,
        topic_id: str,
        protocol: AssessmentProtocol,
    ) -> Set[str]:
        """
        Deterministically reserve formal assessment items for R1/R3/R4/R5 so R2
        guided practice does not inadvertently expose future formal test items.
        """
        total_formal = (
            protocol.r1_item_count
            + protocol.r3_item_count
            + protocol.r4_item_count
            + protocol.r5_item_count
        )
        pool = cls.get_eligible_topic_pool(db, topic_id)
        prior_counts = cls.get_student_prior_exposure_counts(db, student_id, topic_id)
        unseen = [q for q in pool if prior_counts.get(q.id, 0) == 0]
        ranked = sorted(
            unseen,
            key=lambda q: cls._deterministic_rank(f"reserve:{student_id}:{topic_id}:{protocol.version}", q.id),
        )
        return {q.id for q in ranked[:total_formal]}

    @classmethod
    def check_strict_capacity(
        cls,
        db: Session,
        *,
        student_id: str,
        topic_id: str,
        protocol: AssessmentProtocol,
    ) -> tuple[bool, int, int]:
        """Return (is_sufficient, unseen_eligible_count, required_formal_count)."""
        required = (
            protocol.r1_item_count
            + protocol.r3_item_count
            + protocol.r4_item_count
            + protocol.r5_item_count
        )
        pool = cls.get_eligible_topic_pool(db, topic_id, strict_research=True)
        prior_counts = cls.get_student_prior_exposure_counts(db, student_id, topic_id)
        unseen_count = sum(1 for q in pool if prior_counts.get(q.id, 0) == 0)
        return unseen_count >= required, unseen_count, required

    @classmethod
    def select_items_for_round(
        cls,
        db: Session,
        *,
        cycle: LongitudinalCycle,
        protocol: AssessmentProtocol,
        round_number: int,
        required_count: int,
    ) -> List[SelectedItemSpec]:
        """Select items deterministically according to protocol.question_selection_policy."""
        policy = protocol.question_selection_policy
        is_strict = policy in ("STRICT_RESEARCH", "DISJOINT_UNSEEN_FIRST")
        pool = cls.get_eligible_topic_pool(db, cycle.topic_id, strict_research=is_strict)
        prior_counts = cls.get_student_prior_exposure_counts(db, cycle.student_id, cycle.topic_id)

        # Exclude items already assigned in other rounds of this exact cycle unless fallback needed.
        cycle_assigned_rows = (
            db.query(RoundItemAssignment.question_id)
            .join(
                LongitudinalRoundRecord,
                RoundItemAssignment.round_record_id == LongitudinalRoundRecord.id,
            )
            .filter(LongitudinalRoundRecord.cycle_id == cycle.id)
            .all()
        )
        cycle_assigned = {qid for (qid,) in cycle_assigned_rows}

        unseen = [
            q for q in pool if prior_counts.get(q.id, 0) == 0 and q.id not in cycle_assigned
        ]
        ranked_unseen = sorted(
            unseen,
            key=lambda q: cls._deterministic_rank(f"{cycle.id}:r{round_number}", q.id),
        )

        if policy in ("STRICT_RESEARCH", "DISJOINT_UNSEEN_FIRST"):
            if len(ranked_unseen) < required_count:
                raise ValueError(
                    f"Insufficient unseen approved items for {policy}: "
                    f"need {required_count}, found {len(ranked_unseen)}."
                )
            chosen = ranked_unseen[:required_count]
            return [
                SelectedItemSpec(
                    question=q,
                    prior_exposure_count=0,
                    is_repeated_fallback=False,
                    fallback_reason=None,
                    exposure_metadata={
                        "selection_policy": policy,
                        "language_provenance": q.language or "UNVERIFIED_NO_ITEM_LANGUAGE_COLUMN",
                        "provenance_source_content_id": q.source_content_id,
                    },
                )
                for q in chosen
            ]

        # LEARNING_PRACTICE / ALLOW_TRACKED_FALLBACK: unseen first, then least-exposed fallback.
        selected: List[SelectedItemSpec] = [
            SelectedItemSpec(
                question=q,
                prior_exposure_count=0,
                is_repeated_fallback=False,
                fallback_reason=None,
                exposure_metadata={
                    "selection_policy": policy,
                    "language_provenance": "UNVERIFIED_NO_ITEM_LANGUAGE_COLUMN",
                    "provenance_source_content_id": q.source_content_id,
                },
            )
            for q in ranked_unseen[:required_count]
        ]
        if len(selected) < required_count:
            chosen_ids = {s.question.id for s in selected}
            remaining_pool = [q for q in pool if q.id not in chosen_ids]
            ranked_fallback = sorted(
                remaining_pool,
                key=lambda q: (
                    prior_counts.get(q.id, 0),
                    cls._deterministic_rank(f"{cycle.id}:r{round_number}:fb", q.id),
                ),
            )
            needed = required_count - len(selected)
            if len(ranked_fallback) < needed:
                raise ValueError(
                    f"Insufficient total approved items for {policy}: "
                    f"need {required_count}, found {len(selected) + len(ranked_fallback)}."
                )
            for q in ranked_fallback[:needed]:
                exp = prior_counts.get(q.id, 0)
                selected.append(
                    SelectedItemSpec(
                        question=q,
                        prior_exposure_count=exp,
                        is_repeated_fallback=True,
                        fallback_reason="UNSEEN_BANK_EXHAUSTED_REPEATED_FALLBACK",
                        exposure_metadata={
                            "selection_policy": policy,
                            "fallback_reason": "UNSEEN_BANK_EXHAUSTED_REPEATED_FALLBACK",
                            "language_provenance": "UNVERIFIED_NO_ITEM_LANGUAGE_COLUMN",
                            "provenance_source_content_id": q.source_content_id,
                        },
                    )
                )
        return selected
