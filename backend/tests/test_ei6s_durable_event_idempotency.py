"""
EI-6S Focused Verification Tests: Durable Cross-Process Learning Event Idempotency.

Covers:
- Reversible Alembic migration (m9b0c1d2e3f4 -> n0c1d2e3f4a5 -> m9b0c1d2e3f4 -> n0c1d2e3f4a5)
  on a disposable copy of data/edunavika_runtime.db
- DB-level unique constraint & SAVEPOINT safety (auto_commit=False preserves outer transaction)
- Duplicate submissions cannot increment TopicPerformance or create duplicate LearningEvents
- Legacy metadata-based idempotency compatibility (idempotency_key=NULL)
- True independent OS subprocess concurrency (2 processes racing on same idempotency_key)
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import uuid

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import EventType, UserRole
from backend.app.models.adaptive_models import LearningEvent, TopicPerformance
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.services.event_recorder import EventRecorderService

REPO_ROOT = Path(__file__).resolve().parents[2]


def _seed_ei6s(db_session):
    std11 = Standard(grade_number=11, name=f"Std 11 EI6S {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std11)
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
    u = User(
        id=str(uuid.uuid4()),
        email=f"ei6s_{uuid.uuid4().hex[:5]}@test.edu",
        name="Stu EI6S",
        hashed_password=get_password_hash("TestPass123!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(u)
    db_session.flush()
    stu = StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=std11.id, preferred_language="en")
    db_session.add(stu)
    db_session.commit()
    return t1, stu


def test_ei6s_disposable_runtime_clone_migration_roundtrip(tmp_path, monkeypatch):
    src = REPO_ROOT / "data" / "edunavika_runtime.db"
    if not src.exists():
        pytest.skip("data/edunavika_runtime.db not present")

    clone = tmp_path / "ei6s_rt_clone.db"
    shutil.copy2(src, clone)
    db_url = f"sqlite:///{clone.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))

    c0 = sqlite3.connect(clone)
    rev_before = c0.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    ev_before = c0.execute("SELECT COUNT(*) FROM learning_events").fetchone()[0]
    c0.close()
    assert rev_before in {"m9b0c1d2e3f4", "n0c1d2e3f4a5"}
    if rev_before == "n0c1d2e3f4a5":
        command.downgrade(cfg, "m9b0c1d2e3f4")

    # Upgrade to n0c1d2e3f4a5
    command.upgrade(cfg, "n0c1d2e3f4a5")
    eng = create_engine(db_url)
    insp = inspect(eng)
    cols = {c["name"] for c in insp.get_columns("learning_events")}
    assert "idempotency_key" in cols
    idx_names = {ix["name"]: ix["unique"] for ix in insp.get_indexes("learning_events")}
    assert idx_names.get("uq_learning_events_idempotency_key") in (True, 1)
    eng.dispose()

    c1 = sqlite3.connect(clone)
    assert c1.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert c1.execute("PRAGMA foreign_key_check").fetchall() == []
    assert c1.execute("SELECT COUNT(*) FROM learning_events").fetchone()[0] == ev_before
    c1.close()

    # Downgrade back to m9b0c1d2e3f4
    command.downgrade(cfg, "m9b0c1d2e3f4")
    eng2 = create_engine(db_url)
    cols_down = {c["name"] for c in inspect(eng2).get_columns("learning_events")}
    assert "idempotency_key" not in cols_down
    eng2.dispose()

    # Re-upgrade cleanly
    command.upgrade(cfg, "n0c1d2e3f4a5")
    c2 = sqlite3.connect(clone)
    assert c2.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert c2.execute("SELECT version_num FROM alembic_version").fetchone()[0] == "n0c1d2e3f4a5"
    c2.close()


def test_ei6s_db_unique_constraint_savepoint_and_legacy_metadata_compat(db_session):
    t1, stu = _seed_ei6s(db_session)
    now = datetime.now(timezone.utc)

    # 1. Insert first event with durable idempotency_key
    ev1 = EventRecorderService.record_event(
        db=db_session, student_id=stu.id, topic_id=t1.id,
        event_type=EventType.PRACTICE, timestamp=now, correctness=True,
        response_time_ms=4000, hint_used=False, idempotency_key="ei6s-key-001", auto_commit=False,
    )
    # 2. Duplicate call in same transaction (auto_commit=False) returns winner without mutating TopicPerformance
    ev1_dup = EventRecorderService.record_event(
        db=db_session, student_id=stu.id, topic_id=t1.id,
        event_type=EventType.PRACTICE, timestamp=now, correctness=False,
        response_time_ms=9000, hint_used=True, idempotency_key="ei6s-key-001", auto_commit=False,
    )
    db_session.commit()
    assert ev1_dup.id == ev1.id
    perf = db_session.query(TopicPerformance).filter(TopicPerformance.student_id == stu.id, TopicPerformance.topic_id == t1.id).first()
    assert perf.total_attempts == 1
    assert perf.correct_attempts == 1

    # 3. Direct raw duplicate insert violates DB unique constraint
    db_session.add(
        LearningEvent(
            id=str(uuid.uuid4()), student_id=stu.id, topic_id=t1.id,
            event_type=EventType.PRACTICE, timestamp=now, correctness=True,
            idempotency_key="ei6s-key-001",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # 4. Legacy metadata-based idempotency (idempotency_key=NULL) stays compatible
    legacy_ev = LearningEvent(
        id=str(uuid.uuid4()), student_id=stu.id, topic_id=t1.id,
        event_type=EventType.PRACTICE, timestamp=now, correctness=True,
        idempotency_key=None, event_metadata={"idempotency_key": "legacy-meta-key-99"},
    )
    db_session.add(legacy_ev)
    db_session.commit()

    got = EventRecorderService.record_event(
        db=db_session, student_id=stu.id, topic_id=t1.id,
        event_type=EventType.PRACTICE, timestamp=now, correctness=False,
        idempotency_key="legacy-meta-key-99", auto_commit=True,
    )
    assert got.id == legacy_ev.id


def test_ei6s_independent_processes_race_single_event(tmp_path, monkeypatch):
    db_path = tmp_path / "ei6s_multi_proc.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    command.upgrade(Config(str(REPO_ROOT / "backend" / "alembic.ini")), "head")

    from sqlalchemy.orm import sessionmaker

    eng = create_engine(db_url, connect_args={"check_same_thread": False, "timeout": 30})
    Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    with Sess() as db:
        t1, stu = _seed_ei6s(db)
        sid, tid = stu.id, t1.id
    eng.dispose()

    worker_script = tmp_path / "ei6s_worker.py"
    worker_script.write_text(
        f"""
