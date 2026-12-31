"""
Idempotent Development Database Initialization & Seeding Script (P0.1).

Seeds a dedicated, non-protected development/demo SQLite database with:
  - Academic standards 10, 11, and 12 (active rows for schema compatibility;
    ProductScopePolicy still enforces Std 11-12 Science at API boundaries).
  - Clearly tagged development-only test accounts using freshly generated
    credentials from `.env` / environment (never copied from runtime DB,
    never logged or printed).

Hard-refuses all protected databases and production environments.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.security import get_password_hash
from backend.app.models.core_models import StudentProfile, TeacherProfile, User, UserRole
from backend.app.models.curriculum_models import Standard

PROTECTED_DB_PATHS = frozenset(
    {
        "d:/edunavika/edunavika.db",
        "d:/edunavika/data/edunavika_runtime.db",
        "d:/edunavika/data/ce3b_staging.db",
    }
)

DEV_ACCOUNTS: tuple[tuple[str, str, UserRole, str], ...] = (
    ("dev.student@edunavika.local", "Dev Student (Std 11)", UserRole.STUDENT, "DEV_STUDENT_PASSWORD"),
    ("dev.teacher@edunavika.local", "Dev Teacher", UserRole.TEACHER, "DEV_TEACHER_PASSWORD"),
    ("dev.reviewer@edunavika.local", "Dev Reviewer", UserRole.REVIEWER, "DEV_REVIEWER_PASSWORD"),
    ("dev.admin@edunavika.local", "Dev Admin", UserRole.ADMIN, "DEV_ADMIN_PASSWORD"),
)


def assert_safe_dev_target(db_path: Path) -> None:
    env_val = os.getenv("ENV", "development").strip().lower()
    if env_val in {"production", "prod"}:
        raise PermissionError("Refusing to run dev DB seeding in production environment.")
    norm = str(db_path.resolve()).replace("\\", "/").lower()
    if norm in PROTECTED_DB_PATHS:
        raise PermissionError(f"Refusing to seed protected database: {db_path}")


def _load_dotenv_into_environ() -> None:
    env_file = Path(__file__).resolve().parents[2] / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        k, v = stripped.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def init_and_seed_dev_db(db_path: Path) -> dict[str, int]:
    assert_safe_dev_target(db_path)
    _load_dotenv_into_environ()
    if not db_path.exists():
        raise FileNotFoundError(
            f"Development database does not exist yet: {db_path}. Run Alembic upgrade head first."
        )

    engine = create_engine(
        f"sqlite:///{db_path.resolve().as_posix()}",
        connect_args={"check_same_thread": False},
    )
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    stats = {"standards_added": 0, "users_added": 0, "profiles_added": 0}

    try:
        with SessionLocal() as db:
            # 1. Idempotently seed Standards 10, 11, and 12
            std_by_grade: dict[int, Standard] = {}
            for grade, label in (
                (10, "Standard 10"),
                (11, "Standard 11"),
                (12, "Standard 12"),
            ):
                std = db.query(Standard).filter(Standard.grade_number == grade).first()
                if not std:
                    std = Standard(
                        id=str(uuid.uuid4()),
                        grade_number=grade,
                        name=label,
                        is_active=True,
                    )
                    db.add(std)
                    db.flush()
                    stats["standards_added"] += 1
                elif not std.is_active:
                    std.is_active = True
                std_by_grade[grade] = std

            # 2. Idempotently seed clearly tagged dev-only accounts (no real user data, no logs)
            for email, name, role, env_key in DEV_ACCOUNTS:
                user = db.query(User).filter(User.email == email).first()
                if not user:
                    pw = os.environ.get(env_key, "")
                    if len(pw) < 12:
                        raise RuntimeError(
                            f"Missing or weak password in environment variable {env_key} (min 12 chars). "
                            "Run: python -m backend.scripts.ensure_dev_env"
                        )
                    user = User(
                        id=str(uuid.uuid4()),
                        name=name,
                        email=email,
                        hashed_password=get_password_hash(pw),
                        role=role,
                        is_active=True,
                    )
                    db.add(user)
                    db.flush()
                    stats["users_added"] += 1

                if role == UserRole.STUDENT:
                    sp = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
                    if not sp:
                        db.add(
                            StudentProfile(
                                user_id=user.id,
                                standard_id=std_by_grade[11].id,
                                division="Science-Dev",
                            )
                        )
                        stats["profiles_added"] += 1
                elif role == UserRole.TEACHER:
                    tp = db.query(TeacherProfile).filter(TeacherProfile.user_id == user.id).first()
                    if not tp:
                        db.add(
                            TeacherProfile(
                                user_id=user.id,
                                employee_id="DEV-TEACH-001",
                            )
                        )
                        stats["profiles_added"] += 1

            db.commit()
    finally:
        engine.dispose()

    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Idempotently initialize and seed EduNavika dev DB.")
    parser.add_argument(
        "--db-path",
        required=True,
        help="Explicit path to development SQLite database (protected DBs refused).",
    )
    args = parser.parse_args(argv)
    stats = init_and_seed_dev_db(Path(args.db_path))
    print(
        f"[OK] Dev DB initialized: standards_added={stats['standards_added']}, "
        f"users_added={stats['users_added']}, profiles_added={stats['profiles_added']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
