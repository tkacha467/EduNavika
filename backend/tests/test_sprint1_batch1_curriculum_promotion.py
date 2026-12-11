"""Sprint 1 Batch 1 Tests: Controlled Curriculum Promotion & Runtime Catalog API."""

from __future__ import annotations

import uuid

from backend.app.core.security import create_access_token, get_password_hash
from backend.app.domain.enums import ContentType, UserRole
from backend.app.models.auth_models import AuthSession
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.models.textbook_models import CurriculumConcept, TextbookVolume
from backend.app.services.curriculum_promotion_service import CurriculumPromotionService


def test_idempotent_promotion_preserves_std10_and_isolates_unverified_content(db_session):
    # Existing Std 10 in runtime
    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Standard 10")
    db_session.add(std10)
    db_session.flush()
    subj10 = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science & Technology", code="SCI10")
    db_session.add(subj10)
    db_session.flush()
    ch10 = Chapter(id=str(uuid.uuid4()), subject_id=subj10.id, chapter_number=1, title="Std10 Ch1")
    db_session.add(ch10)
    db_session.commit()

    # Create Std 11 data in same session? Use a separate in-memory staging session to verify isolation!
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from backend.app.core.database import Base

    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    StagingSession = sessionmaker(bind=eng)
    st_db = StagingSession()

    st11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11")
    st_db.add(st11)
    st_db.flush()
    su11 = Subject(id=str(uuid.uuid4()), standard_id=st11.id, name="Physics", code="PHY11")
    st_db.add(su11)
    st_db.flush()
    tb11 = TextbookVolume(
        id=str(uuid.uuid4()),
        subject_id=su11.id,
        title="Physics Part 1",
        edition="2024-25",
        volume_part="Part 1",
        language="en",
        publisher="NCERT/GSEB",
        document_sha256="a" * 64,
        page_count=186,
        publication_stage="PUBLISHED",  # must be downgraded on promotion
    )
    st_db.add(tb11)
    st_db.flush()
    ch11 = Chapter(id=str(uuid.uuid4()), subject_id=su11.id, chapter_number=1, title="Units and Measurements")
    st_db.add(ch11)
    st_db.flush()
    tp11 = Topic(id=str(uuid.uuid4()), chapter_id=ch11.id, topic_order=1, title="1.1 Introduction")
    st_db.add(tp11)
    st_db.flush()
    st_db.add(
        CurriculumConcept(
            id=str(uuid.uuid4()),
            topic_id=tp11.id,
            textbook_id=tb11.id,
            title="1.1 Introduction",
            verification_status="NEEDS_REVIEW",
        )
    )
    st_db.add_all(
        [
            LearningContent(
                id=str(uuid.uuid4()),
                topic_id=tp11.id,
                content_type=ContentType.TEXT,
                title="Quarantined page",
                content_text="2 0 1 2 x",
                source_page=20,
                content_metadata={"verification_status": "NEEDS_MATH_REVIEW"},
            ),
            LearningContent(
                id=str(uuid.uuid4()),
                topic_id=tp11.id,
                content_type=ContentType.TEXT,
                title="Clean page",
                content_text="SI units are standard.",
                source_page=18,
                content_metadata={"verification_status": "EXTRACTED_NO_CORRUPTION_DETECTED"},
            ),
        ]
    )
    st_db.commit()

    # 1. Promote structure ONLY (default) -> 0 LearningContent promoted, Std 10 preserved
    res1 = CurriculumPromotionService.promote_from_staging(st_db, db_session)
    assert res1["chapters_created"] == 1
    assert res1["learning_contents_created"] == 0
    assert res1["unverified_learning_contents_skipped"] == 2
    assert db_session.query(Chapter).filter(Chapter.id == ch10.id).count() == 1
    rt_tb = db_session.query(TextbookVolume).filter(TextbookVolume.document_sha256 == "a" * 64).first()
    assert rt_tb is not None and rt_tb.publication_stage == "STAGED_FOR_REVIEW"

    # 2. Idempotent second run -> 0 new chapters/topics/concepts
    res2 = CurriculumPromotionService.promote_from_staging(st_db, db_session)
    assert res2["chapters_created"] == 0
    assert res2["topics_created"] == 0
    assert res2["concepts_created"] == 0

    # 3. Promote validated learning content -> only Clean page (EXTRACTED_NO_CORRUPTION_DETECTED) promoted
    res3 = CurriculumPromotionService.promote_from_staging(st_db, db_session, promote_validated_learning_content=True)
    assert res3["learning_contents_created"] == 1
    assert res3["unverified_learning_contents_skipped"] == 1
    st_db.close()


