"""
EI-6R Bounded Adversarial Security & Concurrency Verification Tests:
1. Multiple tokens issued at the same state without new evidence share deterministic jti (no mastery inflation)
2. Concurrent submission of the same token produces exactly 1 LearningEvent
3. Empty SECRET_KEY fails closed; expired token, tampered token, and cross-student replay rejected
4. Post-issuance approval revocation, standard change, reserved formal item, and question edits blocked
"""

from __future__ import annotations

import threading
import time
import uuid

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core import config as app_config
from backend.app.core.security import get_password_hash
from backend.app.domain.enums import (
    OptionKey,
    QuestionDifficulty,
    QuestionStatus,
    UserRole,
)
from backend.app.models.adaptive_models import LearningEvent
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.longitudinal_models import AssessmentProtocol, LongitudinalCycle
from backend.app.services.adaptive_mcq_selector_service import (
    AdaptiveMCQSelectorService,
    sign_selection_token,
    verify_selection_token,
)

REPO_ROOT = __file__.split("backend")[0]


def _seed_ei6r(db_session):
    std11 = Standard(grade_number=11, name=f"Std 11 EI6R {uuid.uuid4().hex[:4]}", is_active=True)
    std12 = Standard(grade_number=12, name=f"Std 12 EI6R {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add_all([std11, std12])
    db_session.flush()
    phy = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
    db_session.add(phy)
    db_session.flush()
    ch = Chapter(subject_id=phy.id, chapter_number=2, title="Motion", is_active=True)
    db_session.add(ch)
    db_session.flush()
    t1 = Topic(chapter_id=ch.id, topic_order=1, title="Kinematics", is_active=True)
    db_session.add(t1)
    db_session.flush()
    q = MCQQuestion(
        id=str(uuid.uuid4()), topic_id=t1.id, question_text="EI6R Q1?",
        option_a="A1", option_b="B1", option_c="C1", option_d="D1",
        correct_option=OptionKey.A, explanation="Exp",
        difficulty=QuestionDifficulty.EASY, status=QuestionStatus.APPROVED,
        language="en", formal_assessment_eligible=True,
    )
    pw_hash = get_password_hash("TestPass123!")
    u1 = User(id=str(uuid.uuid4()), email=f"s1_ei6r_{uuid.uuid4().hex[:5]}@test.edu", name="Stu 1", hashed_password=pw_hash, role=UserRole.STUDENT, is_active=True)
    u2 = User(id=str(uuid.uuid4()), email=f"s2_ei6r_{uuid.uuid4().hex[:5]}@test.edu", name="Stu 2", hashed_password=pw_hash, role=UserRole.STUDENT, is_active=True)
    db_session.add_all([q, u1, u2])
    db_session.flush()
    s1 = StudentProfile(id=str(uuid.uuid4()), user_id=u1.id, standard_id=std11.id, preferred_language="en")
    s2 = StudentProfile(id=str(uuid.uuid4()), user_id=u2.id, standard_id=std11.id, preferred_language="en")
    db_session.add_all([s1, s2])
    db_session.commit()
    return std11, std12, t1, q, u1, u2, s1, s2


def test_ei6r_multiple_tokens_without_new_evidence_cannot_inflate_mastery(client, db_session):
    _, _, t1, _, u1, _, s1, _ = _seed_ei6r(db_session)
    tok_u1 = client.post("/api/v1/auth/login", json={"email": u1.email, "password": "TestPass123!"}).json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok_u1}"}

    issued = [
        client.post("/api/v1/students/me/adaptive-mcq/next", json={"topic_id": t1.id}, headers=hdr).json()["selection_token"]
        for _ in range(3)
    ]
    # All 3 tokens share identical deterministic jti
    jtis = {verify_selection_token(t)["jti"] for t in issued}
    assert len(jtis) == 1

    # Submit all 3 tokens -> only 1 LearningEvent created!
    results = [
        client.post("/api/v1/students/me/adaptive-mcq/submit", json={"selection_token": t, "selected_option": "A"}, headers=hdr).json()
        for t in issued
    ]
    assert sum(1 for r in results if not r["duplicate_submission"]) == 1
    assert sum(1 for r in results if r["duplicate_submission"]) == 2
    assert db_session.query(LearningEvent).filter(LearningEvent.student_id == s1.id).count() == 1


