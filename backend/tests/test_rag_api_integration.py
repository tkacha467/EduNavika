import uuid
from backend.app.models.core_models import StudentProfile, User, UserRole
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.services.learning_copilot_service import LearningCopilotService, validate_grounded_output


def test_copilot_production_path_abstains_on_out_of_scope_and_rejects_placeholders(db_session):
    user = User(
        name="Copilot Student",
        email=f"copilot_{uuid.uuid4().hex[:8]}@edunavika.org",
        hashed_password="pw",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    std = Standard(grade_number=12, name="Standard 12")
    db_session.add(std)
    db_session.flush()
    subj = Subject(name="Physics", code="PHY12", standard_id=std.id)
    db_session.add(subj)
    db_session.flush()
    chap = Chapter(title="Electrostatics", chapter_number=1, subject_id=subj.id)
    db_session.add(chap)
    db_session.flush()
    topic = Topic(title="Gauss Law", chapter_id=chap.id, topic_order=1)
    db_session.add(topic)
    db_session.flush()

    lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        title="Gauss Law",
        content_text="Gauss law relates electric flux through a closed surface to enclosed charge.",
        source_document="Std-12_Physics Part-1_English Medium.pdf",
        source_page=29,
        content_metadata={
            "academic_review": {"status": "HUMAN_APPROVED", "purpose_eligibility": {"student_learning": True}},
            "verification_status": "APPROVED",
            "student_publication_status": "APPROVED",
        },
    )
    db_session.add(lc)
    student = StudentProfile(user_id=user.id, standard_id=std.id)
    db_session.add(student)
    db_session.commit()

    svc = LearningCopilotService(db_session)

    # 1. Out-of-scope unscoped query must abstain deterministically
    res_oos = svc.ask(student_id=student.id, prompt="What is the capital of France?")
    assert res_oos["abstention"] is True
    assert res_oos["provider_status"] == "INSUFFICIENT_APPROVED_EVIDENCE"
    assert res_oos["sources"] == []

    # 2. Supported query returns grounded sources
    res_ok = svc.ask(student_id=student.id, prompt="Explain Gauss law electric flux", topic_id=topic.id)
    assert res_ok["abstention"] is False
    assert len(res_ok["sources"]) == 1

    # 3. Literal [chunk_id] placeholder is rejected by validate_grounded_output
    ok_flag, reason = validate_grounded_output("Answer [chunk_id] here.", res_ok["sources"])
    assert ok_flag is False
    assert reason == "PLACEHOLDER_CITATION_REJECTED"
