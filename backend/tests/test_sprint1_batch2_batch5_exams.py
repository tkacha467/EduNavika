"""Sprint 1 Batches 2 & 5 Tests: Unified Chapter/Combined Exam Engine, Freshness, Timing & Concept Analytics."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from backend.app.core.security import create_access_token, get_password_hash
from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.models.adaptive_models import LearningEvent
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.auth_models import AuthSession
from backend.app.models.competitive_models import CompetitiveAssessmentSession
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.textbook_models import CurriculumConcept


def _auth_headers(db, user: User) -> dict[str, str]:
    sess = AuthSession(
        id=str(uuid.uuid4()),
        user_id=user.id,
        token_digest=uuid.uuid4().hex + uuid.uuid4().hex,
        family_id=str(uuid.uuid4()),
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
    )
    db.add(sess)
    db.commit()
    tok = create_access_token(subject=user.id, session_id=sess.id, token_version=1)
    return {"Authorization": f"Bearer {tok}"}


def _seed_exam_world(db):
    std11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11")
    db.add(std11)
    db.flush()
    subj = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Physics", code="PHY11")
    db.add(subj)
    db.flush()
    ch1 = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Units and Measurements")
    ch2 = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=2, title="Motion in a Straight Line")
    db.add_all([ch1, ch2])
    db.flush()
    t1 = Topic(id=str(uuid.uuid4()), chapter_id=ch1.id, topic_order=1, title="1.2 SI Units")
    t2 = Topic(id=str(uuid.uuid4()), chapter_id=ch2.id, topic_order=1, title="2.3 Acceleration")
    db.add_all([t1, t2])
    db.flush()
    db.add_all(
        [
            CurriculumConcept(id=str(uuid.uuid4()), topic_id=t1.id, title="SI Base Units", verification_status="STRUCTURE_ONLY_UNREVIEWED"),
            CurriculumConcept(id=str(uuid.uuid4()), topic_id=t2.id, title="Uniform Acceleration", verification_status="STRUCTURE_ONLY_UNREVIEWED"),
        ]
    )

    for i in range(4):
        db.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=t1.id,
                question_text=f"Ch1 Synthetic Q{i + 1}",
                option_a="Correct A",
                option_b="B",
                option_c="C",
                option_d="D",
                correct_option=OptionKey.A,
                explanation="Option A is correct.",
                difficulty=QuestionDifficulty.MEDIUM,
                status=QuestionStatus.APPROVED,
            )
        )
    for i in range(4):
        db.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=t2.id,
                question_text=f"Ch2 Synthetic Q{i + 1}",
                option_a="B",
                option_b="Correct B",
                option_c="C",
                option_d="D",
                correct_option=OptionKey.B,
                explanation="Option B is correct.",
                difficulty=QuestionDifficulty.HARD,
                status=QuestionStatus.APPROVED,
            )
        )

    u1 = User(id=str(uuid.uuid4()), name="S1", email="s1@ex.test", hashed_password=get_password_hash("Pass1234!"), role=UserRole.STUDENT, is_active=True)
    u2 = User(id=str(uuid.uuid4()), name="S2", email="s2@ex.test", hashed_password=get_password_hash("Pass1234!"), role=UserRole.STUDENT, is_active=True)
    db.add_all([u1, u2])
    db.flush()
    db.add_all(
        [
            StudentProfile(id=str(uuid.uuid4()), user_id=u1.id, standard_id=std11.id),
            StudentProfile(id=str(uuid.uuid4()), user_id=u2.id, standard_id=std11.id),
        ]
    )
    db.commit()
    return {"ch1": ch1, "ch2": ch2, "u1": u1, "u2": u2}


def test_combined_exam_freshness_security_timing_and_concept_analytics(client, db_session):
    w = _seed_exam_world(db_session)
    h1 = _auth_headers(db_session, w["u1"])
    h2 = _auth_headers(db_session, w["u2"])

    # 1. Start combined 2-chapter exam (4 questions: 3 from Ch1 + 1 from Ch2, or first 4 unseen)
    r_start = client.post(
        "/api/v1/exams/start",
        json={"mode": "COMBINED_CHAPTERS", "chapter_ids": [w["ch1"].id, w["ch2"].id], "question_count": 4, "duration_minutes": 20},
        headers=h1,
    )
    assert r_start.status_code == 200
    sess1 = r_start.json()
    sid1 = sess1["session_id"]
    assert sess1["freshness_note"] == "ALL_FRESH_UNSEEN"
    assert len(sess1["questions"]) == 4

    # 2. Verify NO difficulty band or answer key leaked in active payload
    for q in sess1["questions"]:
        assert "_difficulty_band" not in q
        assert "_correct_answer_raw" not in q
        assert "_solution" not in q

    # 3. Cross-student access rejected (403)
    assert client.get(f"/api/v1/exams/{sid1}", headers=h2).status_code == 403
    assert client.post(f"/api/v1/exams/{sid1}/submit", headers=h2).status_code == 403

    # 4. Save 3 wrong answers in Ch1 (triggers NEEDS_PRACTICE) and 1 right answer in Ch2 (INSUFFICIENT_EVIDENCE < 3)
    # Wait: first check which questions are in sess1
    q_ids_1 = {q["question_id"] for q in sess1["questions"]}
    for q in sess1["questions"]:
        ans = "C"  # wrong for both Ch1 (A) and Ch2 (B)
        if q["chapter_id"] == w["ch2"].id:
            ans = "B"
        r_save = client.post(
            f"/api/v1/exams/{sid1}/save",
            json={"question_id": q["question_id"], "selected_options": [ans], "status": "ANSWERED", "time_spent_seconds": 12},
            headers=h1,
        )
        assert r_save.status_code == 200

    # 5. Idempotent submit + Batch 5 analytics
    r_sub1 = client.post(f"/api/v1/exams/{sid1}/submit", headers=h1)
    assert r_sub1.status_code == 200
    res = r_sub1.json()
    assert res["status"] == "SUBMITTED"
    assert res["time_consumed_seconds"] == 48
    assert len(res["chapter_performance"]) >= 1
    assert len(res["concept_performance"]) >= 1
    assert "observed" in res["analytics_note"].lower()

    # Second submit is idempotent
    r_sub2 = client.post(f"/api/v1/exams/{sid1}/submit", headers=h1)
    assert r_sub2.status_code == 200
    assert r_sub2.json()["total_score"] == res["total_score"]
    assert db_session.query(LearningEvent).count() == 4

    # 6. Freshness on 2nd exam: gets the OTHER 4 unseen questions (disjoint!)
    r_start2 = client.post(
        "/api/v1/exams/start",
        json={"mode": "COMBINED_CHAPTERS", "chapter_ids": [w["ch1"].id, w["ch2"].id], "question_count": 4, "duration_minutes": 20},
        headers=h1,
    )
    assert r_start2.status_code == 200
    q_ids_2 = {q["question_id"] for q in r_start2.json()["questions"]}
    assert q_ids_1.isdisjoint(q_ids_2)

    # 7. Insufficient unseen capacity rejected with 422 diagnostics (never silently repeated!)
    r_start3 = client.post(
        "/api/v1/exams/start",
        json={"mode": "COMBINED_CHAPTERS", "chapter_ids": [w["ch1"].id, w["ch2"].id], "question_count": 4, "duration_minutes": 20, "allow_repeat": False},
        headers=h1,
    )
    assert r_start3.status_code == 422
    assert r_start3.json()["error"]["diagnostics"]["unseen_available"] == 0

    # 8. Deadline enforcement: expired session auto-finalizes on save
    s2_row = db_session.query(CompetitiveAssessmentSession).filter(CompetitiveAssessmentSession.id == r_start2.json()["session_id"]).first()
    s2_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()
    r_late = client.post(
        f"/api/v1/exams/{s2_row.id}/save",
        json={"question_id": list(q_ids_2)[0], "selected_options": ["A"], "status": "ANSWERED"},
        headers=h1,
    )
    assert r_late.status_code == 409


def test_snapshot_immutability_disconnect_deadline_and_no_leakage(client, db_session):
    w = _seed_exam_world(db_session)
    h1 = _auth_headers(db_session, w["u1"])

    r_start = client.post(
        "/api/v1/exams/start",
        json={
            "exam_code": "NCERT_CHAPTER",
            "mode": "SINGLE_CHAPTER",
            "chapter_ids": [w["ch1"].id],
            "question_count": 2,
            "duration_minutes": 15,
        },
        headers=h1,
    )
    assert r_start.status_code == 200
    body = r_start.json()
    sid = body["session_id"]
    q1_id = body["questions"][0]["question_id"]

    # 1. No answer-key or difficulty-band leakage on active GET
    r_get = client.get(f"/api/v1/exams/{sid}", headers=h1)
    assert r_get.status_code == 200
    raw_text = r_get.text
    for forbidden in ("_correct_answer_raw", "_difficulty_band", "correct_option", "_solution"):
        assert forbidden not in raw_text

    # 2. Invalid response status rejected with 409
    r_bad_status = client.post(
        f"/api/v1/exams/{sid}/save",
        json={"question_id": q1_id, "selected_options": ["A"], "status": "BOGUS_STATE"},
        headers=h1,
    )
    assert r_bad_status.status_code == 409

    # 3. Save valid answer A (currently correct)
    assert client.post(
        f"/api/v1/exams/{sid}/save",
        json={"question_id": q1_id, "selected_options": ["A"], "status": "ANSWERED"},
        headers=h1,
    ).status_code == 200

    # 4. Mutate underlying MCQQuestion.correct_option AFTER start_exam -> snapshot must remain immutable
    q_row = db_session.query(MCQQuestion).filter(MCQQuestion.id == q1_id).first()
    q_row.correct_option = OptionKey.D
    db_session.commit()

    # 5. Simulate browser disconnect & expired deadline -> GET /results auto-finalizes
    sess_row = db_session.query(CompetitiveAssessmentSession).filter(CompetitiveAssessmentSession.id == sid).first()
    sess_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()

    r_res = client.get(f"/api/v1/exams/{sid}/results", headers=h1)
    assert r_res.status_code == 200
    res_data = r_res.json()
    assert res_data["status"] == "EXPIRED"
    assert res_data["correct_count"] == 1
    assert res_data["total_score"] == 4.0
