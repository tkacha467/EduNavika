import os
import shutil
import sqlite3
import tempfile
import uuid
import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base, get_db
from backend.app.core.security import get_password_hash
from backend.app.domain.enums import UserRole
from backend.app.main import app
from backend.app.models import (
    Chapter,
    Examination,
    ExamPaper,
    LearningQuest,
    Question,
    QuestionOption,
    Standard,
    Subject,
    Topic,
    User,
)

_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ALEMBIC_INI = os.path.join(_ROOT_DIR, "backend", "alembic.ini")
CANONICAL_DB = os.path.join(_ROOT_DIR, "edunavika.db")


def _new_temp_db() -> str:
    fd, path = tempfile.mkstemp(suffix=".db", prefix="edunavika_c1r_test_")
    os.close(fd)
    return path


def _cleanup_db(path: str) -> None:
    for p in (path, f"{path}-wal", f"{path}-shm"):
        if os.path.exists(p):
            try:
                os.unlink(p)
            except Exception:
                pass


def _alembic_cfg(db_path: str, monkeypatch) -> Config:
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    cfg = Config(ALEMBIC_INI)
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    return cfg


def test_c1r_01_single_head_and_fresh_schema_matches_orm(monkeypatch):
    cfg = Config(ALEMBIC_INI)
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert heads == ["n0c1d2e3f4a5"]

    db_path = _new_temp_db()
    try:
        acfg = _alembic_cfg(db_path, monkeypatch)
        command.upgrade(acfg, "head")
        # Idempotent repeated upgrade head
        command.upgrade(acfg, "head")

        conn = sqlite3.connect(db_path)
        c = conn.cursor()
        assert c.execute("SELECT version_num FROM alembic_version").fetchall() == [("n0c1d2e3f4a5",)]
        assert c.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        c.execute("PRAGMA foreign_keys = ON")
        assert c.execute("PRAGMA foreign_key_check").fetchall() == []

        db_tables = {
            r[0]
            for r in c.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != 'alembic_version'"
            ).fetchall()
        }
        orm_tables = set(Base.metadata.tables.keys())
        assert db_tables == orm_tables

        # users.role supports 8-character REVIEWER
        user_cols = {r[1]: r for r in c.execute("PRAGMA table_info(users)").fetchall()}
        assert user_cols["role"][2].upper() == "VARCHAR(8)"

        # learning_quests columns and indexes present
        lq_cols = {r[1] for r in c.execute("PRAGMA table_info(learning_quests)").fetchall()}
        assert {"id", "student_id", "quest_type", "title", "status", "xp_reward"}.issubset(lq_cols)
        lq_idxs = {r[1] for r in c.execute("PRAGMA index_list(learning_quests)").fetchall()}
        assert "ix_learning_quests_student_status" in lq_idxs
        conn.close()
    finally:
        _cleanup_db(db_path)


def test_c1r_02_historical_clone_preserves_learning_quests_and_roles(monkeypatch):
    if not os.path.exists(CANONICAL_DB):
        pytest.skip("Canonical DB not present")

    db_path = _new_temp_db()
    try:
        shutil.copy2(CANONICAL_DB, db_path)
        pre_conn = sqlite3.connect(db_path)
        pre_quests = pre_conn.execute(
            "SELECT id, student_id, quest_type, status, xp_reward FROM learning_quests ORDER BY id"
        ).fetchall()
        pre_roles = pre_conn.execute("SELECT id, role FROM users ORDER BY id").fetchall()
        pre_conn.close()

        acfg = _alembic_cfg(db_path, monkeypatch)
        command.upgrade(acfg, "head")
        command.upgrade(acfg, "head")

        post_conn = sqlite3.connect(db_path)
        assert post_conn.execute("SELECT version_num FROM alembic_version").fetchall() == [("n0c1d2e3f4a5",)]
        assert post_conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert post_conn.execute("PRAGMA foreign_key_check").fetchall() == []
        post_quests = post_conn.execute(
            "SELECT id, student_id, quest_type, status, xp_reward FROM learning_quests ORDER BY id"
        ).fetchall()
        post_roles = post_conn.execute("SELECT id, role FROM users ORDER BY id").fetchall()
        user_cols = {r[1]: r for r in post_conn.execute("PRAGMA table_info(users)").fetchall()}
        assert user_cols["role"][2].upper() == "VARCHAR(8)"
        post_conn.close()

        assert post_quests == pre_quests
        assert len(post_quests) >= 3
        assert post_roles == pre_roles
    finally:
        _cleanup_db(db_path)


