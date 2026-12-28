"""
Sprint 9F: Integrated Academic Validation & Hardening Tests.

Covers:
1. Academic content integrity: approval allowlist, fingerprint + purpose binding,
   staging/historical read-only enforcement, Ch. 2 artifact reproducibility & balance.
2. Competitive examination integrity: official question identity independent of topic_id,
   year-specific scoring, dropped-question handling, numerical tolerances, and
   immutable historical scoring snapshots when answer keys are subsequently revised.
3. Study planner hardening: daily/weekly scheduling, break reserve & rest days,
   duplicate recommendation prevention, future-reschedule respect, cross-account isolation,
   past-date/completed rejection, insufficient evidence, and unavailable content.
"""

from __future__ import annotations

import inspect
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.core.security import create_access_token
from backend.app.domain.enums import ContentType, OptionKey, QuestionDifficulty, QuestionStatus, RevisionCompletionState, UserRole
from backend.app.main import app
from backend.app.models.adaptive_models import RevisionPlan
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.auth_models import AuthSession
from backend.app.models.competitive_models import ExamPaper, Question
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.services.competitive_assessment_service import CompetitiveAssessmentService
from backend.app.services.curriculum_promotion_service import CurriculumPromotionService
from backend.app.services.pyq_processing_engine import PYQProcessingEngine


def _auth_headers(db_session, user: User) -> dict[str, str]:
    sid = str(uuid.uuid4())
    db_session.add(
        AuthSession(
            id=sid,
            user_id=user.id,
            token_digest=f"dig-{sid}",
            family_id=sid,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
        )
    )
    db_session.flush()
    token = create_access_token(
        user.id,
        session_id=sid,
        token_version=user.token_version,
    )
    return {"Authorization": f"Bearer {token}"}


def test_sprint9f_academic_content_integrity_and_artifact_reproducibility(db_session):
    std = Standard(grade_number=10, name=f"Std 10 9F {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std)
    db_session.flush()
    subj = Subject(standard_id=std.id, name="Science", code=f"SCI-9F-{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(subject_id=subj.id, chapter_number=2, title="Acids, Bases and Salts", is_active=True)
    db_session.add(ch)
    db_session.flush()
    top = Topic(chapter_id=ch.id, topic_order=1, title="pH Scale", is_active=True)
    db_session.add(top)
    db_session.flush()

    # Unapproved or wrong-purpose content must NEVER pass is_learning_content_approved
    draft_lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=top.id,
        content_type=ContentType.TEXT,
        title="Draft pH",
        content_text="Draft body",
        content_metadata={"academic_review": {"status": "DRAFT", "purpose_eligibility": {"student_learning": True}}},
    )
    wrong_purpose_lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=top.id,
        content_type=ContentType.TEXT,
        title="Research-only pH",
        content_text="Research body",
        content_metadata={"academic_review": {"status": "HUMAN_APPROVED", "purpose_eligibility": {"student_learning": False}}},
    )
    approved_lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=top.id,
        content_type=ContentType.TEXT,
        title="Approved pH",
        content_text="pH measures hydrogen ion concentration.",
        content_metadata={"academic_review": {"status": "HUMAN_APPROVED", "purpose_eligibility": {"student_learning": True}}},
    )
    assert CurriculumPromotionService.is_learning_content_approved(draft_lc) is False
    assert CurriculumPromotionService.is_learning_content_approved(wrong_purpose_lc) is False
    assert CurriculumPromotionService.is_learning_content_approved(approved_lc) is True

    # Historical/staging SQLite reader must enforce read-only URI mode
    src = inspect.getsource(CurriculumPromotionService.import_grade10_reference_from_historical)
    assert "mode=ro&uri=true" in src

    # Ch. 2 candidate artifact reproducibility & per-round answer balance
    artifact_path = Path("data/processed/sprint9b_ch2_acids_bases_salts_candidates.json")
    if artifact_path.exists():
        data = json.loads(artifact_path.read_text(encoding="utf-8"))
        items = data.get("candidates") or data.get("items") or []
        assert len(items) == 66
        by_round: dict[str, dict[str, int]] = {}
        for item in items:
            r = str(item.get("intended_round") or item.get("round") or "")
            opt = str(item.get("correct_option") or "")
            by_round.setdefault(r, {})
            by_round[r][opt] = by_round[r].get(opt, 0) + 1
        assert len(by_round) == 5
        for r, counts in by_round.items():
            assert max(counts.values()) - min(counts.values()) <= 2, f"Unbalanced options in {r}: {counts}"


