"""
Sprint 9D: Competitive Question Inventory Audit, JEE Main Ingestion (TEST_ONLY),
Versioned Answer-Key Reconciliation (Multi-Correct, Numerical, Dropped),
and Evidence-Based CBT Analytics Tests.
"""

from __future__ import annotations

import uuid

from backend.app.domain.enums import UserRole
from backend.app.models.competitive_models import ExamPaper, Question, QuestionVerificationLog
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.services.competitive_assessment_service import CompetitiveAssessmentService
from backend.app.services.pyq_processing_engine import PYQProcessingEngine


def _seed_9d_curriculum(db_session):
    std = Standard(grade_number=11, name=f"Std 11 9D {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std)
    db_session.flush()
    phy = Subject(standard_id=std.id, name="Physics", code=f"PHY-9D-{uuid.uuid4().hex[:4]}", is_active=True)
    chem = Subject(standard_id=std.id, name="Chemistry", code=f"CHE-9D-{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add_all([phy, chem])
    db_session.flush()
    ch_p = Chapter(subject_id=phy.id, chapter_number=1, title="Kinematics", is_active=True)
    ch_c = Chapter(subject_id=chem.id, chapter_number=1, title="Atomic Structure", is_active=True)
    db_session.add_all([ch_p, ch_c])
    db_session.flush()
    t_p = Topic(chapter_id=ch_p.id, topic_order=1, title="Projectile Motion", is_active=True)
    t_c = Topic(chapter_id=ch_c.id, topic_order=1, title="Bohr Model", is_active=True)
    db_session.add_all([t_p, t_c])
    db_session.flush()

    stu = User(id=str(uuid.uuid4()), name="Stu 9D", email=f"stu9d_{uuid.uuid4().hex[:5]}@example.com", hashed_password="x", role=UserRole.STUDENT, is_active=True)
    db_session.add(stu)
    db_session.flush()
    sp = StudentProfile(id=str(uuid.uuid4()), user_id=stu.id, standard_id=std.id)
    db_session.add(sp)
    db_session.commit()
    return phy, chem, t_p, t_c, sp


def test_sprint9d_jee_main_ingestion_versioned_keys_and_inventory_audit(db_session):
    _, _, t_p, t_c, sp = _seed_9d_curriculum(db_session)
    eng = PYQProcessingEngine(db_session)

    payload = [
        {
            "paper_question_number": 1,
            "topic_id": t_p.id,
            "question_type": "SCQ",
            "question_text": "TEST_ONLY JEE Main Q1: Range of projectile is maximum at angle:",
            "options": {"A": "45 deg", "B": "30 deg", "C": "60 deg", "D": "90 deg"},
            "official_answer": "A",
            "solution_text": "R = u^2 sin(2theta)/g is max at 45 deg.",
        },
        {
            "paper_question_number": 2,
            "topic_id": t_c.id,
            "question_type": "NUMERICAL",
            "question_text": "TEST_ONLY JEE Main Q2: Ground state energy of H-atom magnitude (eV):",
            "official_answer": "13.6",
            "numerical_min_val": 13.5,
            "numerical_max_val": 13.7,
            "numerical_tolerance_epsilon": 0.05,
        },
        {
            "paper_question_number": 1,
            "topic_id": t_c.id,
            "question_type": "SCQ",
            "question_text": "TEST_ONLY JEE Main Q1 Chem (multi-subject qnum collision test):",
            "options": {"A": "n=1", "B": "n=2", "C": "l=0", "D": "m=2"},
            "official_answer": "A",
        },
    ]

    res1 = eng.ingest_jee_main_paper(
        paper_identifier="JEE_MAIN_2025_TEST_ONLY",
        exam_year=2025,
        session_or_shift="Jan-S1",
        paper_code="S1",
        questions_payload=payload,
        rights_status="CLEARED",
    )
    assert res1["created"] == 3
    assert res1["dedup_skipped"] == 0

    # Idempotent re-ingestion
    res2 = eng.ingest_jee_main_paper(
        paper_identifier="JEE_MAIN_2025_TEST_ONLY",
        exam_year=2025,
        session_or_shift="Jan-S1",
        paper_code="S1",
        questions_payload=payload,
    )
    assert res2["created"] == 0
    assert res2["dedup_skipped"] == 3

    # Inventory audit detects multi-subject Q1 collision without deleting records
    inv = eng.audit_competitive_question_inventory()
    assert inv["total_questions"] == 3
    assert inv["by_exam"]["JEE_MAIN"] == 3
    assert inv["paper_qnum_multi_subject_collisions"] == 1

    # Versioned answer-key reconciliation: drop Q1 Physics (DROPPED_FULL_MARKS) & revise Q2 numerical tolerance
    paper = db_session.query(ExamPaper).filter(ExamPaper.paper_identifier == "JEE_MAIN_2025_TEST_ONLY").first()
    q_phys = db_session.query(Question).filter(Question.exam_paper_id == paper.id, Question.topic_id == t_p.id).first()
    rec = eng.reconcile_official_answer_key(
        paper_identifier="JEE_MAIN_2025_TEST_ONLY",
        key_entries={
            q_phys.id: {"official_status": "DROPPED_FULL_MARKS", "evidence": "NTA Final Key Revision"},
            (t_c.id, 2): {
                "official_status": "REVISED_KEY",
                "answer": "13.6",
                "numerical_min_val": 13.55,
                "numerical_max_val": 13.65,
                "evidence": "NTA Revised Tolerance",
            },
        },
        verified_by="NTA_ADMIN",
        policy_version="JEE_MAIN_2025_V1",
        key_version="final-v2",
    )
    assert rec["updated"] == 2
    assert rec["dropped_or_bonus"] == 1
    assert db_session.query(QuestionVerificationLog).count() == 2

    # Run CompetitiveAssessmentService session on this paper and verify DROPPED_FULL_MARKS + negative marking + topic_mistakes
    cas = CompetitiveAssessmentService(db_session)
    sess = cas.start_assessment_session(
        student_id=sp.id,
        exam_code="JEE_MAIN",
        mode="FULL_MOCK",
        paper_id=paper.id,
    )
    q_chem_scq = db_session.query(Question).filter(Question.exam_paper_id == paper.id, Question.question_type == "SCQ", Question.topic_id == t_c.id).first()
    # Leave dropped q_phys unattempted (still gets +4!), answer q_chem_scq wrongly (-1) and numerical rightly (+4)
    q_num = db_session.query(Question).filter(Question.exam_paper_id == paper.id, Question.question_type == "NUMERICAL").first()
    cas.save_response(sess["session_id"], question_id=q_num.id, numerical_value=13.6, time_spent_seconds=30, status="ANSWERED")
    cas.save_response(sess["session_id"], question_id=q_chem_scq.id, selected_option="D", time_spent_seconds=20, status="ANSWERED")
    out = cas.submit_assessment(sess["session_id"])

    # q_phys (+4 DROPPED_FULL_MARKS) + q_num (+4) + q_chem_scq (-1 JEE Main SCQ wrong) = 7.0
    assert out["total_score"] == 7.0
    assert out["negative_marking_loss"] == 1.0
    assert out["average_time_per_attempted_question_seconds"] > 0
    assert out["topic_mistakes"]["Bohr Model"] == 1
