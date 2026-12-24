"""
Teacher Intelligence Service (Sprint 7C).

Aggregates observed classroom performance, concept gaps, unresolved mistakes,
revision compliance, and deterministic intervention recommendations across
enrolled cohorts using batch queries (no N+1) and strict tenant/subject/window
isolation.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, time, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.domain.enums import RevisionCompletionState
from backend.app.models.adaptive_models import RevisionPlan
from backend.app.models.competitive_models import (
    CompetitiveAssessmentResponse,
    CompetitiveAssessmentSession,
)
from backend.app.models.core_models import TeacherProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.institutional_models import (
    AcademicYear,
    ClassSection,
    Institution,
    InstitutionMembership,
    StudentEnrollment,
    TeacherAssignment,
)
from backend.app.services.learning_navigator_service import LearningNavigatorService


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


class TeacherIntelligenceService:
    """Cohort-scoped classroom intelligence reusing existing Sprint 1-6 services."""

    def __init__(self, db: Session):
        self.db = db

    def _resolve_teacher_profile(self, user: User) -> TeacherProfile:
        prof = self.db.query(TeacherProfile).filter(TeacherProfile.user_id == user.id).first()
        if not prof:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Teacher profile required.",
            )
        return prof

    def _verify_active_cohort_context(
        self,
        *,
        user: User,
        institution_id: str,
        section_id: str,
        subject_id: str,
    ) -> Tuple[TeacherProfile, ClassSection, AcademicYear]:
        role_val = user.role.value if hasattr(user.role, "value") else str(user.role)
        is_admin = role_val.upper() == "ADMIN"
        teacher = self.db.query(TeacherProfile).filter(TeacherProfile.user_id == user.id).first()
        if not is_admin and not teacher:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher profile required.")

        row = (
            self.db.query(ClassSection, AcademicYear, Institution)
            .join(AcademicYear, AcademicYear.id == ClassSection.academic_year_id)
            .join(Institution, Institution.id == ClassSection.institution_id)
            .filter(
                ClassSection.id == section_id,
                ClassSection.institution_id == institution_id,
                ClassSection.is_active == True,
                AcademicYear.is_active == True,
                Institution.is_active == True,
            )
            .first()
        )
        if not row:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Active section/academic year/institution context not found.",
            )
        sec, ay, _inst = row

        if not is_admin:
            mem = (
                self.db.query(InstitutionMembership)
                .filter(
                    InstitutionMembership.institution_id == institution_id,
                    InstitutionMembership.user_id == user.id,
                    InstitutionMembership.is_active == True,
                )
                .first()
            )
            if not mem:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive institutional membership.")

            assign = (
                self.db.query(TeacherAssignment)
                .filter(
                    TeacherAssignment.institution_id == institution_id,
                    TeacherAssignment.teacher_id == teacher.id,
                    TeacherAssignment.section_id == section_id,
                    TeacherAssignment.subject_id == subject_id,
                    TeacherAssignment.is_active == True,
                )
                .first()
            )
            if not assign:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: Teacher is not assigned to this section and subject.",
                )

        return teacher, sec, ay

    def list_my_cohorts(self, user: User) -> List[Dict[str, Any]]:
        teacher = self._resolve_teacher_profile(user)
        rows = (
            self.db.query(
                TeacherAssignment,
                Institution,
                AcademicYear,
                ClassSection,
                Standard,
                Subject,
            )
            .join(Institution, Institution.id == TeacherAssignment.institution_id)
            .join(ClassSection, ClassSection.id == TeacherAssignment.section_id)
            .join(AcademicYear, AcademicYear.id == ClassSection.academic_year_id)
            .join(Standard, Standard.id == ClassSection.standard_id)
            .join(Subject, Subject.id == TeacherAssignment.subject_id)
            .join(
                InstitutionMembership,
                (InstitutionMembership.institution_id == TeacherAssignment.institution_id)
                & (InstitutionMembership.user_id == user.id)
                & (InstitutionMembership.is_active == True),
            )
            .filter(
                TeacherAssignment.teacher_id == teacher.id,
                TeacherAssignment.is_active == True,
                Institution.is_active == True,
                AcademicYear.is_active == True,
                ClassSection.is_active == True,
            )
            .order_by(Institution.name.asc(), ClassSection.name.asc(), Subject.name.asc())
            .all()
        )
        if not rows:
            return []

        sec_ids = list({sec.id for _, _, _, sec, _, _ in rows})
        counts = dict(
            self.db.query(StudentEnrollment.section_id, func.count(StudentEnrollment.id))
            .filter(StudentEnrollment.section_id.in_(sec_ids), StudentEnrollment.status == "ACTIVE")
            .group_by(StudentEnrollment.section_id)
            .all()
        )

        return [
            {
                "institution_id": inst.id,
                "institution_name": inst.name,
                "academic_year_id": ay.id,
                "academic_year_label": ay.label,
                "section_id": sec.id,
                "section_name": sec.name,
                "grade_number": std.grade_number,
                "subject_id": subj.id,
                "subject_name": subj.name,
                "assignment_role": assign.assignment_role,
                "active_enrolled_students": int(counts.get(sec.id, 0)),
            }
            for assign, inst, ay, sec, std, subj in rows
        ]

    def _load_cohort_subject_telemetry(
        self,
        *,
        institution_id: str,
        section_id: str,
        subject_id: str,
        ay: AcademicYear,
    ) -> Dict[str, Any]:
        enrollments = (
            self.db.query(StudentEnrollment)
            .filter(
                StudentEnrollment.institution_id == institution_id,
                StudentEnrollment.section_id == section_id,
                StudentEnrollment.status == "ACTIVE",
            )
            .order_by(StudentEnrollment.roll_number.asc(), StudentEnrollment.enrolled_at.asc())
            .all()
        )
        topics = (
            self.db.query(Topic, Chapter)
            .join(Chapter, Chapter.id == Topic.chapter_id)
            .filter(Chapter.subject_id == subject_id, Topic.is_active == True)
            .all()
        )
        topic_map = {t.id: (t, ch) for t, ch in topics}
        topic_ids = set(topic_map.keys())

        ay_start = datetime.combine(ay.starts_on, time.min, tzinfo=timezone.utc)
        ay_end = datetime.combine(ay.ends_on, time.max, tzinfo=timezone.utc)
        now_utc = datetime.now(timezone.utc)
        report_end = min(ay_end, now_utc)

        student_ids = [e.student_id for e in enrollments]
        enr_by_student = {e.student_id: e for e in enrollments}

        per_student_attempts: Dict[str, int] = defaultdict(int)
        per_student_correct: Dict[str, int] = defaultdict(int)
        per_student_mistakes: Dict[str, int] = defaultdict(int)
        per_student_due_revs: Dict[str, int] = defaultdict(int)
        topic_stats: Dict[str, Dict[str, int]] = {
            tid: {"attempted": 0, "correct": 0} for tid in topic_ids
        }
        # Track latest response per (student_id, question_id) to determine unresolved mistakes
        latest_q_outcome: Dict[tuple[str, str], Dict[str, Any]] = {}
        misconception_counts: Dict[str, Dict[str, Any]] = {}

        if student_ids and topic_ids:
            sess_rows = (
                self.db.query(CompetitiveAssessmentSession, CompetitiveAssessmentResponse)
                .join(
                    CompetitiveAssessmentResponse,
                    CompetitiveAssessmentResponse.session_id == CompetitiveAssessmentSession.id,
                )
                .filter(
                    CompetitiveAssessmentSession.student_id.in_(student_ids),
                    CompetitiveAssessmentSession.status == "SUBMITTED",
                )
                .order_by(CompetitiveAssessmentSession.started_at.asc())
                .all()
            )
            for sess, resp in sess_rows:
                enr = enr_by_student.get(sess.student_id)
                if not enr:
                    continue
                sub_payload = sess.submission_payload or {}
                raw_sub_at = sub_payload.get("submitted_at")
                sub_dt: Optional[datetime] = None
                if isinstance(raw_sub_at, str) and raw_sub_at:
                    try:
                        sub_dt = _ensure_utc(datetime.fromisoformat(raw_sub_at))
                    except ValueError:
                        sub_dt = None
                if sub_dt is None:
                    sub_dt = _ensure_utc(sess.updated_at) or _ensure_utc(sess.started_at)
                if sub_dt and (sub_dt < ay_start or sub_dt > report_end):
                    continue
                enr_dt = _ensure_utc(enr.enrolled_at)
                if sub_dt and enr_dt and sub_dt < enr_dt:
                    # Exclude pre-enrollment historical attempts from another cohort/institution
                    continue

                snap_map = {
                    q.get("question_id"): q
                    for q in (sess.question_snapshot or [])
                    if isinstance(q, dict) and q.get("question_id")
                }
                q_meta = snap_map.get(resp.question_id)
                if not q_meta:
                    continue
                tid = q_meta.get("topic_id")
                if tid not in topic_ids:
                    continue

                # Resolve correctness from submission_payload question_results or snapshot key
                q_results = {
                    r.get("question_id"): r
                    for r in (sub_payload.get("question_results") or [])
                    if isinstance(r, dict) and r.get("question_id")
                }
                if resp.question_id in q_results and "is_correct" in q_results[resp.question_id]:
                    is_ok = bool(q_results[resp.question_id]["is_correct"])
                else:
                    correct_opts = set(q_meta.get("_correct_options") or [])
                    if not correct_opts and q_meta.get("_correct_option"):
                        correct_opts = {str(q_meta.get("_correct_option"))}
                    sel_opts = set(resp.selected_options or [])
                    is_ok = bool(correct_opts and sel_opts == correct_opts)
                per_student_attempts[sess.student_id] += 1
                topic_stats[tid]["attempted"] += 1
                if is_ok:
                    per_student_correct[sess.student_id] += 1
                    topic_stats[tid]["correct"] += 1

                latest_q_outcome[(sess.student_id, resp.question_id)] = {
                    "is_correct": is_ok,
                    "topic_id": tid,
                }
                if not is_ok:
                    mc = misconception_counts.setdefault(
                        resp.question_id,
                        {
                            "question_id": resp.question_id,
                            "topic_id": tid,
                            "topic_title": topic_map[tid][0].title,
                            "incorrect_count": 0,
                            "students": set(),
                        },
                    )
                    mc["incorrect_count"] += 1
                    mc["students"].add(sess.student_id)

            for (sid, _qid), info in latest_q_outcome.items():
                if not info["is_correct"]:
                    per_student_mistakes[sid] += 1

            rev_rows = (
                self.db.query(RevisionPlan)
                .filter(
                    RevisionPlan.student_id.in_(student_ids),
                    RevisionPlan.topic_id.in_(topic_ids),
                )
                .all()
            )
            due_total = 0
            completed_total = 0
            for rv in rev_rows:
                enr = enr_by_student.get(rv.student_id)
                enr_dt = _ensure_utc(enr.enrolled_at) if enr else None
                rv_created = _ensure_utc(getattr(rv, "created_at", None))
                rec_dt = _ensure_utc(rv.recommended_revision_at)
                ref_dt = rv_created or rec_dt
                if enr_dt and ref_dt and ref_dt < enr_dt:
                    continue
                if rv.completion_state == RevisionCompletionState.COMPLETED:
                    completed_total += 1
                elif rv.completion_state == RevisionCompletionState.PENDING:
                    if rec_dt and rec_dt <= now_utc:
                        due_total += 1
                        per_student_due_revs[rv.student_id] += 1
        else:
            due_total = 0
            completed_total = 0

        return {
            "enrollments": enrollments,
            "topic_map": topic_map,
            "per_student_attempts": per_student_attempts,
            "per_student_correct": per_student_correct,
            "per_student_mistakes": per_student_mistakes,
            "per_student_due_revs": per_student_due_revs,
            "topic_stats": topic_stats,
            "misconception_counts": misconception_counts,
            "due_total": due_total,
            "completed_total": completed_total,
            "report_end_date": report_end.date(),
        }

    def get_section_analytics(
        self,
        *,
        user: User,
        institution_id: str,
        section_id: str,
        subject_id: str,
    ) -> Dict[str, Any]:
        _, sec, ay = self._verify_active_cohort_context(
            user=user,
            institution_id=institution_id,
            section_id=section_id,
            subject_id=subject_id,
        )
        data = self._load_cohort_subject_telemetry(
            institution_id=institution_id,
            section_id=section_id,
            subject_id=subject_id,
            ay=ay,
        )
        enrollments = data["enrollments"]
        total_enrolled = len(enrollments)
        assessed_students = sum(1 for e in enrollments if data["per_student_attempts"][e.student_id] > 0)
        unassessed_students = total_enrolled - assessed_students
        total_attempts = sum(data["per_student_attempts"].values())
        total_correct = sum(data["per_student_correct"].values())
        unresolved_total = sum(data["per_student_mistakes"].values())

        observed_acc: Optional[float] = (
            round((total_correct / total_attempts) * 100.0, 1) if total_attempts > 0 else None
        )
        participation: Optional[float] = (
            round((assessed_students / total_enrolled) * 100.0, 1) if total_enrolled > 0 else None
        )
        sufficiency = "SUFFICIENT_OBSERVED_EVIDENCE" if total_attempts > 0 else "INSUFFICIENT_OBSERVED_EVIDENCE"

        concept_perf = []
        for tid, (t, ch) in data["topic_map"].items():
            st = data["topic_stats"][tid]
            att = st["attempted"]
            cor = st["correct"]
            acc = round((cor / att) * 100.0, 1) if att > 0 else None
            ev_status = (
                "UNASSESSED"
                if att == 0
                else ("STRONG" if acc is not None and acc >= 75.0 else "NEEDS_PRACTICE")
            )
            concept_perf.append(
                {
                    "topic_id": tid,
                    "topic_title": t.title,
                    "chapter_id": ch.id,
                    "attempted_count": att,
                    "correct_count": cor,
                    "observed_accuracy_pct": acc,
                    "evidence_status": ev_status,
                }
            )
        concept_perf.sort(key=lambda x: (x["attempted_count"] == 0, x["observed_accuracy_pct"] or 999.0))

        misconceptions = sorted(
            [
                {
                    "question_id": m["question_id"],
                    "topic_id": m["topic_id"],
                    "topic_title": m["topic_title"],
                    "incorrect_count": m["incorrect_count"],
                    "affected_students": len(m["students"]),
                }
                for m in data["misconception_counts"].values()
            ],
            key=lambda x: x["incorrect_count"],
            reverse=True,
        )[:5]

        interventions: List[Dict[str, Any]] = []
        if total_enrolled == 0:
            interventions.append(
                {
                    "action_type": "ENROLL_COHORT",
                    "priority": "INFO",
                    "reason": "No active students enrolled in this section yet.",
                    "supporting_evidence": {"total_active_enrolled": 0},
                }
            )
        elif total_attempts == 0:
            interventions.append(
                {
                    "action_type": "ASSIGN_DIAGNOSTIC_CHECK",
                    "priority": "MEDIUM",
                    "reason": "All active students are currently unassessed in this subject.",
                    "supporting_evidence": {"unassessed_students": unassessed_students},
                }
            )
        else:
            weak_topics = [c for c in concept_perf if c["evidence_status"] == "NEEDS_PRACTICE"]
            if weak_topics:
                top_w = weak_topics[0]
                interventions.append(
                    {
                        "action_type": "TARGETED_CONCEPT_REVIEW",
                        "priority": "HIGH",
                        "topic_id": top_w["topic_id"],
                        "reason": f"Observed accuracy in {top_w['topic_title']} is {top_w['observed_accuracy_pct']}%.",
                        "supporting_evidence": {
                            "attempted_count": top_w["attempted_count"],
                            "correct_count": top_w["correct_count"],
                        },
                    }
                )
            if data["due_total"] > 0:
                interventions.append(
                    {
                        "action_type": "REVISION_FOLLOWUP",
                        "priority": "MEDIUM",
                        "reason": f"{data['due_total']} scheduled revision item(s) are currently due.",
                        "supporting_evidence": {"due_revisions": data["due_total"]},
                    }
                )

        return {
            "institution_id": institution_id,
            "section_id": sec.id,
            "subject_id": subject_id,
            "reporting_period_start": ay.starts_on,
            "reporting_period_end": data["report_end_date"],
            "total_active_enrolled": total_enrolled,
            "assessed_students": assessed_students,
            "unassessed_students": unassessed_students,
            "total_attempts": total_attempts,
            "observed_accuracy_pct": observed_acc,
            "assessment_participation_pct": participation,
            "evidence_sufficiency": sufficiency,
            "unresolved_mistake_count": unresolved_total,
            "concept_performance": concept_perf,
            "common_misconceptions": misconceptions,
            "revision_summary": {
                "due_count": data["due_total"],
                "completed_count": data["completed_total"],
            },
            "intervention_recommendations": interventions,
            "epistemic_contract": {
                "observed_evidence_note": "Computed strictly from submitted assessments within active enrollment windows. Unassessed metrics return null.",
                "deterministic_indicators_note": "Rule-based concept gap flags and intervention priorities.",
                "scientific_ml_predictions": {
                    "model_status": "NOT_READY",
                    "authorized_longitudinal_observations": 0,
                    "forgetting_probabilities_available": False,
                },
            },
        }

    def list_section_students(
        self,
        *,
        user: User,
        institution_id: str,
        section_id: str,
        subject_id: str,
        limit: int = 25,
        offset: int = 0,
    ) -> Dict[str, Any]:
        _, sec, ay = self._verify_active_cohort_context(
            user=user,
            institution_id=institution_id,
            section_id=section_id,
            subject_id=subject_id,
        )
        data = self._load_cohort_subject_telemetry(
            institution_id=institution_id,
            section_id=section_id,
            subject_id=subject_id,
            ay=ay,
        )
        enrollments = data["enrollments"]
        total_count = len(enrollments)
        page_rows = enrollments[offset : offset + limit]
        students_out = []
        for enr in page_rows:
            att = data["per_student_attempts"][enr.student_id]
            cor = data["per_student_correct"][enr.student_id]
            acc = round((cor / att) * 100.0, 1) if att > 0 else None
            students_out.append(
                {
                    "student_id": enr.student_id,
                    "roll_number": enr.roll_number,
                    "assessed": att > 0,
                    "attempt_count": att,
                    "observed_accuracy_pct": acc,
                    "unresolved_mistakes": data["per_student_mistakes"][enr.student_id],
                    "due_revisions": data["per_student_due_revs"][enr.student_id],
                    "evidence_sufficiency": "SUFFICIENT_OBSERVED_EVIDENCE" if att > 0 else "INSUFFICIENT_OBSERVED_EVIDENCE",
                }
            )
        return {
            "institution_id": institution_id,
            "section_id": sec.id,
            "subject_id": subject_id,
            "total_count": total_count,
            "limit": limit,
            "offset": offset,
            "students": students_out,
        }

    def get_student_intelligence(
        self,
        *,
        user: User,
        institution_id: str,
        section_id: str,
        subject_id: str,
        student_id: str,
    ) -> Dict[str, Any]:
        _, sec, ay = self._verify_active_cohort_context(
            user=user,
            institution_id=institution_id,
            section_id=section_id,
            subject_id=subject_id,
        )
        enr = (
            self.db.query(StudentEnrollment)
            .filter(
                StudentEnrollment.institution_id == institution_id,
                StudentEnrollment.section_id == section_id,
                StudentEnrollment.student_id == student_id,
                StudentEnrollment.status == "ACTIVE",
            )
            .first()
        )
        if not enr:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Student is not actively enrolled in this section.",
            )

        data = self._load_cohort_subject_telemetry(
            institution_id=institution_id,
            section_id=section_id,
            subject_id=subject_id,
            ay=ay,
        )
        att = data["per_student_attempts"][student_id]
        cor = data["per_student_correct"][student_id]
        acc = round((cor / att) * 100.0, 1) if att > 0 else None

        from backend.app.domain.product_scope import SUPPORTED_GRADES
        std = self.db.query(Standard).filter(Standard.id == sec.standard_id).first()
        allowed_grades = [std.grade_number] if (std and std.grade_number in SUPPORTED_GRADES) else list(SUPPORTED_GRADES)
        subject_topic_ids = set(data["topic_map"].keys())
        nav = LearningNavigatorService(self.db).recommend_pathway(
            student_id=student_id,
            allowed_grade_numbers=allowed_grades,
            topic_id=next(iter(subject_topic_ids), None),
            since_dt=enr.enrolled_at,
            subject_id=subject_id,
        )
        primary_act = nav.get("primary_action") or {}
        if att == 0 or (primary_act.get("topic_id") and primary_act.get("topic_id") not in subject_topic_ids):
            primary_act = {
                "action_type": "ASSIGN_DIAGNOSTIC_CHECK" if att == 0 else "SUBJECT_CONCEPT_REVIEW",
                "topic_id": next(iter(subject_topic_ids), None),
                "target_title": "Subject Diagnostic Baseline" if att == 0 else "Subject Concept Review",
                "reason": (
                    "No observed assessment evidence in the current enrollment period for this subject."
                    if att == 0
                    else "Scoped to authorized subject and enrollment window."
                ),
                "evidence_basis": "ENROLLMENT_WINDOW_SCOPED",
                "evidence_sufficiency": "SUFFICIENT_OBSERVED_EVIDENCE" if att > 0 else "INSUFFICIENT_OBSERVED_EVIDENCE",
            }

        return {
            "institution_id": institution_id,
            "section_id": sec.id,
            "subject_id": subject_id,
            "student_id": student_id,
            "roll_number": enr.roll_number,
            "enrolled_at": enr.enrolled_at,
            "reporting_period_start": ay.starts_on,
            "reporting_period_end": data["report_end_date"],
            "observed_evidence": {
                "attempt_count": att,
                "correct_count": cor,
                "observed_accuracy_pct": acc,
                "unresolved_mistakes": data["per_student_mistakes"][student_id],
                "due_revisions": data["per_student_due_revs"][student_id],
                "evidence_sufficiency": "SUFFICIENT_OBSERVED_EVIDENCE" if att > 0 else "INSUFFICIENT_OBSERVED_EVIDENCE",
                "mistake_resolution_note": (
                    "Latest response incorrect in current enrollment window; "
                    "resolved only via independent correct re-attempt."
                ),
            },
            "deterministic_indicators": {
                "learning_navigator_primary_action": primary_act,
                "governance_note": nav.get("governance_note"),
            },
            "scientific_ml_predictions": {
                "model_status": "NOT_READY",
                "authorized_longitudinal_observations": 0,
                "forgetting_probabilities_available": False,
            },
        }