def test_c1r_03_invalid_role_and_ambiguous_schema_fail_explicitly(monkeypatch):
    # 1. Invalid role in users blocks migration
    db_role = _new_temp_db()
    try:
        acfg = _alembic_cfg(db_role, monkeypatch)
        command.upgrade(acfg, "a7b8c9d0e1f2")
        conn = sqlite3.connect(db_role)
        conn.execute(
            "INSERT INTO users (id, name, email, hashed_password, role, is_active, created_at, updated_at, token_version) "
            "VALUES ('bad-u1', 'Bad Role', 'bad@edunavika.org', 'hash', 'BOGUS', 1, '2026-01-01', '2026-01-01', 1)"
        )
        conn.commit()
        conn.close()
        with pytest.raises(RuntimeError, match="unsupported role"):
            command.upgrade(acfg, "head")
    finally:
        _cleanup_db(db_role)

    # 2. Ambiguous learning_quests schema blocks migration
    db_lq = _new_temp_db()
    try:
        acfg = _alembic_cfg(db_lq, monkeypatch)
        command.upgrade(acfg, "a7b8c9d0e1f2")
        conn = sqlite3.connect(db_lq)
        conn.execute("CREATE TABLE learning_quests (id VARCHAR(36) PRIMARY KEY, title TEXT)")
        conn.commit()
        conn.close()
        with pytest.raises(RuntimeError, match="Ambiguous historical learning_quests"):
            command.upgrade(acfg, "head")
    finally:
        _cleanup_db(db_lq)


def test_c1r_04_downgrade_preserves_learning_quests_and_blocks_reviewer_truncation(monkeypatch):
    db_path = _new_temp_db()
    try:
        acfg = _alembic_cfg(db_path, monkeypatch)
        command.upgrade(acfg, "head")

        conn = sqlite3.connect(db_path)
        conn.execute(
            "INSERT INTO users (id, name, email, hashed_password, role, is_active, created_at, updated_at, token_version) "
            "VALUES ('rev-u1', 'Rev User', 'rev@edunavika.org', 'hash', 'REVIEWER', 1, '2026-01-01', '2026-01-01', 1)"
        )
        conn.commit()
        conn.close()

        with pytest.raises(RuntimeError, match="REVIEWER"):
            command.downgrade(acfg, "a7b8c9d0e1f2")

        # Remove REVIEWER user; downgrade succeeds and preserves learning_quests table
        conn = sqlite3.connect(db_path)
        conn.execute("DELETE FROM users WHERE id = 'rev-u1'")
        conn.commit()
        conn.close()

        command.downgrade(acfg, "a7b8c9d0e1f2")
        conn = sqlite3.connect(db_path)
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert "learning_quests" in tables
        conn.close()
    finally:
        _cleanup_db(db_path)


