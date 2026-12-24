"""
Sprint 7E: Teacher Intervention & Assessment Assignment Engine.

Reuses TeacherAction, RevisionPlan, StudentEnrollment, CurriculumPromotionService,
and CompetitiveAssessmentSession to deliver governed, evidence-backed interventions.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.domain.enums import RevisionCompletionState, TeacherActionType
from backend.app.models.adaptive_models import RevisionPlan, TeacherAction
from backend.app.models.competitive_models import CompetitiveAssessmentResponse, CompetitiveAssessmentSession
from backend.app.models.core_models import StudentProfile, TeacherProfile, User
from backend.app.models.curriculum_models import Chapter, Topic
from backend.app.models.institutional_models import StudentEnrollment
from backend.app.services.curriculum_promotion_service import CurriculumPromotionService
from backend.app.services.teacher_intelligence_service import TeacherIntelligenceService

VALID_INTERVENTION_KINDS = frozenset({
    "TARGETED_PRACTICE",
    "MISTAKE_REMEDIATION",
    "REVISION_ASSIGNMENT",
    "CHAPTER_ASSESSMENT",
})

_KIND_TO_ACTION_TYPE = {
    "TARGETED_PRACTICE": TeacherActionType.ASSIGN_PRACTICE,
    "MISTAKE_REMEDIATION": TeacherActionType.REVIEW_PERFORMANCE,
    "REVISION_ASSIGNMENT": TeacherActionType.RECOMMEND_REVISION,
    "CHAPTER_ASSESSMENT": TeacherActionType.ASSIGN_PRACTICE,
}


def _to_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _derive_status(row: TeacherAction, now_utc: datetime) -> str:
    st = (row.status or "ASSIGNED").upper()
    if st in ("ASSIGNED", "IN_PROGRESS"):
        due = _to_utc(row.due_at)
        if due is not None and due < now_utc:
            return "OVERDUE"
    return st


class TeacherInterventionService:
    """Governed teacher intervention creation, tracking, and student evidence-backed completion."""

    def __init__(self, db: Session):
        self.db = db
        self.intel = TeacherIntelligenceService(db)

    def _validate_target_content(
        self,
        *,
        subject_id: str,
        intervention_kind: str,
        topic_id: Optional[str],
        chapter_id: Optional[str],
    ) -> tuple[Topic, Chapter, Dict[str, Any]]:
        if intervention_kind not in VALID_INTERVENTION_KINDS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid intervention_kind '{intervention_kind}'.",
            )

        topic: Optional[Topic] = None
        chapter: Optional[Chapter] = None

        from backend.app.domain.product_scope import (
            get_active_supported_chapter,
            get_active_supported_topic,
        )

        if topic_id:
            topic = get_active_supported_topic(self.db, topic_id)
            if not topic:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found, inactive, or outside active Standard 11-12 scope.")
            chapter = get_active_supported_chapter(self.db, topic.chapter_id)
            if not chapter:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent chapter not found or outside active Standard 11-12 scope.")
            if chapter_id and chapter.id != chapter_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Topic does not belong to the specified chapter.",
                )
        elif chapter_id:
            chapter = get_active_supported_chapter(self.db, chapter_id)
            if not chapter:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chapter not found, inactive, or outside active Standard 11-12 scope.")
            topic = (
                self.db.query(Topic)
                .filter(Topic.chapter_id == chapter.id, Topic.is_active == True)
                .order_by(Topic.topic_order.asc())
                .first()
            )
            if not topic:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Chapter has no active topics to anchor the assignment.",
                )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Either topic_id or chapter_id is required.",
            )

        if chapter.subject_id != subject_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Target content does not belong to the authorized subject.",
            )

        readiness = CurriculumPromotionService.compute_chapter_readiness(self.db, chapter)
        if intervention_kind in ("TARGETED_PRACTICE", "MISTAKE_REMEDIATION", "CHAPTER_ASSESSMENT"):
            if readiness["eligible_practice_count"] <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Cannot assign unapproved, draft, or quarantined content. "
                        "Chapter has 0 eligible approved practice/assessment items."
                    ),
                )
        elif intervention_kind == "REVISION_ASSIGNMENT":
            if readiness["approved_learning_content_count"] <= 0 and readiness["eligible_practice_count"] <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot assign revision for content without approved learning passages or eligible practice.",
                )

        return topic, chapter, readiness

    def create_intervention(
        self,
        *,
        user: User,
        institution_id: str,
        section_id: str,
        subject_id: str,
        intervention_kind: str,
        assignment_scope: str,
        reason: str,
        topic_id: Optional[str] = None,
        chapter_id: Optional[str] = None,
        student_id: Optional[str] = None,
        due_at: Optional[datetime] = None,
        supporting_evidence: Optional[Dict[str, Any]] = None,
        note: Optional[str] = None,
    ) -> Dict[str, Any]:
        scope = (assignment_scope or "INDIVIDUAL").upper()
        if scope not in ("INDIVIDUAL", "CLASSROOM"):
            raise HTTPException(status_code=400, detail="assignment_scope must be INDIVIDUAL or CLASSROOM.")

        _, sec, ay = self.intel._verify_active_cohort_context(
            user=user,
            institution_id=institution_id,
            section_id=section_id,
            subject_id=subject_id,
        )

        tp = self.db.query(TeacherProfile).filter(TeacherProfile.user_id == user.id).first()
        if not tp:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher profile required.")

        topic, chapter, readiness = self._validate_target_content(
            subject_id=subject_id,
            intervention_kind=intervention_kind,
            topic_id=topic_id,
            chapter_id=chapter_id,
        )

        # Target active enrollments in this exact institution + section
        enr_q = self.db.query(StudentEnrollment).filter(
            StudentEnrollment.institution_id == institution_id,
            StudentEnrollment.academic_year_id == ay.id,
            StudentEnrollment.section_id == sec.id,
            StudentEnrollment.status == "ACTIVE",
        )
        if scope == "INDIVIDUAL":
            if not student_id:
                raise HTTPException(status_code=400, detail="student_id is required for INDIVIDUAL assignments.")
            enr = enr_q.filter(StudentEnrollment.student_id == student_id).first()
            if not enr:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: Student is not actively enrolled in this institution section.",
                )
            target_enrollments = [enr]
        else:
            target_enrollments = enr_q.all()
            if not target_enrollments:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="No actively enrolled students in this section.",
                )

        now_utc = datetime.now(timezone.utc)
        due_utc = _to_utc(due_at) or (now_utc + timedelta(days=7))
        batch_id = str(uuid.uuid4()) if scope == "CLASSROOM" else None
        action_type = _KIND_TO_ACTION_TYPE[intervention_kind]

        created_rows: List[TeacherAction] = []
        skipped_duplicates = 0

        for enr in target_enrollments:
            dup = (
                self.db.query(TeacherAction.id)
                .filter(
                    TeacherAction.student_id == enr.student_id,
                    TeacherAction.institution_id == institution_id,
                    TeacherAction.section_id == section_id,
                    TeacherAction.subject_id == subject_id,
                    TeacherAction.topic_id == topic.id,
                    TeacherAction.intervention_kind == intervention_kind,
                    TeacherAction.status.in_(["ASSIGNED", "IN_PROGRESS"]),
                )
                .first()
            )
            if dup:
                skipped_duplicates += 1
                if scope == "INDIVIDUAL":
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="An active intervention of this type is already assigned to this student for this topic.",
                    )
                continue

            rev_plan_id: Optional[str] = None
            if intervention_kind == "REVISION_ASSIGNMENT":
                rev = RevisionPlan(
                    id=str(uuid.uuid4()),
                    student_id=enr.student_id,
                    topic_id=topic.id,
                    recommended_revision_at=due_utc,
                    completion_state=RevisionCompletionState.PENDING,
                    reason=f"[Teacher Assigned] {reason}",
                )
                self.db.add(rev)
                self.db.flush()
                rev_plan_id = rev.id

            act = TeacherAction(
                id=str(uuid.uuid4()),
                teacher_id=tp.id,
                student_id=enr.student_id,
                topic_id=topic.id,
                action_type=action_type,
                note=note or reason,
                institution_id=institution_id,
                academic_year_id=ay.id,
                section_id=section_id,
                subject_id=subject_id,
                chapter_id=chapter.id,
                assignment_scope=scope,
                classroom_batch_id=batch_id,
                intervention_kind=intervention_kind,
                status="ASSIGNED",
                reason=reason,
                supporting_evidence=supporting_evidence or {
                    "source": "TEACHER_OBSERVED_COHORT_EVIDENCE",
                    "content_readiness": readiness.get("primary_state"),
                },
                due_at=due_utc,
                revision_plan_id=rev_plan_id,
            )
            self.db.add(act)
            created_rows.append(act)

        if not created_rows:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="All enrolled students already have an active assignment for this topic and intervention kind.",
            )

        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Concurrent duplicate active intervention detected for this student and topic.",
            ) from exc
        for r in created_rows:
            self.db.refresh(r)

        return {
            "created_count": len(created_rows),
            "skipped_duplicates": skipped_duplicates,
            "classroom_batch_id": batch_id,
            "interventions": [self._serialize_action(r, topic=topic, chapter=chapter, now_utc=now_utc) for r in created_rows],
        }

    def _serialize_action(
        self,
        row: TeacherAction,
        *,
        topic: Optional[Topic] = None,
        chapter: Optional[Chapter] = None,
        roll_number: Optional[str] = None,
        now_utc: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        now_utc = now_utc or datetime.now(timezone.utc)
        eff = _derive_status(row, now_utc)
        return {
            "id": row.id,
            "teacher_id": row.teacher_id,
            "student_id": row.student_id,
            "roll_number": roll_number,
            "institution_id": row.institution_id,
            "academic_year_id": row.academic_year_id,
            "section_id": row.section_id,
            "subject_id": row.subject_id,
            "chapter_id": row.chapter_id,
            "chapter_title": chapter.title if chapter else None,
            "topic_id": row.topic_id,
            "topic_title": topic.title if topic else None,
            "assignment_scope": row.assignment_scope or "INDIVIDUAL",
            "classroom_batch_id": row.classroom_batch_id,
            "intervention_kind": row.intervention_kind or "TARGETED_PRACTICE",
            "status": eff,
            "stored_status": row.status or "ASSIGNED",
            "reason": row.reason or row.note,
            "supporting_evidence": row.supporting_evidence,
            "completion_evidence": row.completion_evidence,
            "revision_plan_id": row.revision_plan_id,
            "due_at": row.due_at.isoformat() if row.due_at else None,
            "started_at": row.started_at.isoformat() if row.started_at else None,
            "completed_at": row.completed_at.isoformat() if row.completed_at else None,
            "cancelled_at": row.cancelled_at.isoformat() if row.cancelled_at else None,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "research_consent_required": False,
        }

    def list_cohort_interventions(
        self,
        *,
        user: User,
        institution_id: str,
        section_id: str,
        subject_id: str,
    ) -> Dict[str, Any]:
        self.intel._verify_active_cohort_context(
            user=user,
            institution_id=institution_id,
            section_id=section_id,
            subject_id=subject_id,
        )
        rows = (
            self.db.query(TeacherAction, Topic, Chapter)
            .join(Topic, Topic.id == TeacherAction.topic_id)
            .outerjoin(Chapter, Chapter.id == TeacherAction.chapter_id)
            .filter(
                TeacherAction.institution_id == institution_id,
                TeacherAction.section_id == section_id,
                TeacherAction.subject_id == subject_id,
                TeacherAction.intervention_kind.isnot(None),
            )
            .order_by(TeacherAction.created_at.desc())
            .all()
        )
        enr_rolls = {
            r[0]: r[1]
            for r in self.db.query(StudentEnrollment.student_id, StudentEnrollment.roll_number)
            .filter(
                StudentEnrollment.institution_id == institution_id,
                StudentEnrollment.section_id == section_id,
            )
            .all()
        }
        now_utc = datetime.now(timezone.utc)
        items = [
            self._serialize_action(act, topic=top, chapter=ch, roll_number=enr_rolls.get(act.student_id), now_utc=now_utc)
            for act, top, ch in rows
        ]
        summary = {
            "total": len(items),
            "assigned": sum(1 for i in items if i["status"] == "ASSIGNED"),
            "in_progress": sum(1 for i in items if i["status"] == "IN_PROGRESS"),
            "completed": sum(1 for i in items if i["status"] == "COMPLETED"),
            "overdue": sum(1 for i in items if i["status"] == "OVERDUE"),
            "cancelled": sum(1 for i in items if i["status"] == "CANCELLED"),
        }
        return {"summary": summary, "interventions": items}

    def cancel_intervention(self, *, user: User, action_id: str) -> Dict[str, Any]:
        act = self.db.query(TeacherAction).filter(TeacherAction.id == action_id).first()
        if not act or not act.institution_id or not act.section_id or not act.subject_id:
            raise HTTPException(status_code=404, detail="Intervention not found.")

        self.intel._verify_active_cohort_context(
            user=user,
            institution_id=act.institution_id,
            section_id=act.section_id,
            subject_id=act.subject_id,
        )
        role_val = user.role.value if hasattr(user.role, "value") else str(user.role)
        if role_val.upper() != "ADMIN":
            tp = self.db.query(TeacherProfile).filter(TeacherProfile.user_id == user.id).first()
            if not tp or act.teacher_id != tp.id:
                raise HTTPException(status_code=403, detail="Access denied: Only the assigning teacher can cancel.")

        if act.status == "COMPLETED":
            raise HTTPException(status_code=400, detail="Cannot cancel intervention in status 'COMPLETED'.")
        if act.status == "CANCELLED":
            top = self.db.query(Topic).filter(Topic.id == act.topic_id).first()
            ch = self.db.query(Chapter).filter(Chapter.id == act.chapter_id).first() if act.chapter_id else None
            return self._serialize_action(act, topic=top, chapter=ch)

        now_utc = datetime.now(timezone.utc)
        updated = (
            self.db.query(TeacherAction)
            .filter(TeacherAction.id == act.id, TeacherAction.status.in_(["ASSIGNED", "IN_PROGRESS"]))
            .update({"status": "CANCELLED", "cancelled_at": now_utc}, synchronize_session=False)
        )
        if updated == 0:
            self.db.refresh(act)
            if act.status == "CANCELLED":
                top = self.db.query(Topic).filter(Topic.id == act.topic_id).first()
                ch = self.db.query(Chapter).filter(Chapter.id == act.chapter_id).first() if act.chapter_id else None
                return self._serialize_action(act, topic=top, chapter=ch, now_utc=now_utc)
            raise HTTPException(status_code=400, detail=f"Cannot cancel intervention in status '{act.status}'.")

        if act.revision_plan_id:
            rev = self.db.query(RevisionPlan).filter(RevisionPlan.id == act.revision_plan_id).first()
            if rev and rev.completion_state == RevisionCompletionState.PENDING:
                rev.completion_state = RevisionCompletionState.DISMISSED
        self.db.commit()
        self.db.refresh(act)
        top = self.db.query(Topic).filter(Topic.id == act.topic_id).first()
        ch = self.db.query(Chapter).filter(Chapter.id == act.chapter_id).first() if act.chapter_id else None
        return self._serialize_action(act, topic=top, chapter=ch, now_utc=now_utc)

    def _get_student_profile_and_active_action(self, user: User, action_id: str) -> tuple[StudentProfile, TeacherAction, StudentEnrollment]:
        sp = self.db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        if not sp:
            raise HTTPException(status_code=403, detail="Student profile required.")
        act = self.db.query(TeacherAction).filter(TeacherAction.id == action_id).first()
        if not act or act.student_id != sp.id:
            raise HTTPException(status_code=404, detail="Assigned activity not found.")
        if not act.institution_id or not act.section_id or not act.subject_id:
            raise HTTPException(status_code=400, detail="Activity lacks institutional scope.")
        enr = (
            self.db.query(StudentEnrollment)
            .filter(
                StudentEnrollment.student_id == sp.id,
                StudentEnrollment.institution_id == act.institution_id,
                StudentEnrollment.section_id == act.section_id,
                StudentEnrollment.status == "ACTIVE",
            )
            .first()
        )
        if not enr:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Active enrollment in the assigning institution section is required.",
            )
        return sp, act, enr

    def list_student_interventions(self, *, user: User) -> List[Dict[str, Any]]:
        sp = self.db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        if not sp:
            return []
        active_enrs = {
            (e.institution_id, e.section_id)
            for e in self.db.query(StudentEnrollment)
            .filter(StudentEnrollment.student_id == sp.id, StudentEnrollment.status == "ACTIVE")
            .all()
        }
        rows = (
            self.db.query(TeacherAction, Topic, Chapter)
            .join(Topic, Topic.id == TeacherAction.topic_id)
            .outerjoin(Chapter, Chapter.id == TeacherAction.chapter_id)
            .filter(
                TeacherAction.student_id == sp.id,
                TeacherAction.intervention_kind.isnot(None),
            )
            .order_by(TeacherAction.created_at.desc())
            .all()
        )
        now_utc = datetime.now(timezone.utc)
        result: List[Dict[str, Any]] = []
        for act, top, ch in rows:
            if (act.institution_id, act.section_id) not in active_enrs:
                continue
            item = self._serialize_action(act, topic=top, chapter=ch, now_utc=now_utc)
            item["source"] = "TEACHER_ASSIGNED"
            result.append(item)
        return result

    def open_student_intervention(self, *, user: User, action_id: str) -> Dict[str, Any]:
        _, act, _ = self._get_student_profile_and_active_action(user, action_id)
        if act.status == "CANCELLED":
            raise HTTPException(status_code=400, detail="This assignment was cancelled by your teacher.")

        # Revalidate content eligibility at open time
        top, ch, _ = self._validate_target_content(
            subject_id=act.subject_id,
            intervention_kind=act.intervention_kind or "TARGETED_PRACTICE",
            topic_id=act.topic_id,
            chapter_id=act.chapter_id,
        )
        now_utc = datetime.now(timezone.utc)
        if act.status == "ASSIGNED":
            act.status = "IN_PROGRESS"
            act.started_at = now_utc
            self.db.commit()
            self.db.refresh(act)

        item = self._serialize_action(act, topic=top, chapter=ch, now_utc=now_utc)
        item["source"] = "TEACHER_ASSIGNED"
        return item

    def complete_student_intervention(self, *, user: User, action_id: str) -> Dict[str, Any]:
        sp, act, enr = self._get_student_profile_and_active_action(user, action_id)
        if act.status == "CANCELLED":
            raise HTTPException(status_code=400, detail="Cancelled assignments cannot be completed.")
        if act.status == "COMPLETED":
            top = self.db.query(Topic).filter(Topic.id == act.topic_id).first()
            ch = self.db.query(Chapter).filter(Chapter.id == act.chapter_id).first() if act.chapter_id else None
            return self._serialize_action(act, topic=top, chapter=ch)

        # Revalidate content eligibility before accepting completion
        self._validate_target_content(
            subject_id=act.subject_id,
            intervention_kind=act.intervention_kind or "TARGETED_PRACTICE",
            topic_id=act.topic_id,
            chapter_id=act.chapter_id,
        )

        created_utc = _to_utc(act.created_at) or datetime.min.replace(tzinfo=timezone.utc)
        enrolled_utc = _to_utc(enr.enrolled_at) or created_utc
        evidence_floor = max(created_utc, enrolled_utc)
        kind = act.intervention_kind or "TARGETED_PRACTICE"

        evidence: Optional[Dict[str, Any]] = None

        if kind == "REVISION_ASSIGNMENT" and act.revision_plan_id:
            rev = self.db.query(RevisionPlan).filter(RevisionPlan.id == act.revision_plan_id).first()
            if rev and rev.completion_state == RevisionCompletionState.COMPLETED:
                rev_dt = _to_utc(rev.updated_at)
                if rev_dt and rev_dt >= evidence_floor:
                    evidence = {"type": "REVISION_PLAN_COMPLETED", "revision_plan_id": rev.id, "completed_at": rev_dt.isoformat()}

        if evidence is None:
            # Verify submitted CompetitiveAssessmentSession after evidence_floor matching topic/chapter
            sessions = (
                self.db.query(CompetitiveAssessmentSession)
                .filter(
                    CompetitiveAssessmentSession.student_id == sp.id,
                    CompetitiveAssessmentSession.status == "SUBMITTED",
                )
                .order_by(CompetitiveAssessmentSession.started_at.desc())
                .all()
            )
            for sess in sessions:
                sub_payload = dict(sess.submission_payload or {})
                sub_raw = sub_payload.get("submitted_at")
                sub_dt = None
                if isinstance(sub_raw, str):
                    try:
                        sub_dt = _to_utc(datetime.fromisoformat(sub_raw.replace("Z", "+00:00")))
                    except Exception:
                        sub_dt = None
                sub_dt = sub_dt or _to_utc(sess.started_at)
                if not sub_dt or sub_dt < evidence_floor:
                    continue

                snap = sess.question_snapshot or []
                matching_qids = [
                    q.get("question_id")
                    for q in snap
                    if (kind == "CHAPTER_ASSESSMENT" and act.chapter_id and q.get("chapter_id") == act.chapter_id)
                    or (q.get("topic_id") == act.topic_id)
                ]
                if not matching_qids:
                    continue

                resps = (
                    self.db.query(CompetitiveAssessmentResponse)
                    .filter(
                        CompetitiveAssessmentResponse.session_id == sess.id,
                        CompetitiveAssessmentResponse.question_id.in_(matching_qids),
                    )
                    .all()
                )
                answered_resps = [r for r in resps if r.selected_options]
                if not answered_resps:
                    continue

                correct_cnt = 0
                q_map = {q.get("question_id"): q for q in snap}
                for r in answered_resps:
                    corr = set(q_map.get(r.question_id, {}).get("_correct_options") or [])
                    sel = set(r.selected_options or [])
                    if corr and sel == corr:
                        correct_cnt += 1

                if kind == "MISTAKE_REMEDIATION" and correct_cnt == 0:
                    continue

                evidence = {
                    "type": "ASSESSMENT_SESSION_SUBMITTED",
                    "session_id": sess.id,
                    "matched_questions": len(answered_resps),
                    "correct_count": correct_cnt,
                    "submitted_at": sub_dt.isoformat(),
                }
                break

        if evidence is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Completion requires actual eligible learning evidence recorded after assignment creation "
                    "(e.g., a submitted practice/chapter assessment or completed revision check)."
                ),
            )

        now_utc = datetime.now(timezone.utc)
        updated = (
            self.db.query(TeacherAction)
            .filter(TeacherAction.id == act.id, TeacherAction.status.in_(["ASSIGNED", "IN_PROGRESS"]))
            .update(
                {"status": "COMPLETED", "completed_at": now_utc, "completion_evidence": evidence},
                synchronize_session=False,
            )
        )
        if updated == 0:
            self.db.refresh(act)
            if act.status == "COMPLETED":
                top = self.db.query(Topic).filter(Topic.id == act.topic_id).first()
                ch = self.db.query(Chapter).filter(Chapter.id == act.chapter_id).first() if act.chapter_id else None
                item = self._serialize_action(act, topic=top, chapter=ch, now_utc=now_utc)
                item["source"] = "TEACHER_ASSIGNED"
                return item
            raise HTTPException(status_code=400, detail=f"Cannot complete intervention in status '{act.status}'.")

        if act.revision_plan_id:
            rev = self.db.query(RevisionPlan).filter(RevisionPlan.id == act.revision_plan_id).first()
            if rev and rev.completion_state == RevisionCompletionState.PENDING:
                rev.completion_state = RevisionCompletionState.COMPLETED
        self.db.commit()
        self.db.refresh(act)
        top = self.db.query(Topic).filter(Topic.id == act.topic_id).first()
        ch = self.db.query(Chapter).filter(Chapter.id == act.chapter_id).first() if act.chapter_id else None
        item = self._serialize_action(act, topic=top, chapter=ch, now_utc=now_utc)
        item["source"] = "TEACHER_ASSIGNED"
        return item
