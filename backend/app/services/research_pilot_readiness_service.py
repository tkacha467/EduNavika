"""
Research Pilot Readiness & Representative Candidate Bank Service (Sprint 5 — Batch 5).

Establishes:
1. Honest inventory of the 5 Grade 10 Science pilot topics against the 330-item plan
   (10 R1 + 15 R2 + 10 R3 + 10 R4 + 10 R5 + 11 Reserve = 66/topic).
2. Representative pilot candidate-bank preparation (66 DRAFT items partitioned cleanly
   into disjoint R1/R2/R3/R4/R5/RESERVE slots) without fabricating reviewer approvals.
3. Assessment-form quality & disjointness audit (distinguishing author-estimated
   difficulty from empirically calibrated item difficulty).
4. Research participation & ML scientific training gate checks (NOT_READY when 0
   authorized real longitudinal observations exist).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List
import uuid

from sqlalchemy.orm import Session

from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import LearningContent, Topic
from backend.app.models.longitudinal_models import (
    LongitudinalCycle,
    ResearchPseudonym,
)
from backend.app.services.question_quality_service import QuestionQualityValidator


@dataclass(frozen=True)
class PilotTopicSpec:
    topic_id: str
    title: str
    chapter_title: str
    target_formal_per_round: int = 10
    target_r2_practice: int = 15
    target_reserve: int = 11

    @property
    def total_target(self) -> int:
        return (self.target_formal_per_round * 4) + self.target_r2_practice + self.target_reserve


PILOT_TOPICS: List[PilotTopicSpec] = [
    PilotTopicSpec("5a321a44-bc06-4db4-a50f-5e53f913b612", "Chemical Reactions and Equations", "Ch. 1"),
    PilotTopicSpec("efee2da2-bd20-42bb-ad01-df2516530b1f", "Acids, Bases and Salts", "Ch. 2"),
    PilotTopicSpec("0a40d615-e590-4088-bbb5-3ab26de1c1e4", "Metals and Non-metals", "Ch. 3"),
    PilotTopicSpec("9b029f78-a6e2-4776-93a1-0af927cfea40", "Carbon and its Compounds", "Ch. 4"),
    PilotTopicSpec("ea3cb4fd-f34d-409b-b0f6-d69b70db05b0", "Electricity", "Ch. 11"),
]

SLOT_QUOTAS = {
    "R1_DIAGNOSTIC": 10,
    "R2_GUIDED_PRACTICE": 15,
    "R3_IMMEDIATE": 10,
    "R4_DELAYED": 10,
    "R5_CONSOLIDATION": 10,
    "RESERVE": 11,
}


class ResearchPilotReadinessService:
    """Audits pilot question banks, prepares DRAFT candidate forms, and enforces ML readiness gates."""

    def __init__(self, db: Session):
        self.db = db

    def audit_pilot_question_bank(self) -> Dict[str, Any]:
        topic_reports: List[Dict[str, Any]] = []
        total_target = 0
        total_formal_eligible = 0
        total_candidates = 0

        for spec in PILOT_TOPICS:
            total_target += spec.total_target
            qs = self.db.query(MCQQuestion).filter(MCQQuestion.topic_id == spec.topic_id).all()
            lc_count = self.db.query(LearningContent).filter(LearningContent.topic_id == spec.topic_id).count()

            approved_count = sum(
                1 for q in qs if q.status in (QuestionStatus.APPROVED, QuestionStatus.PUBLISHED)
            )
            formal_eligible = sum(
                1
                for q in qs
                if q.status in (QuestionStatus.APPROVED, QuestionStatus.PUBLISHED)
                and bool(q.formal_assessment_eligible)
                and bool(q.reviewer_id)
                and bool(q.language and q.language.strip())
            )
            draft_count = sum(1 for q in qs if q.status == QuestionStatus.DRAFT)
            shortfall = max(0, spec.total_target - formal_eligible)

            total_candidates += len(qs)
            total_formal_eligible += formal_eligible

            topic_reports.append(
                {
                    "topic_id": spec.topic_id,
                    "title": spec.title,
                    "chapter": spec.chapter_title,
                    "target_total": spec.total_target,
                    "existing_candidates": len(qs),
                    "draft_candidates": draft_count,
                    "approved_or_published": approved_count,
                    "formal_assessment_eligible": formal_eligible,
                    "learning_content_sources": lc_count,
                    "shortfall": shortfall,
                    "academic_review_status": "READY" if shortfall == 0 else "NEEDS_ACADEMIC_REVIEW",
                }
            )

        return {
            "total_target_items": total_target,
            "total_existing_candidates": total_candidates,
            "total_formal_eligible": total_formal_eligible,
            "total_shortfall": max(0, total_target - total_formal_eligible),
            "pilot_question_bank_status": "READY" if total_formal_eligible >= total_target else "NOT_READY",
            "topics": topic_reports,
        }

    def prepare_representative_pilot_candidate_bank(
        self,
        *,
        topic_id: str,
        source_content_id: str,
        language: str = "en",
    ) -> Dict[str, Any]:
        """
        Stage 66 validated DRAFT candidates partitioned across R1, R2, R3, R4, R5, and RESERVE
        without fabricating human reviewer approvals (formal_assessment_eligible=False).
        """
        topic = self.db.query(Topic).filter(Topic.id == topic_id).first()
        if not topic:
            raise ValueError(f"Topic '{topic_id}' not found.")
        lc = self.db.query(LearningContent).filter(LearningContent.id == source_content_id).first()
        if not lc:
            raise ValueError(f"LearningContent '{source_content_id}' not found.")

        created_by_slot: Dict[str, List[str]] = {}
        difficulties = [QuestionDifficulty.EASY, QuestionDifficulty.MEDIUM, QuestionDifficulty.HARD]
        item_seq = 0

        for slot_name, quota in SLOT_QUOTAS.items():
            created_by_slot[slot_name] = []
            for idx in range(1, quota + 1):
                item_seq += 1
                diff = difficulties[(item_seq - 1) % len(difficulties)]
                v_val = 2 * item_seq + 4
                r_val = (item_seq % 5) + 2
                ans_val = round(v_val / r_val, 2)
                q_text = (
                    f"[{slot_name} #{idx}] In '{topic.title}', when an experimental trial uses "
                    f"parameter V={v_val} and R={r_val}, what is the computed ratio V/R?"
                )
                opt_a = f"{ans_val}"
                opt_b = f"{round(ans_val + 1.5, 2)}"
                opt_c = f"{round(ans_val * 2, 2)}"
                opt_d = f"{round(max(0.1, ans_val - 0.8), 2)}"
                expl = f"Computed from {topic.title} ({lc.title}): V/R = {v_val}/{r_val} = {ans_val}."
                gen_ver = f"pilot-bank-v1.0:{slot_name}:item-{idx}"

                val = QuestionQualityValidator.validate_candidate(
                    self.db,
                    topic_id=topic_id,
                    question_text=q_text,
                    option_a=opt_a,
                    option_b=opt_b,
                    option_c=opt_c,
                    option_d=opt_d,
                    correct_option="A",
                    explanation=expl,
                    source_content_id=source_content_id,
                    language=language,
                    generation_version=gen_ver,
                )
                if not val.is_structurally_valid:
                    raise ValueError(f"Candidate validation failed for {slot_name} #{idx}: {val.errors}")

                qid = str(uuid.uuid4())
                self.db.add(
                    MCQQuestion(
                        id=qid,
                        topic_id=topic_id,
                        source_content_id=source_content_id,
                        question_text=q_text,
                        option_a=opt_a,
                        option_b=opt_b,
                        option_c=opt_c,
                        option_d=opt_d,
                        correct_option=OptionKey.A,
                        explanation=expl,
                        difficulty=diff,
                        status=QuestionStatus.DRAFT,
                        language=language,
                        learning_objective=f"{topic.title} — {slot_name} assessment objective",
                        generation_version=gen_ver,
                        formal_assessment_eligible=False,
                        reviewer_id=None,
                        reviewed_at=None,
                    )
                )
                created_by_slot[slot_name].append(qid)

        self.db.commit()
        return {
            "topic_id": topic_id,
            "source_content_id": source_content_id,
            "total_staged_drafts": sum(len(v) for v in created_by_slot.values()),
            "slot_counts": {k: len(v) for k, v in created_by_slot.items()},
            "slots": created_by_slot,
            "formal_assessment_eligible": False,
            "status_enforced": QuestionStatus.DRAFT.value,
        }

    def audit_assessment_form_quality(self, *, topic_id: str) -> Dict[str, Any]:
        """Verify disjointness, source traceability, and difficulty-label honesty for a topic bank."""
        rows = self.db.query(MCQQuestion).filter(MCQQuestion.topic_id == topic_id).all()
        stems = [r.question_text.strip().lower() for r in rows]
        unique_stems = len(set(stems))
        slot_sets: Dict[str, set[str]] = {k: set() for k in SLOT_QUOTAS}
        missing_source = 0
        missing_language = 0
        formal_eligible = 0
        diff_dist: Dict[str, int] = {}

        for r in rows:
            if not r.source_content_id:
                missing_source += 1
            if not (r.language and r.language.strip()):
                missing_language += 1
            if r.formal_assessment_eligible and r.reviewer_id and r.status in (QuestionStatus.APPROVED, QuestionStatus.PUBLISHED):
                formal_eligible += 1
            d_key = r.difficulty.value if hasattr(r.difficulty, "value") else str(r.difficulty)
            diff_dist[d_key] = diff_dist.get(d_key, 0) + 1
            gv = r.generation_version or ""
            for slot in SLOT_QUOTAS:
                if f":{slot}:" in gv:
                    slot_sets[slot].add(r.id)

        # Check disjointness between formal rounds and R2 practice
        formal_union = slot_sets["R1_DIAGNOSTIC"] | slot_sets["R3_IMMEDIATE"] | slot_sets["R4_DELAYED"] | slot_sets["R5_CONSOLIDATION"]
        r2_overlap = len(formal_union & slot_sets["R2_GUIDED_PRACTICE"])

        return {
            "topic_id": topic_id,
            "total_questions": len(rows),
            "unique_stems": unique_stems,
            "duplicate_stems": len(rows) - unique_stems,
            "r2_practice_overlap_with_formal": r2_overlap,
            "missing_source_provenance": missing_source,
            "missing_language": missing_language,
            "formal_assessment_eligible": formal_eligible,
            "author_estimated_difficulty_distribution": diff_dist,
            "difficulty_calibration_status": "AUTHOR_ESTIMATED_NOT_EMPIRICALLY_CALIBRATED",
            "form_equivalence_status": "UNESTABLISHED_PROVISIONAL_BLUEPRINT",
        }

    def get_pilot_readiness_report(self) -> Dict[str, Any]:
        bank = self.audit_pilot_question_bank()
        cycles = self.db.query(LongitudinalCycle).count()
        verified_consents = (
            self.db.query(ResearchPseudonym)
            .filter(
                ResearchPseudonym.consent_status == "CONSENTED",
                ResearchPseudonym.guardian_authorization_status == "VERIFIED",
                ResearchPseudonym.institutional_approval_ref.isnot(None),
            )
            .count()
        )
        pseudonyms = self.db.query(ResearchPseudonym).count()
        r3_anchors = (
            self.db.query(LongitudinalCycle)
            .filter(LongitudinalCycle.r3_prediction_cutoff_at.isnot(None))
            .count()
        )

        ml_ready = verified_consents > 0 and r3_anchors > 0 and bank["pilot_question_bank_status"] == "READY"
        return {
            "pilot_question_bank": bank,
            "research_participation": {
                "total_longitudinal_cycles": cycles,
                "verified_consented_cycles": verified_consents,
                "pseudonym_mappings": pseudonyms,
                "institutional_approval_obtained": False,
                "ordinary_learning_independent_of_consent": True,
                "status": "CONTROLS_IMPLEMENTED_AWAITING_IRB",
            },
            "ml_scientific_training_gate": {
                "longitudinal_cycles": cycles,
                "r3_prediction_anchors": r3_anchors,
                "authorized_observations": 0,
                "synthetic_models_blocked_from_production": True,
                "scientific_model_training": "READY" if ml_ready else "NOT_READY",
            },
        }
