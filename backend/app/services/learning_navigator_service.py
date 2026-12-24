"""
Learning Navigator — Unified Explainable Decision Orchestrator (Sprint 6C).

Connects existing Mistake Notebook, Concept Performance Map, Revision Plans,
Curriculum Coverage/Readiness, and Concept Lab without duplicating engines or
exposing uncalibrated ML forgetting probabilities.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy.orm import Session

from backend.app.domain.enums import RevisionCompletionState
from backend.app.models.adaptive_models import LearningEvent, RevisionPlan, TeacherAction, TopicPerformance
from backend.app.models.competitive_models import CompetitiveAssessmentSession
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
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
        from backend.app.domain.product_scope import SUPPORTED_GRADES
        scoped_grades = [g for g in allowed_grade_numbers if g in SUPPORTED_GRADES]
        if not scoped_grades:
            return None
        stds = (
            self.db.query(Standard)
            .filter(Standard.grade_number.in_(scoped_grades), Standard.is_active == True)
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
                    "estimated_workload_minutes": 0,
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
                    "estimated_workload_minutes": 15,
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
                    "estimated_workload_minutes": 20,
                    "content_availability": target_readiness,
                    "route": "student/mistakes",
                    "completion_criteria": "Demonstrate resolution via an independent follow-up question.",
                }
            )

        # Rule 2b: Competitive Examination Mistakes (when no chapter-exam mistake already leads)
        comp_sessions = (
            self.db.query(CompetitiveAssessmentSession)
            .filter(
                CompetitiveAssessmentSession.student_id == student_id,
                CompetitiveAssessmentSession.status.in_(["SUBMITTED", "EXPIRED"]),
            )
            .order_by(CompetitiveAssessmentSession.started_at.desc())
            .all()
        )
        comp_incorrect_total = sum(
            int((s.submission_payload or {}).get("incorrect_count", 0))
            for s in comp_sessions
            if isinstance(s.submission_payload, dict)
        )
        if comp_incorrect_total > 0 and scoped_since is None and subject_id is None:
            latest_comp = next(
                (s for s in comp_sessions if int((s.submission_payload or {}).get("incorrect_count", 0)) > 0),
                None,
            )
            if latest_comp:
                t_mistakes = (latest_comp.submission_payload or {}).get("topic_mistakes") or {}
                top_comp_topic = max(t_mistakes.items(), key=lambda kv: kv[1])[0] if t_mistakes else latest_comp.exam_code
                candidates.append(
                    {
                        "action_type": "COMPETITIVE_MISTAKE_REVIEW",
                        "topic_id": None,
                        "chapter_id": latest_comp.chapter_id,
                        "target_title": f"{latest_comp.exam_code}: {top_comp_topic}",
                        "reason": f"{comp_incorrect_total} incorrect response(s) observed across submitted competitive exam(s).",
                        "evidence_basis": "COMPETITIVE_EXAM_ERRORS",
                        "evidence_sufficiency": "SUFFICIENT_OBSERVED_EVIDENCE",
                        "supporting_evidence": {"competitive_incorrect_count": comp_incorrect_total},
                        "estimated_workload_minutes": 20,
                        "content_availability": target_readiness,
                        "route": "student/assessments",
                        "completion_criteria": "Review worked NCERT solutions for missed competitive questions.",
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
                    "estimated_workload_minutes": 25,
                    "content_availability": target_readiness,
                    "route": f"student/concept-lab?topic={c['topic_id']}",
                    "completion_criteria": "Study approved explanation/simulation, then pass eligible practice.",
                }
            )

        # Practice frequency & 7-day learning consistency (observed LearningEvents only)
        seven_days_ago = now_utc - timedelta(days=7)
        recent_events = (
            self.db.query(LearningEvent)
            .filter(LearningEvent.student_id == student_id, LearningEvent.timestamp >= seven_days_ago)
            .all()
        )
        active_days_7d = len({ev.timestamp.date() for ev in recent_events if ev.timestamp})
        mastery_rows = self.db.query(TopicPerformance).filter(TopicPerformance.student_id == student_id).all()
        consistency_info = {
            "events_last_7_days": len(recent_events),
            "active_days_last_7_days": active_days_7d,
            "assessed_topics_count": len(mastery_rows),
            "consistency_status": "ACTIVE" if active_days_7d >= 3 else ("LIGHT" if active_days_7d >= 1 else "INACTIVE_7D"),
        }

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
                    "estimated_workload_minutes": 30,
                    "content_availability": eligible_info["readiness"] if eligible_info else target_readiness,
                    "route": "student/pyqs",
                    "completion_criteria": "Complete an independent PYQ or chapter practice set.",
                }
            )

        if mastery_rows and len(recent_events) == 0 and scoped_since is None and subject_id is None and not candidates:
            eligible_info = self._find_any_eligible_chapter(allowed_grade_numbers)
            if eligible_info:
                ch = eligible_info["chapter"]
                candidates.append(
                    {
                        "action_type": "CONSISTENCY_PRACTICE",
                        "topic_id": None,
                        "chapter_id": ch.id,
                        "target_title": f"Ch. {ch.chapter_number}: {ch.title}",
                        "reason": "No learning events recorded in the past 7 days; complete a short practice check to maintain recall.",
                        "evidence_basis": "PRACTICE_CONSISTENCY_GAP",
                        "evidence_sufficiency": "SUFFICIENT_OBSERVED_EVIDENCE",
                        "supporting_evidence": consistency_info,
                        "estimated_workload_minutes": 15,
                        "content_availability": eligible_info["readiness"],
                        "route": "student/practice",
                        "completion_criteria": "Complete 5 approved practice questions.",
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
                        "estimated_workload_minutes": 0,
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
                        "estimated_workload_minutes": 15,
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
                    "estimated_workload_minutes": 15,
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
            "learning_consistency": consistency_info,
            "intelligence_layers": {
                "observed_performance": {
                    "unresolved_mistakes": len(unresolved),
                    "due_revisions": len(due_revs),
                    "competitive_incorrect_count": comp_incorrect_total,
                    "events_last_7_days": len(recent_events),
                },
                "deterministic_recommendations": f"ACTIVE ({self.POLICY_VERSION})",
                "scientific_ml_predictions": "NOT_READY",
            },
            "research_consent_required": False,
            "governance_note": (
                "Deterministic evidence-based Learning Navigator. Never classifies unassessed students as weak, "
                "never treats page views as mastery, and never exposes uncalibrated ML forgetting probabilities."
            ),
        }

    def build_study_plan(
        self,
        *,
        student_id: str,
        allowed_grade_numbers: Sequence[int],
        daily_budget_minutes: int = 60,
        horizon_days: int = 7,
        academic_goal: str = "BALANCED_MASTERY",
        rest_days: Optional[Sequence[str]] = None,
        include_breaks: bool = True,
    ) -> Dict[str, Any]:
        """
        Build a bounded daily & weekly study plan without excessive workloads,
        punitive streak mechanics, or fabricated productivity scores.
        """
        safe_budget = max(15, min(180, int(daily_budget_minutes)))
        safe_horizon = max(1, min(14, int(horizon_days)))
        nav = self.recommend_pathway(student_id=student_id, allowed_grade_numbers=allowed_grade_numbers)

        # Collect concrete pending tasks with duplicate prevention
        pool: List[Dict[str, Any]] = []
        seen_keys: set[tuple[str, str]] = set()
        for idx, ta in enumerate(nav.get("teacher_assigned_activities") or []):
            ta_key = ("TEACHER_ASSIGNED", str(ta.get("id") or ""))
            if ta_key in seen_keys:
                continue
            seen_keys.add(ta_key)
            pool.append(
                {
                    "task_id": f"ta-{ta['id']}",
                    "kind": "TEACHER_ASSIGNED",
                    "title": ta.get("title") or "Teacher Assignment",
                    "estimated_minutes": 25,
                    "route": "student/assignments",
                    "due_date": ta.get("due_date"),
                    "priority": idx,
                    "reschedulable": False,
                }
            )

        now_utc = datetime.now(timezone.utc)
        pending_revs = (
            self.db.query(RevisionPlan, Topic)
            .join(Topic, Topic.id == RevisionPlan.topic_id)
            .filter(
                RevisionPlan.student_id == student_id,
                RevisionPlan.completion_state == RevisionCompletionState.PENDING,
            )
            .order_by(RevisionPlan.recommended_revision_at.asc())
            .all()
        )
        rev_topic_ids: set[str] = set()
        for rev_row, rev_topic in pending_revs[:7]:
            rev_topic_ids.add(str(rev_row.topic_id))
            seen_keys.add(("COMPLETE_REVISION", str(rev_row.topic_id)))
            pool.append(
                {
                    "task_id": f"rev-{rev_row.id}",
                    "revision_plan_id": rev_row.id,
                    "kind": "REVISION",
                    "title": f"Revise: {rev_topic.title}",
                    "estimated_minutes": 15,
                    "route": "student/revision",
                    "scheduled_date": rev_row.recommended_revision_at.date().isoformat(),
                    "priority": 10,
                    "reschedulable": True,
                }
            )

        nav_actions = [nav["primary_action"]] + list(nav.get("secondary_actions") or [])
        for idx, act in enumerate(nav_actions):
            if not act:
                continue
            act_kind = str(act.get("action_type") or "")
            target_ref = str(act.get("target_id") or act.get("topic_id") or act.get("target_title") or "")
            if act_kind == "COMPLETE_REVISION" and target_ref in rev_topic_ids:
                continue
            dedup_key = (act_kind, target_ref)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)
            est_raw = act.get("estimated_workload_minutes")
            est_val = 0 if act_kind in ("INSUFFICIENT_CONTENT", "INSUFFICIENT_EVIDENCE") else (
                int(est_raw) if est_raw is not None else 20
            )
            pool.append(
                {
                    "task_id": f"nav-{idx}-{act_kind}",
                    "kind": act_kind,
                    "title": act["target_title"],
                    "reason": act["reason"],
                    "estimated_minutes": est_val,
                    "route": act["route"],
                    "priority": 20 + idx,
                    "reschedulable": False,
                }
            )

        rest_tokens = {str(r).strip().lower() for r in (rest_days or []) if str(r).strip()}
        break_reserve = (10 if safe_budget >= 90 else 5) if (include_breaks and safe_budget >= 45) else 0
        effective_budget = max(15, safe_budget - break_reserve)

        today_date = now_utc.date()
        weekly_schedule: List[Dict[str, Any]] = []
        remaining = list(pool)
        for day_offset in range(safe_horizon):
            d_obj = today_date + timedelta(days=day_offset)
            d_iso = d_obj.isoformat()
            weekday_name = d_obj.strftime("%A").lower()
            if d_iso.lower() in rest_tokens or weekday_name in rest_tokens:
                weekly_schedule.append(
                    {
                        "date": d_iso,
                        "is_rest_day": True,
                        "planned_minutes": 0,
                        "break_minutes": 0,
                        "budget_minutes": safe_budget,
                        "tasks": [],
                    }
                )
                continue

            day_tasks: List[Dict[str, Any]] = []
            used_min = 0
            next_remaining: List[Dict[str, Any]] = []
            for t in remaining:
                sched_date = t.get("scheduled_date")
                if sched_date and d_iso < str(sched_date):
                    next_remaining.append(t)
                    continue
                if t.get("kind") in ("INSUFFICIENT_CONTENT", "INSUFFICIENT_EVIDENCE"):
                    est = 0
                else:
                    raw_min = t.get("estimated_minutes")
                    est = max(5, int(raw_min if raw_min is not None else 15))
                if used_min + est <= effective_budget and len(day_tasks) < 4:
                    day_tasks.append({**t, "planned_date": d_iso})
                    used_min += est
                else:
                    next_remaining.append(t)
            remaining = next_remaining
            weekly_schedule.append(
                {
                    "date": d_iso,
                    "is_rest_day": False,
                    "planned_minutes": used_min,
                    "break_minutes": break_reserve if used_min >= 30 else 0,
                    "budget_minutes": safe_budget,
                    "tasks": day_tasks,
                }
            )

        return {
            "daily_budget_minutes": safe_budget,
            "horizon_days": safe_horizon,
            "academic_goal": academic_goal,
            "include_breaks": include_breaks,
            "rest_days": sorted(rest_tokens),
            "today_plan": weekly_schedule[0] if weekly_schedule else {"date": today_date.isoformat(), "planned_minutes": 0, "tasks": []},
            "weekly_schedule": weekly_schedule,
            "intelligence_layers": nav["intelligence_layers"],
            "learning_consistency": nav["learning_consistency"],
            "punitive_streaks_enabled": False,
            "fabricated_productivity_scores": False,
        }

    def reschedule_revision_task(
        self,
        *,
        student_id: str,
        revision_plan_id: str,
        target_date_iso: str,
    ) -> Dict[str, Any]:
        """Reschedule a student-owned pending RevisionPlan without punitive penalties."""
        rev = (
            self.db.query(RevisionPlan)
            .filter(RevisionPlan.id == revision_plan_id, RevisionPlan.student_id == student_id)
            .first()
        )
        if not rev:
            raise LookupError(f"RevisionPlan '{revision_plan_id}' not found for student.")
        if rev.completion_state != RevisionCompletionState.PENDING:
            raise ValueError("Only PENDING revision tasks can be rescheduled.")
        parsed_day = date.fromisoformat(target_date_iso.strip())
        if parsed_day < datetime.now(timezone.utc).date():
            raise ValueError("Target reschedule date cannot be in the past.")
        rev.recommended_revision_at = datetime(
            parsed_day.year, parsed_day.month, parsed_day.day, 9, 0, 0, tzinfo=timezone.utc
        )
        self.db.commit()
        return {
            "revision_plan_id": rev.id,
            "scheduled_date": parsed_day.isoformat(),
            "completion_state": rev.completion_state.value if hasattr(rev.completion_state, "value") else str(rev.completion_state),
        }