def test_student_curriculum_catalog_enforces_standard_boundary_and_honest_counts(client, db_session):
    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Standard 10")
    std11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11")
    std12 = Standard(id=str(uuid.uuid4()), grade_number=12, name="Standard 12")
    db_session.add_all([std10, std11, std12])
    db_session.flush()
    su11 = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Physics", code="PHY11")
    su12 = Subject(id=str(uuid.uuid4()), standard_id=std12.id, name="Physics", code="PHY12")
    db_session.add_all([su11, su12])
    db_session.flush()
    ch11 = Chapter(id=str(uuid.uuid4()), subject_id=su11.id, chapter_number=1, title="Units")
    ch12 = Chapter(id=str(uuid.uuid4()), subject_id=su12.id, chapter_number=1, title="Charges")
    db_session.add_all([ch11, ch12])
    db_session.flush()

    u = User(
        id=str(uuid.uuid4()),
        name="Std11 Student",
        email="std11cat@example.test",
        hashed_password=get_password_hash("ValidPass1234!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(u)
    db_session.flush()
    db_session.add(StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=std11.id))
    from datetime import datetime, timedelta, timezone
    sess = AuthSession(
        id=str(uuid.uuid4()),
        user_id=u.id,
        token_digest=uuid.uuid4().hex + uuid.uuid4().hex,
        family_id=str(uuid.uuid4()),
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
    )
    db_session.add(sess)
    db_session.commit()

    # Anonymous rejected
    assert client.get("/api/v1/curriculum/catalog").status_code in (401, 403)

    token = create_access_token(subject=u.id, session_id=sess.id, token_version=1)
    headers = {"Authorization": f"Bearer {token}"}

    # Class 10 student -> Std 11/12 rejected (403)
    u10 = User(
        id=str(uuid.uuid4()),
        name="Std10 Student",
        email="std10cat@example.test",
        hashed_password=get_password_hash("ValidPass1234!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(u10)
    db_session.flush()
    db_session.add(StudentProfile(id=str(uuid.uuid4()), user_id=u10.id, standard_id=std10.id))
    sess10 = AuthSession(
        id=str(uuid.uuid4()),
        user_id=u10.id,
        token_digest=uuid.uuid4().hex + uuid.uuid4().hex,
        family_id=str(uuid.uuid4()),
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
    )
    db_session.add(sess10)
    db_session.commit()
    token10 = create_access_token(subject=u10.id, session_id=sess10.id, token_version=1)
    assert client.get(f"/api/v1/curriculum/catalog?standard_id={std11.id}", headers={"Authorization": f"Bearer {token10}"}).status_code == 403

    # Allowed Senior Secondary band (Std 11/12) returns honest zero-question pending status
    res = client.get(f"/api/v1/curriculum/catalog?standard_id={std11.id}", headers=headers)
    assert res.status_code == 200
    stds = res.json()["standards"]
    assert len(stds) == 1 and stds[0]["grade_number"] == 11
    ch_info = stds[0]["subjects"][0]["chapters"][0]
    assert ch_info["approved_question_count"] == 0
    assert ch_info["content_publication_status"] == "STRUCTURE_ACTIVE_CONTENT_PENDING_REVIEW"
