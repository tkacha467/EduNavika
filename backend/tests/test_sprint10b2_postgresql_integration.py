"""
Sprint 10B.2B: Real PostgreSQL Integration, Migration Parity, Constraint,
Concurrent Auth Transaction & Atomic CBT Scoring Verification.

Requires explicit environment variables pointing ONLY to the isolated disposable
PostgreSQL database (never SQLite or production):
  - EDUNAVIKA_PG_MIGRATOR_URL (migration role, e.g. edunavika_migrator)
  - EDUNAVIKA_PG_APP_URL (restricted runtime role, e.g. edunavika_app)
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
import uuid

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine.url import make_url
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import Settings
from backend.app.core.database import build_engine_kwargs
from backend.app.domain.enums import UserRole
from backend.app.models import Base
from backend.app.models.competitive_models import ExamPaper, Question
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.services.authentication_service import AuthenticationService
from backend.app.services.competitive_assessment_service import CompetitiveAssessmentService
from backend.app.services.pyq_processing_engine import PYQProcessingEngine


def _require_pg_urls() -> tuple[str, str]:
    mig_url = (os.getenv("EDUNAVIKA_PG_MIGRATOR_URL") or "").strip()
    app_url = (os.getenv("EDUNAVIKA_PG_APP_URL") or "").strip()
    if not mig_url or not app_url:
        pytest.skip("Set EDUNAVIKA_PG_MIGRATOR_URL and EDUNAVIKA_PG_APP_URL to run real PostgreSQL tests.")
    for u in (mig_url, app_url):
        parsed = make_url(u)
        if parsed.get_backend_name() != "postgresql":
            pytest.fail(f"Expected postgresql URL, got {parsed.get_backend_name()}")
        if parsed.database != "edunavika_pg_test":
            pytest.fail(f"Refusing to run destructive PG integration test on non-disposable DB: {parsed.database}")
    return mig_url, app_url


def _clear_pg_test_tables(app_url: str) -> None:
    """Deterministically remove all synthetic rows in FK-safe reverse order using the runtime role."""
    parsed = make_url(app_url)
    if parsed.get_backend_name() != "postgresql" or parsed.database != "edunavika_pg_test":
        raise RuntimeError(f"Refusing to clear non-disposable database: {parsed.database}")
    eng = create_engine(app_url, pool_size=2, max_overflow=2, pool_pre_ping=True)
    try:
        with eng.begin() as conn:
            for table in reversed(Base.metadata.sorted_tables):
                conn.execute(table.delete())
    finally:
        eng.dispose()


@pytest.fixture(scope="module")
def pg_migrated_urls() -> tuple[str, str]:
    mig_url, app_url = _require_pg_urls()
    old_db_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = mig_url
    try:
        cfg = Config("backend/alembic.ini")
        command.upgrade(cfg, "head")
    finally:
        if old_db_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_db_url
    _clear_pg_test_tables(app_url)
    try:
        yield mig_url, app_url
    finally:
        _clear_pg_test_tables(app_url)


@pytest.fixture(scope="function", autouse=True)
def _clean_pg_between_tests(request: pytest.FixtureRequest) -> None:
    """Ensure every live PG test starts and finishes with a clean edunavika_pg_test state."""
    if "pg_migrated_urls" not in request.fixturenames:
        yield
        return
    _, app_url = request.getfixturevalue("pg_migrated_urls")
    _clear_pg_test_tables(app_url)
    try:
        yield
    finally:
        _clear_pg_test_tables(app_url)


def test_pg_01_connectivity_version_and_security_settings(pg_migrated_urls):
    _, app_url = pg_migrated_urls
    s = Settings(
        ENV="production",
        SECRET_KEY="x" * 40,
        DATABASE_URL=app_url,
        DB_POOL_SIZE=5,
        DB_MAX_OVERFLOW=5,
    )
    kwargs = build_engine_kwargs(app_url, s)
    assert kwargs["pool_size"] == 5
    assert kwargs["max_overflow"] == 5
    assert kwargs["pool_pre_ping"] is True

    eng = create_engine(app_url, **kwargs)
    try:
        with eng.connect() as conn:
            ver = conn.execute(text("SELECT version()")).scalar()
            listen = conn.execute(text("SHOW listen_addresses")).scalar()
            scram = conn.execute(text("SHOW password_encryption")).scalar()
            max_conn = conn.execute(text("SHOW max_connections")).scalar()
            shared_buf = conn.execute(text("SHOW shared_buffers")).scalar()
            work_mem = conn.execute(text("SHOW work_mem")).scalar()
            assert "PostgreSQL 17" in str(ver)
            assert listen == "127.0.0.1"
            assert scram == "scram-sha-256"
            assert int(max_conn) == 50
            assert shared_buf == "128MB"
            assert work_mem == "4MB"
    finally:
        eng.dispose()


def test_pg_02_alembic_head_and_orm_schema_parity(pg_migrated_urls):
    _, app_url = pg_migrated_urls
    eng = create_engine(app_url, pool_size=5, max_overflow=5, pool_pre_ping=True)
    try:
        with eng.connect() as conn:
            rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
            assert rev == "l8a9b0c1d2e3"

        insp = inspect(eng)
        actual_tables = set(insp.get_table_names()) - {"alembic_version"}
        orm_tables = set(Base.metadata.tables.keys())
        assert actual_tables == orm_tables, (
            f"Missing in PG: {sorted(orm_tables - actual_tables)}; "
            f"Extra in PG: {sorted(actual_tables - orm_tables)}"
        )
        # Verify partial unique indexes exist on PostgreSQL
        enr_idx = {idx["name"] for idx in insp.get_indexes("student_enrollments")}
        ta_idx = {idx["name"] for idx in insp.get_indexes("teacher_actions")}
        assert "ix_student_active_enrollment_per_year" in enr_idx
        assert "uq_teacher_actions_active_intervention" in ta_idx
    finally:
        eng.dispose()


def test_pg_03_alembic_downgrade_and_reupgrade_portability(pg_migrated_urls):
    mig_url, _ = pg_migrated_urls
    old_db_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = mig_url
    try:
        cfg = Config("backend/alembic.ini")
        command.downgrade(cfg, "7bc787ffc064")
        command.upgrade(cfg, "head")
        eng = create_engine(mig_url, pool_size=2, max_overflow=2)
        try:
            with eng.connect() as conn:
                rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
                assert rev == "l8a9b0c1d2e3"
        finally:
            eng.dispose()
    finally:
        if old_db_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_db_url


def test_pg_04_json_datetime_fk_unique_constraints_and_concurrent_auth(pg_migrated_urls):
    _, app_url = pg_migrated_urls
    eng = create_engine(app_url, pool_size=5, max_overflow=5, pool_pre_ping=True)
    SessionPG = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    try:
        # 1. FK constraint + JSON + DateTime(timezone=True) + Unique constraint
        email = f"pg_auth_{uuid.uuid4().hex[:8]}@example.com"
        uid = str(uuid.uuid4())
        with SessionPG() as db:
            u = User(
                id=uid,
                name="PG Test User",
                email=email,
                hashed_password="hashed_pw_placeholder",
                role=UserRole.STUDENT,
                is_active=True,
            )
            db.add(u)
            db.commit()

        with SessionPG() as db:
            dup = User(
                id=str(uuid.uuid4()),
                name="Dup Email",
                email=email,
                hashed_password="x",
                role=UserRole.STUDENT,
                is_active=True,
            )
            db.add(dup)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

        # 2. Concurrent auth refresh rotation across separate PG connections
        with SessionPG() as db:
            auth_svc = AuthenticationService(db)
            sess_obj, raw_refresh, raw_csrf = auth_svc.create_session(uid)
            assert sess_obj.user_id == uid
            assert raw_refresh and raw_csrf
            db.commit()

        def _rotate(_idx: int):
            with SessionPG() as s_db:
                svc = AuthenticationService(s_db)
                try:
                    rotated = svc.rotate(raw_refresh)
                    if rotated is None:
                        s_db.rollback()
                        return ("REJECTED", None)
                    _child_sess, new_tok, new_csrf = rotated
                    assert new_tok != raw_refresh
                    assert new_csrf
                    s_db.commit()
                    return ("OK", new_tok)
                except Exception as exc:
                    s_db.rollback()
                    return ("ERR", type(exc).__name__)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(_rotate, [1, 2]))

        statuses = [r[0] for r in results]
        assert statuses.count("OK") == 1, f"Expected exactly 1 winning PG rotation, got {results}"
        assert statuses.count("REJECTED") + statuses.count("ERR") == 1, (
            f"Expected 1 losing PG rotation, got {results}"
        )
    finally:
        eng.dispose()


def test_pg_05_atomic_cbt_submission_and_scoring(pg_migrated_urls):
    _, app_url = pg_migrated_urls
    eng = create_engine(app_url, pool_size=5, max_overflow=5, pool_pre_ping=True)
    SessionPG = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    try:
        with SessionPG() as db:
            std = Standard(grade_number=11, name=f"Std 11 PG {uuid.uuid4().hex[:4]}", is_active=True)
            db.add(std)
            db.flush()
            phy = Subject(standard_id=std.id, name="Physics", code=f"PHY-PG-{uuid.uuid4().hex[:4]}", is_active=True)
            db.add(phy)
            db.flush()
            ch = Chapter(subject_id=phy.id, chapter_number=1, title="Kinematics", is_active=True)
            db.add(ch)
            db.flush()
            top = Topic(chapter_id=ch.id, topic_order=1, title="Motion", is_active=True)
            db.add(top)
            db.flush()

            u = User(
                id=str(uuid.uuid4()),
                name="PG CBT Student",
                email=f"pg_cbt_{uuid.uuid4().hex[:6]}@example.com",
                hashed_password="x",
                role=UserRole.STUDENT,
                is_active=True,
            )
            db.add(u)
            db.flush()
            sp = StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=std.id)
            db.add(sp)
            db.flush()

            pyq = PYQProcessingEngine(db)
            pid = f"JEE_MAIN_2025_PG_{uuid.uuid4().hex[:6]}"
            pyq.ingest_jee_main_paper(
                paper_identifier=pid,
                exam_year=2025,
                session_or_shift="Jan-S1",
                paper_code="S1",
                questions_payload=[
                    {
                        "paper_question_number": 1,
                        "topic_id": top.id,
                        "question_type": "NUMERICAL",
                        "question_text": "PG Numerical Test: 2 + 2 = ?",
                        "official_answer": "4.0",
                        "numerical_min_val": 3.9,
                        "numerical_max_val": 4.1,
                        "numerical_tolerance_epsilon": 0.1,
                    }
                ],
            )
            paper = db.query(ExamPaper).filter(ExamPaper.paper_identifier == pid).first()
            q = db.query(Question).filter(Question.exam_paper_id == paper.id).first()

            cas = CompetitiveAssessmentService(db)
            started = cas.start_assessment_session(
                student_id=sp.id,
                exam_code="JEE_MAIN",
                mode="FULL_MOCK",
                paper_id=paper.id,
            )
            sid = started["session_id"]
            cas.save_response(sid, question_id=q.id, numerical_value=4.05, status="ANSWERED", time_spent_seconds=12)
            res1 = cas.submit_assessment(sid)
            res2 = cas.submit_assessment(sid)
            assert res1["total_score"] == 4.0
            assert res2["total_score"] == 4.0
            assert res1["submitted_at"] is not None
            assert isinstance(datetime.fromisoformat(str(res1["submitted_at"]).replace("Z", "+00:00")), datetime)
    finally:
        eng.dispose()


def test_pg_06_runtime_role_least_privilege_boundaries(pg_migrated_urls):
    """
    Verify edunavika_app cannot run DDL, modify alembic_version, or escalate role privileges,
    while retaining read-only SELECT access to alembic_version.
    """
    _, app_url = pg_migrated_urls
    eng = create_engine(app_url, pool_size=2, max_overflow=2, pool_pre_ping=True)
    try:
        # Read-only access to alembic_version remains permitted
        with eng.connect() as conn:
            rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
            assert rev == "l8a9b0c1d2e3"

        forbidden_statements = [
            ("CREATE TABLE", "CREATE TABLE public._unauthorized_tbl (id INT)"),
            ("DROP TABLE", "DROP TABLE public.users"),
            ("ALTER TABLE", "ALTER TABLE public.users ADD COLUMN _unauth_col TEXT"),
            ("CREATE SCHEMA", "CREATE SCHEMA _unauthorized_schema"),
            ("INSERT alembic_version", "INSERT INTO public.alembic_version (version_num) VALUES ('deadbeef')"),
            ("UPDATE alembic_version", "UPDATE public.alembic_version SET version_num = 'deadbeef'"),
            ("DELETE alembic_version", "DELETE FROM public.alembic_version"),
            ("ALTER ROLE SUPERUSER", "ALTER ROLE edunavika_app SUPERUSER"),
            ("SET ROLE migrator", "SET ROLE edunavika_migrator"),
        ]
        for label, sql in forbidden_statements:
            with eng.connect() as conn:
                with pytest.raises(ProgrammingError) as exc_info:
                    conn.execute(text(sql))
                    conn.commit()
                msg = str(exc_info.value).lower()
                assert "permission denied" in msg or "must be" in msg or "insufficient" in msg, (
                    f"Unexpected error for forbidden {label}: {exc_info.value}"
                )
                conn.rollback()
    finally:
        eng.dispose()
