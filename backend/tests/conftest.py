import os
import tempfile
import atexit
import sqlite3
import hashlib
import pytest
from sqlalchemy import create_engine, event, Engine, text
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

# ---------------------------------------------------------------------------
# 1. Early Environment Injection & Disposable Database Lifecycle
# ---------------------------------------------------------------------------
_TEST_DB_FILE = tempfile.NamedTemporaryFile(suffix=".db", prefix="edunavika_test_", delete=False)
TEST_DB_PATH = os.path.realpath(_TEST_DB_FILE.name)
_TEST_DB_FILE.close()
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_PATH}"

# Force test database URL and ephemeral test SECRET_KEY before application modules load
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["ENV"] = "testing"
if not os.environ.get("SECRET_KEY"):
    import secrets
    os.environ["SECRET_KEY"] = secrets.token_hex(32)

# Target persistent DB path to guard (canonical realpath)
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_LOCAL_PERSISTENT_DB = os.path.join(_REPO_ROOT, "edunavika.db")
if os.path.exists(_LOCAL_PERSISTENT_DB):
    PERSISTENT_DB_PATH = os.path.realpath(_LOCAL_PERSISTENT_DB).lower()
else:
    PERSISTENT_DB_PATH = os.path.realpath(r"D:\EduNavika\edunavika.db").lower()

# ---------------------------------------------------------------------------
# 2. Hard Persistent Database Access Blocker Guard
# ---------------------------------------------------------------------------
@event.listens_for(Engine, "connect")
def guard_against_persistent_db(dbapi_connection, connection_record):
    """
    Prevents ANY database connection from touching the persistent development DB.
    Inspects PRAGMA database_list on every newly opened connection and raises
    RuntimeError immediately if the path points to edunavika.db.
    """
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA database_list")
    for row in cursor.fetchall():
        db_file = row[2]
        if db_file:
            real_file = os.path.realpath(db_file).lower()
            if real_file == PERSISTENT_DB_PATH or (real_file.endswith("edunavika.db") and "test" not in real_file):
                cursor.close()
                raise RuntimeError(
                    f"DATABASE ISOLATION VIOLATION: Test process attempted to open connection "
                    f"to persistent development database: {db_file}"
                )
    cursor.close()

# ---------------------------------------------------------------------------
# 3. Test Engine & Session Creation
# ---------------------------------------------------------------------------
test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    future=True
)

@event.listens_for(test_engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.close()

@event.listens_for(test_engine, "checkout")
def set_sqlite_pragma_on_checkout(dbapi_connection, connection_record, connection_proxy):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)

# ---------------------------------------------------------------------------
# 4. Central Rebinding of Application Database Symbols
# ---------------------------------------------------------------------------
import backend.app.models  # Ensure all SQLAlchemy models are registered with Base.metadata
from backend.app.core.database import Base, get_db
import backend.app.core.database as app_db
import backend.app.core.config as app_config
import backend.app.main as app_main
from backend.app.main import app
from backend.app.models import User, StudentProfile, TeacherProfile, UserRole
from backend.app.models import Standard, Subject, Chapter, Topic

# Redirect core database symbols so direct imports resolve to isolated test DB
app_config.settings.DATABASE_URL = TEST_DATABASE_URL
if not app_config.settings.SECRET_KEY:
    app_config.settings.SECRET_KEY = os.environ["SECRET_KEY"]
app_db.engine = test_engine
app_db.SessionLocal = TestingSessionLocal
app_main.engine = test_engine
app_main.SessionLocal = TestingSessionLocal

# Also ensure default FastAPI dependency override
def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

# ---------------------------------------------------------------------------
# 5. Global Cleanup Hook for Disposable Database File
# ---------------------------------------------------------------------------
def _cleanup_test_db():
    try:
        test_engine.dispose()
    except Exception:
        pass
    for path in [TEST_DB_PATH, f"{TEST_DB_PATH}-wal", f"{TEST_DB_PATH}-shm"]:
        if os.path.exists(path):
            try:
                os.unlink(path)
            except Exception:
                pass