import os, sys
sys.path.insert(0, r"{REPO_ROOT}")
os.environ["DATABASE_URL"] = r"{db_url}"
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.domain.enums import EventType
from backend.app.services.event_recorder import EventRecorderService

eng = create_engine(r"{db_url}", connect_args={{"check_same_thread": False, "timeout": 30}})
Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
with Sess() as db:
    ev = EventRecorderService.record_event(
        db=db, student_id="{sid}", topic_id="{tid}",
        event_type=EventType.PRACTICE, correctness=True,
        response_time_ms=3200, hint_used=False,
        idempotency_key="ei6s-cross-proc-key-1", auto_commit=True,
    )
    print(ev.id)
eng.dispose()
""",
        encoding="utf-8",
    )

    p1 = subprocess.Popen([sys.executable, str(worker_script)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    p2 = subprocess.Popen([sys.executable, str(worker_script)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out1, err1 = p1.communicate(timeout=20)
    out2, err2 = p2.communicate(timeout=20)
    assert p1.returncode == 0, err1
    assert p2.returncode == 0, err2
    assert out1.strip() == out2.strip()

    conn = sqlite3.connect(db_path)
    ev_cnt = conn.execute("SELECT COUNT(*) FROM learning_events WHERE idempotency_key = 'ei6s-cross-proc-key-1'").fetchone()[0]
    perf_attempts = conn.execute("SELECT total_attempts FROM topic_performances WHERE student_id = ? AND topic_id = ?", (sid, tid)).fetchone()[0]
    conn.close()
    assert ev_cnt == 1
    assert perf_attempts == 1
