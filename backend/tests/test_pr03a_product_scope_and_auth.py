"""PR-03A Focused Verification: Centralized Product Scope & Authorization.

Covers:
- ProductScopePolicy (Std 11-12 Science only; JEE PCM, NEET PCB)
- Registration rejects Grade 10 (422), supports Grade 11 and 12 (201), never defaults to 10
- Legacy Grade 10 accounts flagged requires_profile_correction=True without silent reassignment
- Explicit POST /api/v1/auth/profile/standard rejects 10 (422) and accepts 11/12 (200)
- GET /api/v1/longitudinal/topics and /cycles do NOT create AssessmentProtocol/Cycle rows
"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import UserRole
from backend.app.domain.product_scope import ProductScopePolicy
from backend.app.main import app
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Standard
from backend.app.models.longitudinal_models import AssessmentProtocol, LongitudinalCycle


def _ensure_standards(db_session):
    out = {}
    for g in (10, 11, 12):
        st = db_session.query(Standard).filter(Standard.grade_number == g).first()
        if not st:
            st = Standard(grade_number=g, name=f"Standard {g}", is_active=True)
            db_session.add(st)
            db_session.flush()
        out[g] = st
    db_session.commit()
    return out


def test_pr03a_product_scope_policy_rules():
    assert ProductScopePolicy.is_supported_grade(11) is True
    assert ProductScopePolicy.is_supported_grade(12) is True
    assert ProductScopePolicy.is_supported_grade(10) is False
    assert ProductScopePolicy.is_supported_grade(None) is False

    assert ProductScopePolicy.is_subject_eligible_for_exam("Mathematics", "JEE_MAIN") is True
    assert ProductScopePolicy.is_subject_eligible_for_exam("Biology", "JEE_MAIN") is False
    assert ProductScopePolicy.is_subject_eligible_for_exam("Mathematics", "JEE_ADVANCED") is True
    assert ProductScopePolicy.is_subject_eligible_for_exam("Biology", "NEET_UG") is True
    assert ProductScopePolicy.is_subject_eligible_for_exam("Mathematics", "NEET_UG") is False

    ctx10 = ProductScopePolicy.build_student_scope_context(10)
    assert ctx10["in_supported_scope"] is False
    assert ctx10["requires_profile_correction"] is True
    assert ctx10["legacy_archived_grade"] is True
    assert ctx10["eligible_exams"] == []


def test_pr03a_registration_rejects_grade10_and_supports_11_12(db_session):
    _ensure_standards(db_session)
    client = TestClient(app)

    # Grade 10 rejected server-side
    r10 = client.post(
        "/api/v1/auth/register",
        json={"name": "Ten Stu", "email": f"g10_{uuid.uuid4().hex[:5]}@test.edu", "password": "StrongPassword123!", "grade_number": 10},
    )
    assert r10.status_code == 422

    # Grade 11 and 12 accepted
    for g in (11, 12):
        em = f"g{g}_{uuid.uuid4().hex[:5]}@test.edu"
        rg = client.post(
            "/api/v1/auth/register",
            json={"name": f"Stu {g}", "email": em, "password": "StrongPassword123!", "grade_number": g},
        )
        assert rg.status_code == 201, rg.text
        assert rg.json()["requires_profile_correction"] is False
        lg = client.post("/api/v1/auth/login", json={"email": em, "password": "StrongPassword123!"})
        assert lg.status_code == 200
        u = lg.json()["user"]
        assert u["grade_number"] == g
        assert u["in_supported_scope"] is True
        assert u["requires_profile_correction"] is False

    # Omitted grade does NOT default to 10
    em_none = f"gnull_{uuid.uuid4().hex[:5]}@test.edu"
    rn = client.post(
        "/api/v1/auth/register",
        json={"name": "Stu Unassigned", "email": em_none, "password": "StrongPassword123!"},
    )
    assert rn.status_code == 201
    assert rn.json()["requires_profile_correction"] is True
    lg_n = client.post("/api/v1/auth/login", json={"email": em_none, "password": "StrongPassword123!"})
    assert lg_n.json()["user"]["grade_number"] is None
    assert lg_n.json()["user"]["requires_profile_correction"] is True


def test_pr03a_legacy_grade10_profile_correction_and_no_get_side_effects(db_session):
    stds = _ensure_standards(db_session)
    em = f"legacy10_{uuid.uuid4().hex[:5]}@test.edu"
    u = User(
        id=str(uuid.uuid4()), email=em, name="Legacy Ten",
        hashed_password=get_password_hash("StrongPassword123!"), role=UserRole.STUDENT, is_active=True,
    )
    db_session.add(u)
    db_session.flush()
    prof = StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=stds[10].id)
    db_session.add(prof)
    db_session.commit()

    client = TestClient(app)
    lg = client.post("/api/v1/auth/login", json={"email": em, "password": "StrongPassword123!"})
    assert lg.status_code == 200
    tok = lg.json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    # Login preserves legacy grade_number=10 without silent reassignment, flags profile correction
    assert lg.json()["user"]["grade_number"] == 10
    assert lg.json()["user"]["requires_profile_correction"] is True
    db_session.refresh(prof)
    assert prof.standard_id == stds[10].id

    # GET longitudinal/topics & /cycles perform ZERO writes
    proto_before = db_session.query(AssessmentProtocol).count()
    cyc_before = db_session.query(LongitudinalCycle).count()
    assert client.get("/api/v1/longitudinal/topics", headers=hdr).status_code == 200
    assert client.get("/api/v1/longitudinal/cycles", headers=hdr).status_code == 200
    assert db_session.query(AssessmentProtocol).count() == proto_before
    assert db_session.query(LongitudinalCycle).count() == cyc_before

    # Explicit standard update rejects 10 and accepts 11
    assert client.post("/api/v1/auth/profile/standard", json={"grade_number": 10}, headers=hdr).status_code == 422
    ok11 = client.post("/api/v1/auth/profile/standard", json={"grade_number": 11}, headers=hdr)
    assert ok11.status_code == 200
    assert ok11.json()["grade_number"] == 11
    assert ok11.json()["in_supported_scope"] is True


def test_pr03a_adaptive_practice_empty_state_has_no_standard_10_reference(db_session):
    """Verify Standard 11 & 12 empty-state practice responses never reference retired Standard 10."""
    from backend.app.models.curriculum_models import Subject, Chapter, Topic
    from backend.app.services.adaptive_practice import adaptive_practice_service

    stds = _ensure_standards(db_session)

    for grade in (11, 12):
        subj = Subject(standard_id=stds[grade].id, name=f"Physics {grade}", code=f"PHY{grade}_{uuid.uuid4().hex[:4]}", is_active=True)
        db_session.add(subj)
        db_session.flush()
        chap = Chapter(subject_id=subj.id, chapter_number=1, title=f"Ch {grade}", is_active=True)
        db_session.add(chap)
        db_session.flush()
        top = Topic(chapter_id=chap.id, topic_order=1, title=f"Topic {grade}", is_active=True)
        db_session.add(top)
        db_session.flush()

        em = f"pr03a_empty_{grade}_{uuid.uuid4().hex[:6]}@test.edu"
        u = User(email=em, name=f"Stu {grade}", hashed_password=get_password_hash("StrongPassword123!"), role=UserRole.STUDENT, is_active=True)
        db_session.add(u)
        db_session.flush()
        prof = StudentProfile(user_id=u.id, standard_id=stds[grade].id, preferred_language="en")
        db_session.add(prof)
        db_session.commit()

        res = adaptive_practice_service.generate_practice_questions(db_session, student_id=prof.id, topic_id=top.id, count=3, language="en")
        assert res.total_questions == 0
        assert res.message is not None
        assert "Standard 10" not in res.message
        assert "not currently available" in res.message
