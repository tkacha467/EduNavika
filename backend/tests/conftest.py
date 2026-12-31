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
from backend.app.core.db_guard import validate_test_dbapi_connection


@event.listens_for(Engine, "do_connect")
def guard_before_sqlite_file_create(dialect, conn_rec, cargs, cparams):
    """
    SYNC-04A: Intercept SQLite connections BEFORE sqlite3.connect() creates a
    0-byte stray file on disk for guarded/protected filenames like edunavika.db.
    """
    if getattr(dialect, "name", "") != "sqlite":
        return
    raw_target = cargs[0] if cargs else cparams.get("database", "")
    if not raw_target or raw_target == ":memory:":
        return
    norm = str(raw_target).strip()
    if norm.startswith("file:"):
        norm = norm[5:].split("?", 1)[0]
        if norm.startswith("///"):
            norm = norm[3:]
    resolved = os.path.realpath(norm).lower()
    base = os.path.basename(norm).lower()
    protected_names = {"edunavika.db", "edunavika_runtime.db", "ce3b_staging.db", "ce3b_staging_candidate.db"}
    if resolved == PERSISTENT_DB_PATH or base in protected_names:
        raise RuntimeError(
            f"DATABASE ISOLATION VIOLATION (pre-connect): blocked SQLite open targeting {raw_target!r}"
        )


@event.listens_for(Engine, "connect")
def guard_against_persistent_db(dbapi_connection, connection_record):
    """
    Prevents ANY database connection from touching the persistent development DB
    or non-allowlisted PostgreSQL / unsupported connections.
    """
    validate_test_dbapi_connection(dbapi_connection, PERSISTENT_DB_PATH)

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

    # 3. Standard (active scope: Standard 11)
    standard = Standard(
        grade_number=11,
        name="Standard 11",
        description="GSEB Higher Secondary Science Class 11",
    )
    db_session.add(standard)
    db_session.flush()

    student_profile.standard_id = standard.id

    # 4. Subject
    subject = Subject(
        standard_id=standard.id,
        name="Physics",
        code="PHY11",
        description="GSEB Standard 11 Physics",
    )
    db_session.add(subject)
    db_session.flush()

    # 5. Chapter
    chapter = Chapter(
        subject_id=subject.id,
        chapter_number=1,
        title="Physical World",
        source_reference="Std-11_Physics Part 1_English Medium.pdf",
    )
    db_session.add(chapter)
    db_session.flush()

    # 6. Topic
    topic = Topic(
        chapter_id=chapter.id,
        topic_order=1,
        title="Newton's Second Law",
        learning_objectives="Understand force, momentum, and Newton's second law of motion.",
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


@pytest.fixture
def active_science_curriculum_factory(db_session):
    """Centralized deterministic factory for active Std 11-12 Science + explicit retired Std 10 negative fixture."""
    import uuid
    from backend.app.domain.enums import ContentType, OptionKey, QuestionDifficulty, QuestionStatus
    from backend.app.models.curriculum_models import LearningContent
    from backend.app.models.assessment_models import MCQQuestion

    def _build(*, include_retired_std10: bool = False):
        std11 = db_session.query(Standard).filter(Standard.grade_number == 11).first()
        if not std11:
            std11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11", is_active=True)
            db_session.add(std11)
        std12 = db_session.query(Standard).filter(Standard.grade_number == 12).first()
        if not std12:
            std12 = Standard(id=str(uuid.uuid4()), grade_number=12, name="Standard 12", is_active=True)
            db_session.add(std12)
        db_session.flush()

        subjects = {}
        chapters = {}
        topics = {}
        specs = [
            (11, std11, "Physics", "PHY11-FAC", "Laws of Motion", "Newton's Second Law", "F = ma"),
            (11, std11, "Chemistry", "CHEM11-FAC", "Some Basic Concepts of Chemistry", "Mole Concept", "n = m / M"),
            (11, std11, "Mathematics", "MATH11-FAC", "Sets", "Subsets and Power Sets", "n(P(A)) = 2^n"),
            (11, std11, "Biology", "BIO11-FAC", "The Living World", "Taxonomic Categories", "Kingdom to Species"),
            (12, std12, "Physics", "PHY12-FAC", "Electric Charges and Fields", "Coulomb's Law", "F = k q1 q2 / r^2"),
            (12, std12, "Mathematics", "MATH12-FAC", "Matrices", "Matrix Multiplication", "(AB)_ij"),
        ]
        for grade, std_obj, sname, scode, ctitle, ttitle, obj in specs:
            subj = db_session.query(Subject).filter(Subject.standard_id == std_obj.id, Subject.name == sname).first()
            if not subj:
                subj = Subject(id=str(uuid.uuid4()), standard_id=std_obj.id, name=sname, code=scode, is_active=True)
                db_session.add(subj)
                db_session.flush()
            ch = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title=ctitle, source_reference=f"Std-{grade}_{sname}.pdf", is_active=True)
            db_session.add(ch)
            db_session.flush()
            tp = Topic(id=str(uuid.uuid4()), chapter_id=ch.id, topic_order=1, title=ttitle, learning_objectives=obj, is_active=True)
            db_session.add(tp)
            db_session.flush()
            lc = LearningContent(
                id=str(uuid.uuid4()),
                topic_id=tp.id,
                content_type=ContentType.DEFINITION,
                title=f"{ttitle} — Core Concept",
                content_text=f"Test-only grounded explanation for {ttitle}: {obj}.",
                source_document=f"Std-{grade}_{sname}_Test.pdf",
                source_page=1,
                chunk_identifier=f"test_{scode.lower()}_01",
                content_metadata={"academic_review": {"status": "HUMAN_APPROVED"}, "eligibility": {"student_learning": True}, "test_only": True},
            )
            mcq = MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=tp.id,
                question_text=f"[{sname} {grade}] Conceptual check for {ttitle}:",
                option_a="Correct relation",
                option_b="Inverse relation",
                option_c="Zero value",
                option_d="Undefined",
                correct_option=OptionKey.A,
                explanation=f"Verified test explanation for {ttitle}.",
                difficulty=QuestionDifficulty.MEDIUM,
                status=QuestionStatus.APPROVED,
            )
            db_session.add_all([lc, mcq])
            subjects[(grade, sname)] = subj
            chapters[(grade, sname)] = ch
            topics[(grade, sname)] = tp

        retired = None
        if include_retired_std10:
            std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Standard 10", is_active=False)
            db_session.add(std10)
            db_session.flush()
            s10 = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science", code="SCI10-RET", is_active=False)
            db_session.add(s10)
            db_session.flush()
            c10 = Chapter(id=str(uuid.uuid4()), subject_id=s10.id, chapter_number=1, title="Retired Ch", is_active=False)
            db_session.add(c10)
            db_session.flush()
            t10 = Topic(id=str(uuid.uuid4()), chapter_id=c10.id, topic_order=1, title="Retired Topic", is_active=False)
            db_session.add(t10)
            retired = {"standard": std10, "subject": s10, "chapter": c10, "topic": t10}

        db_session.commit()
        return {"std11": std11, "std12": std12, "subjects": subjects, "chapters": chapters, "topics": topics, "retired": retired}

    return _build
