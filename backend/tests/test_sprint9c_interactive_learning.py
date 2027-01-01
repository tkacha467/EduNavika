"""
Sprint 9C: Candidate Artifact Preservation, Staging-to-Review Integration,
Controlled Idempotent Promotion, Quarantine/Rights/Fingerprint Guards,
and Student Visibility Restriction Tests.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base
from backend.app.core.security import create_access_token
from backend.app.domain.enums import ContentType, UserRole
from backend.app.main import app
from backend.app.models.auth_models import AuthSession
from backend.app.models.core_models import User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.models.textbook_models import TextbookPageRecord, TextbookRegionRecord, TextbookVolume
from backend.app.services.content_authoring_factory import (
    ContentAuthoringFactory,
    build_acids_bases_salts_66_specs,
)


def _make_auth_headers(db_session, user: User) -> dict[str, str]:
    sid = str(uuid.uuid4())
    db_session.add(
        AuthSession(
            id=sid,
            user_id=user.id,
            token_digest=f"dig-{sid}",
            family_id=sid,
            expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
    )
    db_session.flush()
    tok = create_access_token(user.id, session_id=sid, token_version=user.token_version)
    return {"Authorization": f"Bearer {tok}"}


def test_sprint9c_candidate_artifact_preservation_reproducibility(tmp_path: Path):
    specs = build_acids_bases_salts_66_specs()
    p1 = tmp_path / "c1.json"
    p2 = tmp_path / "c2.json"
    a1 = ContentAuthoringFactory.export_candidate_artifact(specs=specs, output_path=p1)
    a2 = ContentAuthoringFactory.export_candidate_artifact(specs=specs, output_path=p2)
    assert a1["total_candidates"] == 66
    assert a1["reproducibility_sha256"] == a2["reproducibility_sha256"]
    assert a1["publication_status"] == "DRAFT_UNPUBLISHED"
    assert a1["answer_key_bias_detected"] is False


def test_sprint9c_staging_review_controlled_promotion_and_student_visibility(db_session, tmp_path: Path):
    # 1. Seed runtime curriculum & users (without copying staging DB)
    std = Standard(id=str(uuid.uuid4()), grade_number=11, name="Std 11 9C", is_active=True)
    db_session.add(std)
    db_session.flush()
    subj = Subject(id=str(uuid.uuid4()), standard_id=std.id, name="Physics", code="PHY11-9C", is_active=True)
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Units and Measurements", is_active=True)
    db_session.add(ch)
    db_session.flush()
    top = Topic(id=str(uuid.uuid4()), chapter_id=ch.id, topic_order=1, title="SI Units", is_active=True)
    db_session.add(top)
    db_session.flush()

    # Add an unapproved DRAFT learning record in runtime DB -> must NEVER be returned to students
    draft_lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=top.id,
        title="Unapproved Draft Lesson",
        content_type=ContentType.TEXT,
        content_text="Secret draft text not for students.",
        content_metadata={"academic_review": {"status": "PENDING_REVIEW", "purpose_eligibility": {"student_learning": False}}},
    )
    db_session.add(draft_lc)

    rev = User(id=str(uuid.uuid4()), name="Rev 9C", email=f"rev9c_{uuid.uuid4().hex[:5]}@example.com", hashed_password="x", role=UserRole.REVIEWER, is_active=True)
    stu = User(id=str(uuid.uuid4()), name="Stu 9C", email=f"stu9c_{uuid.uuid4().hex[:5]}@example.com", hashed_password="x", role=UserRole.STUDENT, is_active=True)
    db_session.add_all([rev, stu])
    db_session.flush()
    rev_h = _make_auth_headers(db_session, rev)
    stu_h = _make_auth_headers(db_session, stu)
    db_session.commit()

    # 2. Seed disposable staging DB with 1 clean record + 1 quarantined record
    st_path = tmp_path / "disposable_staging.db"
    st_url = f"sqlite:///{st_path.as_posix()}"
    st_eng = create_engine(st_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=st_eng)
    StSess = sessionmaker(bind=st_eng, autoflush=False, autocommit=False)
    with StSess() as sdb:
        sdb.add(Standard(id=std.id, grade_number=11, name=std.name, is_active=True))
        sdb.add(Subject(id=subj.id, standard_id=std.id, name=subj.name, code=subj.code, is_active=True))
        sdb.add(Chapter(id=ch.id, subject_id=subj.id, chapter_number=1, title=ch.title, is_active=True))
        sdb.add(Topic(id=top.id, chapter_id=ch.id, topic_order=1, title=top.title, is_active=True))
        tb = TextbookVolume(
            id=str(uuid.uuid4()),
            subject_id=subj.id,
            title="NCERT Class 11 Physics Part 1",
            edition="2025",
            publisher="NCERT",
            document_sha256="abc123",
            page_count=10,
            publication_stage="QUALITY_ASSESSED",
        )
        sdb.add(tb)
        sdb.flush()
        p_clean = TextbookPageRecord(
            id=str(uuid.uuid4()),
            textbook_id=tb.id,
            chapter_id=ch.id,
            topic_id=top.id,
            pdf_page_number=2,
            printed_page_number="2",
            page_classification="TEXT",
            extraction_method="PYMUPDF",
            verification_status="EXTRACTED_NO_CORRUPTION_DETECTED",
            has_math_regions=True,
            figure_count=1,
            content_sha256="clean-page-sha256",
        )
        sdb.add(p_clean)
        sdb.flush()
        sdb.add(
            TextbookRegionRecord(
                id=str(uuid.uuid4()),
                textbook_id=tb.id,
                textbook_page_id=p_clean.id,
                region_index=0,
                pdf_page_number=2,
                region_type="MATH",
                processing_status="AUTOMATICALLY_VALIDATED",
            )
        )
        lc_clean = LearningContent(
            id=str(uuid.uuid4()),
            topic_id=top.id,
            content_type=ContentType.TEXT,
            title="SI Base Quantities",
            content_text="The seven SI base units include metre, kilogram, and second.",
            source_document="NCERT Class 11 Physics Part 1",
            source_page=2,
        )
        top_q = Topic(id=str(uuid.uuid4()), chapter_id=ch.id, topic_order=2, title="Quarantined Topic", is_active=True)
        sdb.add(top_q)
        sdb.flush()
        p_q = TextbookPageRecord(
            id=str(uuid.uuid4()),
            textbook_id=tb.id,
            chapter_id=ch.id,
            topic_id=top_q.id,
            pdf_page_number=3,
            printed_page_number="3",
            page_classification="MIXED",
            extraction_method="PYMUPDF",
            verification_status="QUARANTINED_MATH_REGIONS",
            content_sha256="quar-page-sha256",
        )
        sdb.add(p_q)
        sdb.flush()
        sdb.add(
            TextbookRegionRecord(
                id=str(uuid.uuid4()),
                textbook_id=tb.id,
                textbook_page_id=p_q.id,
                region_index=0,
                pdf_page_number=3,
                region_type="MATH",
                processing_status="QUARANTINED",
            )
        )
        lc_quar = LearningContent(
            id=str(uuid.uuid4()),
            topic_id=top_q.id,
            content_type=ContentType.TEXT,
            title="Quarantined Formula Section",
            content_text="Corrupted math glyphs",
            source_document="NCERT Class 11 Physics Part 1",
            source_page=3,
        )
        lc_clean_id = lc_clean.id
        lc_quar_id = lc_quar.id
        sdb.add_all([lc_clean, lc_quar])
        sdb.commit()

    prev_url = getattr(app.state, "staging_db_url", None)
    app.state.staging_db_url = st_url
    try:
        client = TestClient(app)

        # Student forbidden from staging queue & promotion
        assert client.get("/api/v1/academic-review/staging-queue", headers=stu_h).status_code == 403
        assert client.post(
            f"/api/v1/academic-review/staging/{lc_clean_id}/promote",
            json={"expected_content_fingerprint": "deadbeef", "usage_rights_cleared": True},
            headers=stu_h,
        ).status_code == 403

        # Reviewer inspects staging queue
        q_res = client.get("/api/v1/academic-review/staging-queue", headers=rev_h)
        assert q_res.status_code == 200
        items = {x["id"]: x for x in q_res.json()["items"]}
        assert items[lc_clean_id]["quarantine_status"] == "CLEAN"
        assert items[lc_clean_id]["textbook_provenance"]["publisher"] == "NCERT"
        assert items[lc_clean_id]["equations_count"] >= 1
        assert items[lc_clean_id]["diagrams_count"] == 1
        assert items[lc_quar_id]["quarantine_status"] == "QUARANTINED"

        # Quarantined record rejected
        r_q = client.post(
            f"/api/v1/academic-review/staging/{lc_quar_id}/promote",
            json={"expected_content_fingerprint": items[lc_quar_id]["content_fingerprint"], "usage_rights_cleared": True},
            headers=rev_h,
        )
        assert r_q.status_code == 422

        # Rights-restricted (usage_rights_cleared=False) rejected
        r_rights = client.post(
            f"/api/v1/academic-review/staging/{lc_clean_id}/promote",
            json={"expected_content_fingerprint": items[lc_clean_id]["content_fingerprint"], "usage_rights_cleared": False},
            headers=rev_h,
        )
        assert r_rights.status_code == 422

        # Stale fingerprint rejected (409)
        r_stale = client.post(
            f"/api/v1/academic-review/staging/{lc_clean_id}/promote",
            json={"expected_content_fingerprint": "0000000000000000", "usage_rights_cleared": True},
            headers=rev_h,
        )
        assert r_stale.status_code == 409

        # Controlled promotion succeeds and is idempotent
        r_ok = client.post(
            f"/api/v1/academic-review/staging/{lc_clean_id}/promote",
            json={"expected_content_fingerprint": items[lc_clean_id]["content_fingerprint"], "usage_rights_cleared": True, "notes": "Verified"},
            headers=rev_h,
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["action"] == "PROMOTED"

        r_ok2 = client.post(
            f"/api/v1/academic-review/staging/{lc_clean_id}/promote",
            json={"expected_content_fingerprint": items[lc_clean_id]["content_fingerprint"], "usage_rights_cleared": True},
            headers=rev_h,
        )
        assert r_ok2.status_code == 200
        assert r_ok2.json()["action"] == "REUSED_OR_UPDATED"

        # Student visibility: ONLY promoted approved record returned, NEVER draft_lc or quarantined
        stu_lessons = client.get(f"/api/v1/topics/{top.id}/content", headers=stu_h)
        assert stu_lessons.status_code == 200
        titles = [x["title"] for x in stu_lessons.json()]
        assert titles == ["SI Base Quantities"]
        assert "Unapproved Draft Lesson" not in titles
    finally:
        app.state.staging_db_url = prev_url
        st_eng.dispose()