def test_c1r_05_migration_backed_full_application_workflows(monkeypatch):
    """Verifies end-to-end workflows on an Alembic-initialized (not create_all) SQLite database."""
    db_path = _new_temp_db()
    eng = None
    try:
        acfg = _alembic_cfg(db_path, monkeypatch)
        command.upgrade(acfg, "head")

        eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})

        @event.listens_for(eng, "connect")
        def _fk_on(dbapi_conn, _rec):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        MigSession = sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)

        # Seed minimal curriculum + reviewer user (no ORM create_all!)
        seed_db = MigSession()
        std11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Class 11", is_active=True)
        seed_db.add(std11)
        seed_db.flush()
        subj = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Chemistry", code="CHEM-11")
        subj11 = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Physics", code="PHYS-11")
        seed_db.add_all([subj, subj11])
        seed_db.flush()
        chap = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Chemical Reactions and Equations")
        chap11 = Chapter(id=str(uuid.uuid4()), subject_id=subj11.id, chapter_number=1, title="Units and Measurements")
        seed_db.add_all([chap, chap11])
        seed_db.flush()
        topic = Topic(id=str(uuid.uuid4()), chapter_id=chap.id, topic_order=1, title="Chemical Reactions and Equations")
        topic11 = Topic(id=str(uuid.uuid4()), chapter_id=chap11.id, topic_order=1, title="Physical Quantities")
        seed_db.add_all([topic, topic11])
        seed_db.add(Examination(code="JEE_MAIN", name="JEE Main", conducting_body="NTA", is_active=True))
        seed_db.flush()

        paper = ExamPaper(
            id=str(uuid.uuid4()),
            exam_code="JEE_MAIN",
            exam_year=2024,
            session_or_shift="Jan Shift 1",
            paper_identifier="JEE_MAIN_2024_C1R",
            total_questions=1,
        )
        seed_db.add(paper)
        seed_db.flush()
        q11 = Question(
            id=str(uuid.uuid4()),
            exam_paper_id=paper.id,
            paper_question_number=1,
            topic_id=topic11.id,
            question_type="SCQ",
            question_text="SI unit of length is:",
            correct_answer_raw="A",
            answer_verification_status="VERIFIED",
            rights_status="CLEARED",
            publish_permission="APPROVED",
            evaluation_policy="SCQ_EXACT",
            scoring_policy_version="JEE_MAIN_2022_2024_V1",
            official_status="REGULAR",
            quarantine_status="CLEAN",
            eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
            verification_status="FULLY_VERIFIED",
            content_hash="c1r_hash_1",
        )
        seed_db.add(q11)
        seed_db.flush()
        seed_db.add(QuestionOption(id=str(uuid.uuid4()), question_id=q11.id, option_key="A", option_text="Metre", is_correct=True, sort_order=0))
        seed_db.add(QuestionOption(id=str(uuid.uuid4()), question_id=q11.id, option_key="B", option_text="Second", is_correct=False, sort_order=1))
        std11_id = std11.id
        paper_id = paper.id

        rev_pw = "ReviewerPass#2026"
        reviewer = User(
            id=str(uuid.uuid4()),
            name="Portal Reviewer",
            email="reviewer.c1r@edunavika.org",
            hashed_password=get_password_hash(rev_pw),
            role=UserRole.REVIEWER,
            is_active=True,
        )
        seed_db.add(reviewer)
        seed_db.commit()
        topic_id = topic.id
        std_id = std11.id
        subj_id = subj.id
        chap_id = chap.id
        seed_db.close()

        def _override_get_db():
            s = MigSession()
            try:
                yield s
            finally:
                s.close()

        from backend.tests.conftest import override_get_db as default_override
        app.dependency_overrides[get_db] = _override_get_db
        try:
            with TestClient(app) as c:
                # 1. Student registration & login
                stu_email = "student.c1r@edunavika.org"
                stu_pw = "StudentPass#2026"
                reg = c.post(
                    "/api/v1/auth/register",
                    json={"name": "C1R Student", "email": stu_email, "password": stu_pw, "standard_id": std_id},
                )
                assert reg.status_code == 201, reg.text

                login_stu = c.post("/api/v1/auth/login", json={"email": stu_email, "password": stu_pw})
                assert login_stu.status_code == 200
                stu_token = login_stu.json()["access_token"]
                stu_csrf = login_stu.cookies.get("edunavika_csrf")
                stu_headers = {"Authorization": f"Bearer {stu_token}"}
                stu_user_id = login_stu.json()["user"]["id"]

                from backend.app.models import StudentProfile
                sp_db = MigSession()
                student_id = sp_db.query(StudentProfile).filter(StudentProfile.user_id == stu_user_id).first().id
                sp_db.close()

                # 2. Reviewer login & role-based access
                login_rev = c.post("/api/v1/auth/login", json={"email": "reviewer.c1r@edunavika.org", "password": rev_pw})
                assert login_rev.status_code == 200
                rev_headers = {"Authorization": f"Bearer {login_rev.json()['access_token']}"}
                rev_db = MigSession()
                assert rev_db.query(User).filter(User.email == "reviewer.c1r@edunavika.org").first().role == UserRole.REVIEWER
                rev_db.close()

                assert c.get("/api/v1/competitive/review/unverified", headers=stu_headers).status_code == 403
                assert c.get("/api/v1/competitive/review/unverified", headers=rev_headers).status_code == 200

                # 3. Curriculum browsing
                assert c.get("/api/v1/standards").status_code == 200
                assert c.get(f"/api/v1/standards/{std_id}/subjects").status_code == 200
                assert c.get(f"/api/v1/subjects/{subj_id}/chapters").status_code == 200
                assert c.get(f"/api/v1/chapters/{chap_id}/topics").status_code == 200

                # 4. Adaptive practice + Learning-event recording + Mastery + Recommendations + LearningQuest
                prac = c.get(f"/api/v1/adaptive/practice/{student_id}?topic_id={topic_id}&count=1", headers=stu_headers)
                assert prac.status_code == 200
                q_id = prac.json()["questions"][0]["id"]

                sub = c.post(
                    "/api/v1/adaptive/practice/submit",
                    json={
                        "student_id": student_id,
                        "question_id": q_id,
                        "topic_id": topic_id,
                        "selected_answer": "WRONG_CHOICE",
                        "response_time_ms": 4500,
                    },
                    headers=stu_headers,
                )
                assert sub.status_code == 200

                ev = c.post(
                    "/api/v1/learning-events",
                    json={
                        "student_id": student_id,
                        "topic_id": topic_id,
                        "event_type": "LEARN",
                        "response_time_ms": 15000,
                    },
                    headers=stu_headers,
                )
                assert ev.status_code == 201

                assert c.get(f"/api/v1/adaptive/knowledge-profile/{student_id}", headers=stu_headers).status_code == 200
                assert c.get(f"/api/v1/adaptive/recommendations/{student_id}", headers=stu_headers).status_code == 200

                gam = c.get(f"/api/v1/adaptive/gamification/{student_id}", headers=stu_headers)
                assert gam.status_code == 200, gam.text

                # Verify learning_quests table is operational in Alembic DB
                qdb = MigSession()
                assert qdb.query(LearningQuest).filter(LearningQuest.student_id == student_id).count() >= 0
                qdb.close()

                # 5. Competitive assessment session creation & persistence (Class 11 student)
                assert c.post(
                    "/api/v1/auth/register",
                    json={"name": "C1R JEE Student", "email": "jee.c1r@edunavika.org", "password": stu_pw, "standard_id": std11_id},
                ).status_code == 201
                login_11 = c.post("/api/v1/auth/login", json={"email": "jee.c1r@edunavika.org", "password": stu_pw})
                assert login_11.status_code == 200
                h11 = {"Authorization": f"Bearer {login_11.json()['access_token']}"}
                sp11_db = MigSession()
                sp11 = sp11_db.query(StudentProfile).filter(StudentProfile.user_id == login_11.json()["user"]["id"]).first()
                sp11.standard_id = std11_id
                sp11_db.commit()
                stu11_id = sp11.id
                sp11_db.close()

                cbt = c.post(
                    "/api/v1/competitive/assessments/start",
                    json={"student_id": stu11_id, "exam_code": "JEE_MAIN", "mode": "PAPER_TEST", "paper_id": paper_id},
                    headers=h11,
                )
                assert cbt.status_code in (200, 201), cbt.text
                from backend.app.models import CompetitiveAssessmentSession
                cdb = MigSession()
                assert cdb.query(CompetitiveAssessmentSession).filter(CompetitiveAssessmentSession.student_id == stu11_id).count() == 1
                cdb.close()

                # 6. Logout & session revocation (for current cookie holder jee.c1r)
                logout_res = c.post(
                    "/api/v1/auth/logout",
                    headers={**h11, "X-CSRF-Token": login_11.cookies.get("edunavika_csrf")},
                )
                assert logout_res.status_code == 200
                assert c.get(f"/api/v1/adaptive/knowledge-profile/{stu11_id}", headers=h11).status_code == 401
        finally:
            app.dependency_overrides[get_db] = default_override
    finally:
        if eng is not None:
            eng.dispose()
        _cleanup_db(db_path)