atexit.register(_cleanup_test_db)

# ---------------------------------------------------------------------------
# 6. Persistent Database Invariant Monitor Fixture
# ---------------------------------------------------------------------------
def _get_persistent_db_state():
    """Inspects persistent development DB via raw read-only connection without mutating."""
    if not os.path.exists(PERSISTENT_DB_PATH):
        return None
    with open(PERSISTENT_DB_PATH, "rb") as f:
        file_bytes = f.read()
    sha256 = hashlib.sha256(file_bytes).hexdigest()
    size = len(file_bytes)

    conn = sqlite3.connect(f"file:{PERSISTENT_DB_PATH}?mode=ro", uri=True)
    c = conn.cursor()
    c.execute("PRAGMA integrity_check")
    integrity = c.fetchall()
    c.execute("PRAGMA foreign_key_check")
    fk_check = c.fetchall()
    try:
        c.execute("SELECT version_num FROM alembic_version")
        rev = [r[0] for r in c.fetchall()]
    except Exception:
        rev = []
    c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    tables = [r[0] for r in c.fetchall()]
    counts = {}
    for t in tables:
        c.execute(f'SELECT count(*) FROM "{t}"')
        counts[t] = c.fetchone()[0]
    conn.close()
    return {
        "sha256": sha256,
        "size": size,
        "integrity": integrity,
        "foreign_keys": fk_check,
        "alembic_version": rev,
        "row_counts": counts,
    }


@pytest.fixture(scope="session", autouse=True)
def persistent_database_guard_session():
    """Session-scoped fixture verifying D:\\EduNavika\\edunavika.db is never mutated by test suite."""
    baseline = _get_persistent_db_state()
    yield
    post = _get_persistent_db_state()
    if baseline and post:
        assert baseline["sha256"] == post["sha256"], (
            f"Persistent database SHA-256 changed during tests!\n"
            f"Before: {baseline['sha256']}\nAfter:  {post['sha256']}"
        )
        assert baseline["row_counts"] == post["row_counts"], (
            f"Persistent database row counts changed during tests!\n"
            f"Diff: {set(post['row_counts'].items()) - set(baseline['row_counts'].items())}"
        )


# ---------------------------------------------------------------------------
# 7. Pre-test Schema Ensure Fixture
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def ensure_db_schema():
    """Ensure all tables exist in test database prior to each test."""
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="session")
def isolated_db_info():
    """Provides test and persistent DB paths and inspection utilities to isolation tests."""
    return {
        "test_engine": test_engine,
        "test_db_path": TEST_DB_PATH,
        "persistent_db_path": PERSISTENT_DB_PATH,
        "initial_persistent_state": _get_persistent_db_state(),
        "get_persistent_db_state": _get_persistent_db_state,
        "TestingSessionLocal": TestingSessionLocal,
    }


def _clean_test_tables():
    with test_engine.connect() as conn:
        conn = conn.execution_options(isolation_level="AUTOCOMMIT")
        conn.exec_driver_sql("PRAGMA foreign_keys = OFF;")
        for table in reversed(Base.metadata.sorted_tables):
            try:
                conn.execute(table.delete())
            except Exception:
                pass
        conn.exec_driver_sql("PRAGMA foreign_keys = ON;")


@pytest.fixture(autouse=True)
def reset_active_questions():
    """Reset in-memory active question state between tests to ensure test isolation."""
    try:
        from backend.app.services.adaptive_practice import AdaptivePracticeService, adaptive_practice_service
        AdaptivePracticeService._ACTIVE_QUESTIONS.clear()
        adaptive_practice_service._ACTIVE_QUESTIONS.clear()
    except Exception:
        pass
    yield
    try:
        from backend.app.services.adaptive_practice import AdaptivePracticeService, adaptive_practice_service
        AdaptivePracticeService._ACTIVE_QUESTIONS.clear()
        adaptive_practice_service._ACTIVE_QUESTIONS.clear()
    except Exception:
        pass