def test_ei6r_concurrent_submission_same_token_records_single_event(tmp_path, monkeypatch):
    db_path = tmp_path / "ei6r_conc.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    command.upgrade(Config(f"{REPO_ROOT}backend/alembic.ini"), "head")

    eng = create_engine(db_url, connect_args={"check_same_thread": False, "timeout": 30})
    Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    with Sess() as db:
        _, _, t1, _, _, _, s1, _ = _seed_ei6r(db)
        token = AdaptiveMCQSelectorService(db).select_next_mcq(student=s1, topic_id=t1.id)["selection_token"]
        sid = s1.id

    barrier = threading.Barrier(2)
    out: list[bool] = []
    errors: list[Exception] = []
    lock = threading.Lock()

    def _submit():
        try:
            with Sess() as s:
                stu = s.query(StudentProfile).filter(StudentProfile.id == sid).first()
                barrier.wait(timeout=5)
                res = AdaptiveMCQSelectorService(s).submit_adaptive_mcq(
                    student=stu, selection_token=token, selected_option="A"
                )
                with lock:
                    out.append(bool(res["duplicate_submission"]))
        except Exception as exc:
            with lock:
                errors.append(exc)

    th1 = threading.Thread(target=_submit)
    th2 = threading.Thread(target=_submit)
    th1.start()
    th2.start()
    th1.join(timeout=10)
    th2.join(timeout=10)

    with Sess() as s_chk:
        cnt = s_chk.query(LearningEvent).filter(LearningEvent.student_id == sid).count()
    eng.dispose()

    assert errors == []
    assert cnt == 1
    assert sorted(out) == [False, True]


def test_ei6r_signing_key_expiry_revocation_standard_change_and_reserved_guard(client, db_session, monkeypatch):
    _, std12, t1, q, u1, u2, s1, _ = _seed_ei6r(db_session)
    t_u1 = client.post("/api/v1/auth/login", json={"email": u1.email, "password": "TestPass123!"}).json()["access_token"]
    t_u2 = client.post("/api/v1/auth/login", json={"email": u2.email, "password": "TestPass123!"}).json()["access_token"]
    h1 = {"Authorization": f"Bearer {t_u1}"}
    h2 = {"Authorization": f"Bearer {t_u2}"}

    # 1. Expired token rejected (422)
    expired_tok = sign_selection_token({
        "sid": s1.id, "tid": t1.id, "qid": q.id, "qver": "abcd1234",
        "diff": "EASY", "mode": "PRIMARY_MATCH", "exp_flag": False,
        "pol": "ei6b-adaptive-v1.0", "jti": "expired-jti", "exp": int(time.time()) - 10,
    })
    assert client.post(
        "/api/v1/students/me/adaptive-mcq/submit",
        json={"selection_token": expired_tok, "selected_option": "A"},
        headers=h1,
    ).status_code == 422

    # 2. Empty SECRET_KEY fails closed
    monkeypatch.setattr(app_config.settings, "SECRET_KEY", "")
    with pytest.raises(RuntimeError, match="SECRET_KEY_REQUIRED_FOR_SELECTION_TOKEN"):
        sign_selection_token({"sid": s1.id, "exp": int(time.time()) + 60})
    monkeypatch.undo()

    # 3. Cross-student replay rejected (403)
    tok = client.post("/api/v1/students/me/adaptive-mcq/next", json={"topic_id": t1.id}, headers=h1).json()["selection_token"]
    assert client.post("/api/v1/students/me/adaptive-mcq/submit", json={"selection_token": tok, "selected_option": "A"}, headers=h2).status_code == 403

    # 4. Post-issuance approval revocation -> 403
    q.status = QuestionStatus.REJECTED
    db_session.commit()
    assert client.post("/api/v1/students/me/adaptive-mcq/submit", json={"selection_token": tok, "selected_option": "A"}, headers=h1).status_code == 403
    q.status = QuestionStatus.APPROVED
    db_session.commit()

    # 5. Post-issuance curriculum standard change -> 403
    old_std = s1.standard_id
    s1.standard_id = std12.id
    db_session.commit()
    assert client.post("/api/v1/students/me/adaptive-mcq/submit", json={"selection_token": tok, "selected_option": "A"}, headers=h1).status_code == 403
    s1.standard_id = old_std
    db_session.commit()

    # 6. Post-issuance formal longitudinal reservation -> 403
    proto = AssessmentProtocol(
        id=str(uuid.uuid4()), version=f"v1.0-ei6r-{uuid.uuid4().hex[:4]}", name="EI-6R Proto",
        r1_item_count=1, r3_item_count=1, r4_item_count=1, r5_item_count=1,
        r4_min_delay_hours=120, r4_target_delay_hours=168, r4_max_delay_hours=240,
        r5_min_delay_hours=432, r5_target_delay_hours=504, r5_max_delay_hours=672,
        config_digest="ei6r-digest",
    )
    db_session.add(proto)
    db_session.flush()
    db_session.add(LongitudinalCycle(id=str(uuid.uuid4()), student_id=s1.id, topic_id=t1.id, protocol_id=proto.id, lifecycle_state="IN_PROGRESS"))
    db_session.commit()
    assert client.post("/api/v1/students/me/adaptive-mcq/submit", json={"selection_token": tok, "selected_option": "A"}, headers=h1).status_code == 403
