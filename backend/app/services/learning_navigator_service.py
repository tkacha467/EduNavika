"""
Learning Navigator — Unified Explainable Decision Orchestrator (Sprint 6C).

Connects existing Mistake Notebook, Concept Performance Map, Revision Plans,
Curriculum Coverage/Readiness, and Concept Lab without duplicating engines or
exposing uncalibrated ML forgetting probabilities.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy.orm import Session

from backend.app.domain.enums import RevisionCompletionState
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.adaptive_models import RevisionPlan, TeacherAction
from backend.app.models.institutional_models import StudentEnrollment
from backend.app.services.chapter_exam_service import ChapterExamService
from backend.app.services.curriculum_promotion_service import CurriculumPromotionService


class LearningNavigatorService:
    """Deterministic, explainable learning-pathway orchestrator."""

    POLICY_VERSION = "sprint6c-navigator-v1.0"

    def __init__(self, db: Session):
        self.db = db
        self.exam_svc = ChapterExamService(db)

    def _find_any_eligible_chapter(self, allowed_grade_numbers: Sequence[int]) -> Optional[Dict[str, Any]]:
        stds = (
            self.db.query(Standard)
            .filter(Standard.grade_number.in_(list(allowed_grade_numbers)), Standard.is_active == True)
            .all()
        )
        std_ids = [s.id for s in stds]
        if not std_ids:
            return None
        chs = (
            self.db.query(Chapter)
            .join(Subject, Chapter.subject_id == Subject.id)
            .filter(Subject.standard_id.in_(std_ids), Chapter.is_active == True)
            .order_by(Chapter.chapter_number.asc())
            .limit(40)
            .all()
        )
        for ch in chs:
            r = CurriculumPromotionService.compute_chapter_readiness(self.db, ch)
            if r["approved_learning_content_count"] > 0 or r["eligible_practice_count"] > 0:
                return {"chapter": ch, "readiness": r}
        return None

    @staticmethod
    def _parse_iso_dt(raw: Any) -> Optional[datetime]:
        if isinstance(raw, datetime):
            return raw.replace(tzinfo=timezone.utc) if raw.tzinfo is None else raw.astimezone(timezone.utc)
        if not raw or not isinstance(raw, str):
            return None
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
        except Exception:
            return None

    def _list_active_teacher_assignments(self, student_id: str, now_utc: datetime) -> List[Dict[str, Any]]:
        rows = (
            self.db.query(TeacherAction, Topic, Chapter)
            .join(Topic, Topic.id == TeacherAction.topic_id)
            .outerjoin(Chapter, Chapter.id == TeacherAction.chapter_id)
            .filter(
                TeacherAction.student_id == student_id,
                TeacherAction.intervention_kind.isnot(None),
                TeacherAction.status.in_(["ASSIGNED", "IN_PROGRESS"]),
            )
            .order_by(TeacherAction.due_at.asc(), TeacherAction.created_at.desc())
            .all()
        )
        out: List[Dict[str, Any]] = []
        for act, top, ch in rows:
            if act.institution_id and act.section_id:
                enr = (
                    self.db.query(StudentEnrollment.id)
                    .filter(
                        StudentEnrollment.student_id == student_id,
                        StudentEnrollment.institution_id == act.institution_id,
                        StudentEnrollment.section_id == act.section_id,
                        StudentEnrollment.status == "ACTIVE",
                    )
                    .first()
                )
                if not enr:
                    continue
            due_dt = self._parse_iso_dt(act.due_at)
            effective_status = "OVERDUE" if (due_dt and due_dt < now_utc and act.status in ("ASSIGNED", "IN_PROGRESS")) else (act.status or "ASSIGNED")
            kind = act.intervention_kind or "TARGETED_PRACTICE"
            route = "student/exams" if kind == "CHAPTER_ASSESSMENT" else (
                "student/mistakes" if kind == "MISTAKE_REMEDIATION" else (
                    "student/revision" if kind == "REVISION_ASSIGNMENT" else "student/practice"
                )
            )
            out.append(
                {
                    "id": act.id,
                    "source": "TEACHER_ASSIGNED",
                    "intervention_kind": kind,
                    "status": effective_status,
                    "topic_id": act.topic_id,
                    "topic_title": top.title if top else None,
                    "chapter_id": act.chapter_id or (top.chapter_id if top else None),
                    "chapter_title": ch.title if ch else None,
                    "subject_id": act.subject_id,
                    "institution_id": act.institution_id,
                    "section_id": act.section_id,
                    "assignment_scope": act.assignment_scope or "INDIVIDUAL",
                    "reason": act.reason or act.note or "Assigned by teacher",
                    "due_at": act.due_at.isoformat() if act.due_at else None,
                    "created_at": act.created_at.isoformat() if act.created_at else None,
                    "route": route,
                }
            )
        return out

    def recommend_pathway(
        self,
        *,
        student_id: str,
        allowed_grade_numbers: Sequence[int],
        topic_id: Optional[str] = None,
        chapter_id: Optional[str] = None,
        since_dt: Optional[datetime] = None,
        subject_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        # 1. Optional target chapter/topic content-availability check
        target_readiness: Optional[Dict[str, Any]] = None
        target_chapter: Optional[Chapter] = None
        target_topic: Optional[Topic] = None

        if topic_id:
            target_topic = self.db.query(Topic).filter(Topic.id == topic_id).first()
            if target_topic:
                target_chapter = self.db.query(Chapter).filter(Chapter.id == target_topic.chapter_id).first()
        elif chapter_id:
            target_chapter = self.db.query(Chapter).filter(Chapter.id == chapter_id).first()

        if target_chapter:
            target_readiness = CurriculumPromotionService.compute_chapter_readiness(self.db, target_chapter)
            if (
                target_readiness["approved_learning_content_count"] == 0
                and target_readiness["eligible_practice_count"] == 0
            ):
                primary = {
                    "action_type": "INSUFFICIENT_CONTENT",
                    "topic_id": target_topic.id if target_topic else None,
                    "chapter_id": target_chapter.id,
                    "target_title": target_topic.title if target_topic else target_chapter.title,
                    "reason": (
                        "No academically approved learning passages or eligible practice questions "
                        "are currently available for this chapter. Draft and quarantined items are excluded."
                    ),
                    "evidence_basis": "CONTENT_UNAVAILABLE",
                    "evidence_sufficiency": "NO_APPROVED_CONTENT",
                    "supporting_evidence": {"approved_learning": 0, "eligible_practice": 0},
                    "content_availability": target_readiness,
                    "route": "student/exams",
                    "completion_criteria": "Await academic approval or select another eligible chapter.",
                }
                return {
                    "policy_version": self.POLICY_VERSION,
                    "primary_action": primary,
                    "secondary_actions": [],
                    "alternative_action": None,
                    "research_consent_required": False,
                    "governance_note": (
                        "Deterministic content-gated navigator. Ordinary learning is independent of research consent "
                        "and never exposes draft, quarantined, or uncalibrated ML predictions."
                    ),
                }

        # 2. Gather existing observed student evidence (never fabricated)
        nb = self.exam_svc.get_mistake_notebook(student_id=student_id)
        cmap = self.exam_svc.get_concept_performance_map(
            student_id=student_id, allowed_grade_numbers=allowed_grade_numbers
        )
        now_utc = datetime.now(timezone.utc)
        scoped_since = self._parse_iso_dt(since_dt) if since_dt else None
        subject_topic_ids: Optional[set[str]] = None
        if subject_id:
            subject_topic_ids = {
                row[0]
                for row in (
                    self.db.query(Topic.id)
                    .join(Chapter, Chapter.id == Topic.chapter_id)
                    .filter(Chapter.subject_id == subject_id)
                    .all()
                )
            }

        rev_q = (
            self.db.query(RevisionPlan, Topic)
            .join(Topic, Topic.id == RevisionPlan.topic_id)
            .filter(
                RevisionPlan.student_id == student_id,
                RevisionPlan.completion_state == RevisionCompletionState.PENDING,
                RevisionPlan.recommended_revision_at <= now_utc,
            )
        )
        if subject_topic_ids is not None:
            rev_q = rev_q.filter(RevisionPlan.topic_id.in_(list(subject_topic_ids)) if subject_topic_ids else RevisionPlan.topic_id == "__none__")
        if scoped_since is not None:
            rev_q = rev_q.filter(RevisionPlan.recommended_revision_at >= scoped_since)
        due_revs = rev_q.order_by(RevisionPlan.recommended_revision_at.asc()).all()

        candidates: List[Dict[str, Any]] = []

        # Rule 1: Due Scheduled Revision
        if due_revs:
            rev_row, rev_topic = due_revs[0]
            candidates.append(
                {
                    "action_type": "SCHEDULED_REVISION",
                    "topic_id": rev_topic.id,
                    "chapter_id": rev_topic.chapter_id,
                    "target_title": f"{rev_topic.title}",
                    "reason": f"Scheduled revision is due (target date {rev_row.recommended_revision_at.date().isoformat()}).",
                    "evidence_basis": "DUE_REVISION_PLAN",
                    "evidence_sufficiency": "SUFFICIENT_OBSERVED_EVIDENCE",
                    "supporting_evidence": {"due_revisions": len(due_revs)},
                    "content_availability": target_readiness,
                    "route": "student/revision",
                    "completion_criteria": "Complete the scheduled revision check for this topic.",
                }
            )

        # Rule 2: Unresolved Observed Mistakes -> TARGETED_REMEDIATION
        unresolved = [e for e in nb["entries"] if not e["resolved"]]
        if subject_topic_ids is not None:
            unresolved = [e for e in unresolved if e.get("topic_id") in subject_topic_ids]
        if scoped_since is not None:
            unresolved = [
                e for e in unresolved
                if (dt := self._parse_iso_dt(e.get("last_attempted_at"))) is not None and dt >= scoped_since
            ]
        if topic_id and not subject_id and scoped_since is None:
            unresolved = [e for e in unresolved if e.get("topic_id") == topic_id] or unresolved
        elif topic_id:
            unresolved = [e for e in unresolved if e.get("topic_id") == topic_id]
        if unresolved:
            top = unresolved[0]
            candidates.append(
                {
                    "action_type": "TARGETED_REMEDIATION",
                    "topic_id": top.get("topic_id"),
                    "chapter_id": top.get("chapter_id"),
                    "target_title": f"{top['topic_title']} ({top['chapter_title']})",
                    "reason": (
                        f"{top['incorrect_count']} observed incorrect attempt(s) remain unresolved."
                        if top["incorrect_count"] > 0
                        else "Unattempted examination item requires targeted review."
                    ),
                    "evidence_basis": top["classification"],
                    "evidence_sufficiency": "SUFFICIENT_OBSERVED_EVIDENCE",
                    "supporting_evidence": {"unresolved_mistakes": len(unresolved)},
                    "content_availability": target_readiness,
                    "route": "student/mistakes",
                    "completion_criteria": "Demonstrate resolution via an independent follow-up question.",
                }
            )

        # Rule 3: Weak Observed Concepts -> LEARN_CONCEPT or FOUNDATIONAL_PRACTICE
        concepts = list(cmap["concepts"])
        if subject_topic_ids is not None:
            concepts = [c for c in concepts if c.get("topic_id") in subject_topic_ids]
        if scoped_since is not None:
            concepts = [
                c for c in concepts
                if (dt := self._parse_iso_dt(c.get("last_attempted_at"))) is not None and dt >= scoped_since
            ]
        weak = [c for c in concepts if c["evidence_status"] == "NEEDS_PRACTICE"]
        for c in weak[:2]:
            candidates.append(
                {
                    "action_type": "LEARN_CONCEPT",
                    "topic_id": c["topic_id"],
                    "chapter_id": None,
                    "target_title": f"{c['concept_title']} ({c['subject_name']})",
                    "reason": f"Observed {c['correct_count']}/{c['attempt_count']} correct; review core concept before re-testing.",
                    "evidence_basis": "NEEDS_PRACTICE",
                    "evidence_sufficiency": "SUFFICIENT_OBSERVED_EVIDENCE",
                    "supporting_evidence": {"correct_count": c["correct_count"], "attempt_count": c["attempt_count"]},
                    "content_availability": target_readiness,
                    "route": f"student/concept-lab?topic={c['topic_id']}",
                    "completion_criteria": "Study approved explanation/simulation, then pass eligible practice.",
                }
            )

        # Rule 4: Strong Observed Concepts -> ELIGIBLE_ASSESSMENT / APPLICATION_PRACTICE
        strong = [c for c in concepts if c["evidence_status"] == "STRONG"]
        if strong and not weak and not unresolved and not due_revs:
            top_s = strong[0]
            eligible_info = self._find_any_eligible_chapter(allowed_grade_numbers)
            has_formal = bool(eligible_info and eligible_info["readiness"]["formal_assessment_eligible_count"] > 0)
            candidates.append(
                {
                    "action_type": "ELIGIBLE_ASSESSMENT" if has_formal else "APPLICATION_PRACTICE",
                    "topic_id": top_s["topic_id"],
                    "chapter_id": None,
                    "target_title": f"{top_s['concept_title']} ({top_s['subject_name']})",
                    "reason": f"Strong observed accuracy ({top_s['correct_count']}/{top_s['attempt_count']}); ready for higher-application practice.",
                    "evidence_basis": "STRONG_OBSERVED_PERFORMANCE",
                    "evidence_sufficiency": "SUFFICIENT_OBSERVED_EVIDENCE",
                    "supporting_evidence": {"correct_count": top_s["correct_count"], "attempt_count": top_s["attempt_count"]},
                    "content_availability": eligible_info["readiness"] if eligible_info else target_readiness,
                    "route": "student/pyqs",
                    "completion_criteria": "Complete an independent PYQ or chapter practice set.",
                }
            )

        # Rule 5: New / Unassessed Student -> INSUFFICIENT_EVIDENCE (never classify as weak!)
        if not candidates:
            eligible_info = self._find_any_eligible_chapter(allowed_grade_numbers)
            if not eligible_info:
                candidates.append(
                    {
                        "action_type": "INSUFFICIENT_CONTENT",
                        "topic_id": None,
                        "chapter_id": None,
                        "target_title": "Curriculum Content Pending Academic Review",
                        "reason": "No approved learning passages or practice questions are published in your standard yet.",
                        "evidence_basis": "CONTENT_UNAVAILABLE",
                        "evidence_sufficiency": "INSUFFICIENT_EVIDENCE",
                        "supporting_evidence": {"attempt_count": 0},
                        "content_availability": None,
                        "route": "student/exams",
                        "completion_criteria": "Await academic review or explore Concept Lab simulations.",
                    }
                )
            else:
                ch = eligible_info["chapter"]
                candidates.append(
                    {
                        "action_type": "INSUFFICIENT_EVIDENCE",
                        "topic_id": None,
                        "chapter_id": ch.id,
                        "target_title": f"Ch. {ch.chapter_number}: {ch.title}",
                        "reason": "Insufficient assessment history to infer mastery. Take an eligible diagnostic practice set first.",
                        "evidence_basis": "DIAGNOSTIC_EVIDENCE_COLLECTION",
                        "evidence_sufficiency": "INSUFFICIENT_EVIDENCE",
                        "supporting_evidence": {"attempt_count": 0},
                        "content_availability": eligible_info["readiness"],
                        "route": "student/exams",
                        "completion_criteria": "Submit an eligible chapter practice exam to establish observed evidence.",
                    }
                )

        # Always include Concept Simulation as a clean alternative when not already primary
        if all(a["action_type"] != "CONCEPT_SIMULATION" for a in candidates):
            candidates.append(
                {
                    "action_type": "CONCEPT_SIMULATION",
                    "topic_id": target_topic.id if target_topic else None,
                    "chapter_id": target_chapter.id if target_chapter else None,
                    "target_title": "Interactive Concept Lab",
                    "reason": "Explore interactive scientific models alongside approved curriculum notes.",
                    "evidence_basis": "CONCEPT_EXPLORATION",
                    "evidence_sufficiency": candidates[0]["evidence_sufficiency"],
                    "supporting_evidence": {},
                    "content_availability": target_readiness,
                    "route": "student/concept-lab",
                    "completion_criteria": "Explore simulation parameters and follow up with eligible practice.",
                }
            )

        primary = candidates[0]
        alternative = candidates[1] if len(candidates) > 1 else None
        teacher_assigned = (
            self._list_active_teacher_assignments(student_id, now_utc)
            if (scoped_since is None and subject_id is None)
            else []
        )
        return {
            "policy_version": self.POLICY_VERSION,
            "primary_action": primary,
            "alternative_action": alternative,
            "secondary_actions": candidates[1:4],
            "teacher_assigned_activities": teacher_assigned,
            "research_consent_required": False,
            "governance_note": (
                "Deterministic evidence-based Learning Navigator. Never classifies unassessed students as weak, "
                "never treats page views as mastery, and never exposes uncalibrated ML forgetting probabilities."
            ),
        }
