"""
Focused tests for Sprint 2 Batch 4 — Academic Content Review & Promotion Workflow.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base, get_db
from backend.app.core.security import create_access_token, get_password_hash
from backend.app.domain.enums import ContentType, UserRole
from backend.app.main import app
from backend.app.models.auth_models import AuthSession
from backend.app.models.core_models import User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.models.textbook_models import (
    RegionProcessingStatus,
    RegionType,
    TextbookPageRecord,
    TextbookRegionRecord,
    TextbookVolume,
)
from backend.app.services.academic_review_service import promote_approved_learning_content


@pytest.fixture()
def review_client(tmp_path):
    db_path = tmp_path / "review_test.db"
    rt_path = tmp_path / "runtime_test.db"
    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    rt_eng = create_engine(f"sqlite:///{rt_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    Base.metadata.create_all(bind=rt_eng)
    SessionLocal = sessionmaker(bind=eng)
    RtSessionLocal = sessionmaker(bind=rt_eng)

    def _override_db():
        with SessionLocal() as s:
            yield s

    app.dependency_overrides[get_db] = _override_db
    with SessionLocal() as db:
        std = Standard(id="std-11", grade_number=11, name="Standard 11", is_active=True)
        subj = Subject(id="sub-phy", standard_id=std.id, name="Physics", code="PHY11", is_active=True)
        ch = Chapter(id="ch-1", subject_id=subj.id, chapter_number=1, title="Units", is_active=True)
        t = Topic(id="top-1", chapter_id=ch.id, topic_order=1, title="SI Units", is_active=True)
        db.add_all([std, subj, ch, t])
        db.flush()

        vol = TextbookVolume(
            id="vol-1",
            subject_id=subj.id,
            title="Std 11 Physics P1",
            edition="2024",
            document_sha256="a" * 64,
            page_count=186,
        )
        db.add(vol)
        db.flush()
        pg = TextbookPageRecord(
            id="pg-1",
            textbook_id=vol.id,
            chapter_id=ch.id,
            topic_id=t.id,
            pdf_page_number=5,
            page_classification="MIXED",
            content_sha256="b" * 64,
        )
        db.add(pg)
        db.flush()
        reg = TextbookRegionRecord(
            id="reg-1",
            textbook_id=vol.id,
            textbook_page_id=pg.id,
            region_index=0,
            pdf_page_number=5,
            region_type=RegionType.MATHEMATICAL_EXPRESSION,
            original_representation="v = u + at",
            recovered_representation="v = u + at",
            processing_status=RegionProcessingStatus.QUARANTINED,
            error_reason="Needs human formula check",
        )
        db.add(reg)

        lc1 = LearningContent(
            id="lc-1",
            topic_id=t.id,
            content_type=ContentType.TEXT,
            title="SI Base Quantities",
            content_text="Length is measured in metres.",
            source_document="Std-11_Physics Part 1_English Medium.pdf",
            source_page=5,
        )
        lc2 = LearningContent(
            id="lc-2",
            topic_id=t.id,
            content_type=ContentType.TEXT,
            title="Unreviewed Section",
            content_text="Pending content.",
            source_document="Std-11_Physics Part 1_English Medium.pdf",
            source_page=6,
        )
        db.add_all([lc1, lc2])

        stu = User(id="u-stu", name="Stu", email="stu@ex.test", hashed_password=get_password_hash("Pass1234!"), role=UserRole.STUDENT, is_active=True)
        tch = User(id="u-tch", name="Tch", email="tch@ex.test", hashed_password=get_password_hash("Pass1234!"), role=UserRole.TEACHER, is_active=True)
        rev = User(id="u-rev", name="Rev", email="rev@ex.test", hashed_password=get_password_hash("Pass1234!"), role=UserRole.REVIEWER, is_active=True)
        db.add_all([stu, tch, rev])
        db.flush()
        for u in (stu, tch, rev):
            sid = str(uuid.uuid4())
            db.add(
                AuthSession(
                    id=sid,
                    user_id=u.id,
                    token_digest=uuid.uuid4().hex + uuid.uuid4().hex,
                    family_id=str(uuid.uuid4()),
                    expires_at=datetime.now(timezone.utc) + timedelta(days=1),
                )
            )
        db.commit()

    def _headers(uid: str, role: UserRole) -> dict:
        with SessionLocal() as db:
            sess = db.query(AuthSession).filter(AuthSession.user_id == uid).first()
            tok = create_access_token(subject=uid, session_id=sess.id, token_version=1)
        return {"Authorization": f"Bearer {tok}"}

    with TestClient(app) as client:
        yield client, _headers, SessionLocal, RtSessionLocal
    app.dependency_overrides.clear()


def test_academic_review_auth_workflow_and_idempotent_promotion(review_client):
    client, _headers, SessionLocal, RtSessionLocal = review_client
    h_stu = _headers("u-stu", UserRole.STUDENT)
    h_tch = _headers("u-tch", UserRole.TEACHER)
    h_rev = _headers("u-rev", UserRole.REVIEWER)

    # 1. Student and unauthorized Teacher blocked with 403
    assert client.get("/api/v1/academic-review/queue", headers=h_stu).status_code == 403
    assert client.get("/api/v1/academic-review/queue", headers=h_tch).status_code == 403

    # 2. Reviewer inspects queue with page & quarantined region provenance
    r_q = client.get("/api/v1/academic-review/queue", headers=h_rev)
    assert r_q.status_code == 200
    data = r_q.json()
    assert data["total"] == 2
    assert data["backlog_stats"]["pending"] == 2
    lc1_item = next(i for i in data["items"] if i["content_id"] == "lc-1")
    assert lc1_item["has_quarantined_regions"] is True
    assert lc1_item["regions"][0]["recovered_representation"] == "v = u + at"

    # 2b. Approving unresolved QUARANTINED content without corrected_text must fail 422
    r_unres = client.post(
        "/api/v1/academic-review/lc-1/decision",
        json={"decision": "APPROVE", "notes": "Blind approve", "student_learning": True},
        headers=h_rev,
    )
    assert r_unres.status_code == 422

    # 3. Request correction keeps eligibility False
    r_corr = client.post(
        "/api/v1/academic-review/lc-1/decision",
        json={"decision": "REQUEST_CORRECTION", "notes": "Clarify SI unit symbol", "student_learning": True},
        headers=h_rev,
    )
    assert r_corr.status_code == 200
    assert r_corr.json()["verification_status"] == "CORRECTION_REQUESTED"
    assert r_corr.json()["purpose_eligibility"]["student_learning"] is False

    # 4. Approve with corrected text & student_learning=True
    r_app = client.post(
        "/api/v1/academic-review/lc-1/decision",
        json={
            "decision": "APPROVE",
            "notes": "Verified against NCERT p.5",
            "corrected_text": "Length is measured in metres (m).",
            "student_learning": True,
            "operational_practice": True,
            "question_generation": False,
            "formal_research": False,
        },
        headers=h_rev,
    )
    assert r_app.status_code == 200
    app_data = r_app.json()
    assert app_data["verification_status"] == "HUMAN_APPROVED"
    assert app_data["content_version"] == 3
    assert app_data["history_count"] == 2
    assert app_data["purpose_eligibility"]["student_learning"] is True
    assert app_data["purpose_eligibility"]["question_generation"] is False

    # 4b. Stale expected_version must fail with 409 Conflict
    r_stale = client.post(
        "/api/v1/academic-review/lc-1/decision",
        json={"decision": "REJECT", "notes": "Stale attempt", "expected_version": 1},
        headers=h_rev,
    )
    assert r_stale.status_code == 409

    # 5. Idempotent promotion into runtime DB (only HUMAN_APPROVED lc-1 promoted; lc-2 skipped)
    with SessionLocal() as st_db, RtSessionLocal() as rt_db:
        std = Standard(id="std-11", grade_number=11, name="Standard 11", is_active=True)
        subj = Subject(id="sub-phy", standard_id=std.id, name="Physics", code="PHY11", is_active=True)
        ch = Chapter(id="ch-1", subject_id=subj.id, chapter_number=1, title="Units", is_active=True)
        t = Topic(id="top-1", chapter_id=ch.id, topic_order=1, title="SI Units", is_active=True)
        rt_db.add_all([std, subj, ch, t])
        rt_db.commit()

        p1 = promote_approved_learning_content(staging_db=st_db, runtime_db=rt_db)
        assert p1 == {"promoted": 1, "updated": 0, "skipped_unapproved": 1, "skipped_missing_topic": 0}
        p2 = promote_approved_learning_content(staging_db=st_db, runtime_db=rt_db)
        assert p2 == {"promoted": 0, "updated": 1, "skipped_unapproved": 1, "skipped_missing_topic": 0}