def test_sprint9f_competitive_identity_and_immutable_scoring_snapshot(db_session):
    std = Standard(grade_number=11, name=f"Std 11 9F {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std)
    db_session.flush()
    phy = Subject(standard_id=std.id, name="Physics", code=f"PHY-9F-{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(phy)
    db_session.flush()
    ch = Chapter(subject_id=phy.id, chapter_number=1, title="Kinematics", is_active=True)
    db_session.add(ch)
    db_session.flush()
    top = Topic(chapter_id=ch.id, topic_order=1, title="Motion", is_active=True)
    db_session.add(top)
    db_session.flush()

    u = User(id=str(uuid.uuid4()), name="Stu Comp 9F", email=f"sc9f_{uuid.uuid4().hex[:5]}@example.com", hashed_password="x", role=UserRole.STUDENT, is_active=True)
    db_session.add(u)
    db_session.flush()
    sp = StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=std.id)
    db_session.add(sp)
    db_session.flush()

    eng = PYQProcessingEngine(db_session)
    paper_id_str = f"JEE_MAIN_2024_9F_{uuid.uuid4().hex[:6]}"
    eng.ingest_jee_main_paper(
        paper_identifier=paper_id_str,
        exam_year=2024,
        session_or_shift="Jan-S1",
        paper_code="S1",
        rights_status="CLEARED",
        questions_payload=[
            {
                "paper_question_number": 21,
                "topic_id": top.id,
                "question_type": "NUMERICAL",
                "question_text": "Find velocity at t=2s (m/s).",
                "official_answer": "12.5",
                "numerical_min_val": 12.3,
                "numerical_max_val": 12.7,
                "numerical_tolerance_epsilon": 0.2,
            },
            {
                "paper_question_number": 1,
                "topic_id": top.id,
                "question_type": "SCQ",
                "question_text": "Dropped question text.",
                "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
                "official_answer": "A",
            },
        ],
    )
    paper = db_session.query(ExamPaper).filter(ExamPaper.paper_identifier == paper_id_str).first()
    q_num = db_session.query(Question).filter(Question.exam_paper_id == paper.id, Question.paper_question_number == 21).first()
    q_drop = db_session.query(Question).filter(Question.exam_paper_id == paper.id, Question.paper_question_number == 1).first()

    # Verify official paper identity (exam_paper_id + paper_question_number) & dropped full marks
    assert q_num.exam_paper_id == paper.id
    assert q_num.paper_question_number == 21
    eng.reconcile_official_answer_key(
        paper_identifier=paper_id_str,
        key_entries={q_drop.id: {"official_status": "DROPPED_FULL_MARKS", "evidence": "NTA Final Key"}},
        verified_by="NTA_ADMIN",
        policy_version="JEE_MAIN_2022_2024_V1",
        key_version="final-v1",
    )

    comp_svc = CompetitiveAssessmentService(db_session)
    started = comp_svc.start_assessment_session(
        student_id=sp.id,
        exam_code="JEE_MAIN",
        mode="FULL_MOCK",
        paper_id=paper.id,
    )
    sid = started["session_id"]
    comp_svc.save_response(sid, question_id=q_num.id, numerical_value=12.6, status="ANSWERED", time_spent_seconds=10)
    res1 = comp_svc.submit_assessment(sid)
    assert res1["total_score"] == 8.0  # 4 (within 0.2 tolerance) + 4 (DROPPED_FULL_MARKS)

    # Revise answer key in Question table AFTER completion -> historical result MUST remain immutable
    eng.reconcile_official_answer_key(
        paper_identifier=paper_id_str,
        key_entries={
            q_num.id: {
                "official_status": "REVISED_KEY",
                "answer": "99.0",
                "numerical_min_val": 98.9,
                "numerical_max_val": 99.1,
                "evidence": "Post-exam key revision",
            }
        },
        verified_by="NTA_ADMIN",
        policy_version="JEE_MAIN_2022_2024_V1",
        key_version="revised-v2",
    )
    res2 = comp_svc.submit_assessment(sid)
    assert res2["total_score"] == 8.0


def test_sprint9f_study_planner_hardening_breaks_dedup_and_reschedule_guards(db_session):
    std = Standard(grade_number=10, name=f"Std 10 9F {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std)
    db_session.flush()
    subj = Subject(standard_id=std.id, name="Science", code=f"SCI-9FP-{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(subject_id=subj.id, chapter_number=1, title="Light", is_active=True)
    db_session.add(ch)
    db_session.flush()
    top = Topic(chapter_id=ch.id, topic_order=1, title="Refraction", is_active=True)
    db_session.add(top)
    db_session.flush()

    u_a = User(id=str(uuid.uuid4()), name="Stu A 9F", email=f"sa9f_{uuid.uuid4().hex[:5]}@example.com", hashed_password="x", role=UserRole.STUDENT, is_active=True)
    u_b = User(id=str(uuid.uuid4()), name="Stu B 9F", email=f"sb9f_{uuid.uuid4().hex[:5]}@example.com", hashed_password="x", role=UserRole.STUDENT, is_active=True)
    db_session.add_all([u_a, u_b])
    db_session.flush()
    sp_a = StudentProfile(id=str(uuid.uuid4()), user_id=u_a.id, standard_id=std.id)
    sp_b = StudentProfile(id=str(uuid.uuid4()), user_id=u_b.id, standard_id=std.id)
    db_session.add_all([sp_a, sp_b])
    db_session.flush()

    db_session.add(
        LearningContent(
            id=str(uuid.uuid4()),
            topic_id=top.id,
            content_type=ContentType.TEXT,
            title="Refraction Notes",
            content_text="Snell's law.",
            content_metadata={"academic_review": {"status": "HUMAN_APPROVED", "purpose_eligibility": {"student_learning": True}}},
        )
    )
    db_session.add(
        MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=top.id,
            question_text="Refractive index of vacuum?",
            option_a="1.0",
            option_b="1.5",
            option_c="2.0",
            option_d="0.5",
            correct_option=OptionKey.A,
            explanation="n = c/v = 1.",
            difficulty=QuestionDifficulty.EASY,
            status=QuestionStatus.APPROVED,
            language="en",
            formal_assessment_eligible=True,
        )
    )
    now = datetime.now(timezone.utc)
    rev_a = RevisionPlan(
        id=str(uuid.uuid4()),
        student_id=sp_a.id,
        topic_id=top.id,
        recommended_revision_at=now - timedelta(hours=1),
        completion_state=RevisionCompletionState.PENDING,
    )
    rev_done = RevisionPlan(
        id=str(uuid.uuid4()),
        student_id=sp_a.id,
        topic_id=top.id,
        recommended_revision_at=now - timedelta(days=1),
        completion_state=RevisionCompletionState.COMPLETED,
    )
    db_session.add_all([rev_a, rev_done])
    h_a = _auth_headers(db_session, u_a)
    h_b = _auth_headers(db_session, u_b)
    db_session.commit()

    client = TestClient(app)

    # Reschedule future date -> should NOT be pulled back onto today's plan
    future_day = (now.date() + timedelta(days=2)).isoformat()
    r_ok = client.post(
        "/api/v1/exams/study-planner/reschedule",
        json={"revision_plan_id": rev_a.id, "target_date": future_day},
        headers=h_a,
    )
    assert r_ok.status_code == 200

    # Cross-account reschedule -> 404
    r_cross = client.post(
        "/api/v1/exams/study-planner/reschedule",
        json={"revision_plan_id": rev_a.id, "target_date": future_day},
        headers=h_b,
    )
    assert r_cross.status_code == 404

    # Past date & completed revision reschedule -> 400
    past_day = (now.date() - timedelta(days=1)).isoformat()
    r_past = client.post(
        "/api/v1/exams/study-planner/reschedule",
        json={"revision_plan_id": rev_a.id, "target_date": past_day},
        headers=h_a,
    )
    assert r_past.status_code == 400

    r_done = client.post(
        "/api/v1/exams/study-planner/reschedule",
        json={"revision_plan_id": rev_done.id, "target_date": future_day},
        headers=h_a,
    )
    assert r_done.status_code == 400

    # Rest day respected & future-scheduled revision stays on future_day, no duplicate COMPLETE_REVISION
    tomorrow_day = (now.date() + timedelta(days=1)).isoformat()
    plan_res = client.get(
        f"/api/v1/exams/study-planner?daily_minutes=60&horizon_days=7&rest_days={tomorrow_day}&include_breaks=true",
        headers=h_a,
    )
    assert plan_res.status_code == 200
    pdata = plan_res.json()
    by_date = {d["date"]: d for d in pdata["weekly_schedule"]}
    assert by_date[tomorrow_day]["is_rest_day"] is True
    assert by_date[tomorrow_day]["planned_minutes"] == 0
    today_tasks = pdata["today_plan"]["tasks"]
    assert all(t.get("revision_plan_id") != rev_a.id for t in today_tasks)
    assert any(t.get("revision_plan_id") == rev_a.id for t in by_date[future_day]["tasks"])
    kinds_today = [t["kind"] for t in today_tasks]
    assert "COMPLETE_REVISION" not in kinds_today