@pytest.fixture(scope="function")
def db_session():
    """Provides a clean database schema and session per test."""
    _clean_test_tables()
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        _clean_test_tables()


@pytest.fixture(scope="function")
def client(db_session):
    """FastAPI TestClient with overridden get_db dependency."""
    def _override():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides[get_db] = override_get_db


@pytest.fixture
def seed_data(db_session):
    """Common fixture providing pre-seeded hierarchy: Teacher, Student, Standard 10, Subject, Chapter, Topic."""
    # 1. Teacher User & Profile
    teacher_user = User(
        name="Prof. Sharma",
        email="sharma@edunavika.org",
        hashed_password="hashed_pw_test",
        role=UserRole.TEACHER,
        is_active=True,
    )
    db_session.add(teacher_user)
    db_session.flush()

    teacher_profile = TeacherProfile(
        user_id=teacher_user.id,
        employee_id="T-1001",
    )
    db_session.add(teacher_profile)

    # 2. Student User & Profile
    student_user = User(
        name="Aarav Patel",
        email="aarav@edunavika.org",
        hashed_password="hashed_pw_test",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(student_user)
    db_session.flush()

    student_profile = StudentProfile(
        user_id=student_user.id,
        division="A",
        enrollment_number="ST-2026-09",
    )
    db_session.add(student_profile)

    # 3. Standard
    standard = Standard(
        grade_number=10,
        name="Standard 10",
        description="GSEB Secondary Certificate Class 10",
    )
    db_session.add(standard)
    db_session.flush()

    student_profile.standard_id = standard.id

    # 4. Subject
    subject = Subject(
        standard_id=standard.id,
        name="Science",
        code="SCI-10",
        description="GSEB Standard 10 Science",
    )
    db_session.add(subject)
    db_session.flush()

    # 5. Chapter
    chapter = Chapter(
        subject_id=subject.id,
        chapter_number=1,
        title="Chemical Reactions and Equations",
        source_reference="Std-10_Science_English Medium.pdf",
    )
    db_session.add(chapter)
    db_session.flush()

    # 6. Topic
    topic = Topic(
        chapter_id=chapter.id,
        topic_order=1,
        title="Types of Chemical Reactions",
        learning_objectives="Identify combination, decomposition, displacement, and double displacement reactions.",
    )
    db_session.add(topic)
    db_session.commit()

    return {
        "teacher_user": teacher_user,
        "teacher_profile": teacher_profile,
        "student_user": student_user,
        "student_profile": student_profile,
        "standard": standard,
        "subject": subject,
        "chapter": chapter,
        "topic": topic,
    }


def create_session_headers(db_session, user: User) -> dict[str, str]:
    """Create a real AuthSession row and return session-bound Bearer auth headers for `user`."""
    import uuid
    from datetime import datetime, timedelta, timezone
    from backend.app.models.auth_models import AuthSession
    from backend.app.core.security import create_access_token

    now = datetime.now(timezone.utc)
    sess = AuthSession(
        id=str(uuid.uuid4()),
        user_id=user.id,
        token_digest=hashlib.sha256(f"{user.id}-{uuid.uuid4()}".encode("utf-8")).hexdigest(),
        family_id=str(uuid.uuid4()),
        expires_at=now + timedelta(days=7),
    )
    db_session.add(sess)
    db_session.commit()
    token = create_access_token(
        subject=user.id,
        session_id=sess.id,
        token_version=getattr(user, "token_version", 1) or 1,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def auth_headers_for():
    """Factory fixture returning session-bound Bearer headers for (db, user)."""
    def _make(db, user: User) -> dict[str, str]:
        return create_session_headers(db, user)
    return _make


@pytest.fixture
def student_auth_headers(db_session, seed_data):
    """Session-bound Bearer headers for the seeded synthetic student user."""
    return create_session_headers(db_session, seed_data["student_user"])


@pytest.fixture
def teacher_auth_headers(db_session, seed_data):
    """Session-bound Bearer headers for the seeded synthetic teacher user."""
    return create_session_headers(db_session, seed_data["teacher_user"])
