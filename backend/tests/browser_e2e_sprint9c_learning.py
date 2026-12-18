"""
Sprint 9C Playwright E2E: Reviewer Inspection & Student Interactive Learning Workspace.
Runs on isolated ports 8001/3000 against a disposable migrated database.
"""

from __future__ import annotations

import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid

from alembic import command
from alembic.config import Config
from playwright.sync_api import sync_playwright
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]
SCREENSHOT_DIR = REPO_ROOT / "data" / "processed" / "reports" / "sprint9c_e2e_screenshots"


def _free_port(preferred: int) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_http(url: str, timeout: float = 25.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status < 500:
                    return
        except Exception:
            time.sleep(0.3)
    raise RuntimeError(f"Server did not become ready at {url}")


def main() -> None:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    backend_port = _free_port(8001)
    frontend_port = _free_port(3000)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = Path(tmpdir) / "sprint9c_e2e.db"
        db_url = f"sqlite:///{db_path.as_posix()}"
        os.environ["DATABASE_URL"] = db_url

        cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
        command.upgrade(cfg, "head")

        from backend.app.core.security import get_password_hash
        from backend.app.domain.enums import ContentType, OptionKey, QuestionDifficulty, QuestionStatus, UserRole
        from backend.app.models.assessment_models import MCQQuestion
        from backend.app.models.core_models import StudentProfile, User
        from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic

        eng = create_engine(db_url, connect_args={"check_same_thread": False})
        Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
        pw = "TestPass123!"
        rev_email = f"rev9c_{uuid.uuid4().hex[:5]}@example.com"
        stu_email = f"stu9c_{uuid.uuid4().hex[:5]}@example.com"

        with Sess() as db:
            std = Standard(grade_number=10, name="Std 10 9C", is_active=True)
            db.add(std)
            db.flush()
            subj = Subject(standard_id=std.id, name="Science", code="SCI-9C", is_active=True)
            db.add(subj)
            db.flush()
            ch = Chapter(subject_id=subj.id, chapter_number=2, title="Acids, Bases and Salts", is_active=True)
            db.add(ch)
            db.flush()
            top = Topic(chapter_id=ch.id, topic_order=1, title="pH Scale", is_active=True)
            db.add(top)
            db.flush()

            rev = User(id=str(uuid.uuid4()), name="Reviewer 9C", email=rev_email, hashed_password=get_password_hash(pw), role=UserRole.REVIEWER, is_active=True)
            stu = User(id=str(uuid.uuid4()), name="Student 9C", email=stu_email, hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
            db.add_all([rev, stu])
            db.flush()
            db.add(StudentProfile(id=str(uuid.uuid4()), user_id=stu.id, standard_id=std.id, preferred_language="en"))
            db.add(
                LearningContent(
                    id=str(uuid.uuid4()),
                    topic_id=top.id,
                    content_type=ContentType.TEXT,
                    title="pH Scale and H+ Concentration",
                    content_text="pH = -log10[H3O+]. Neutral water has pH 7 at 298 K.",
                    content_metadata={
                        "academic_review": {
                            "status": "HUMAN_APPROVED",
                            "purpose_eligibility": {"student_learning": True},
                        }
                    },
                )
            )
            db.add(
                MCQQuestion(
                    id=str(uuid.uuid4()),
                    topic_id=top.id,
                    question_text="9C Reviewer Queue Check: What is neutral pH at 298 K?",
                    option_a="7",
                    option_b="2",
                    option_c="11",
                    option_d="14",
                    correct_option=OptionKey.A,
                    explanation="Pure water has pH 7.",
                    difficulty=QuestionDifficulty.EASY,
                    status=QuestionStatus.DRAFT,
                    language="en",
                    generation_version="ch2-pilot-v1:R1_DIAGNOSTIC:01",
                )
            )
            db.commit()
        eng.dispose()

        env = os.environ.copy()
        env["DATABASE_URL"] = db_url
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "sprint9c_e2e_secret_key_for_local_validation_only_32chars"
        env["ALLOW_DEMO_MODE"] = "false"
        env["EDUNAVIKA_DISABLE_RATE_LIMIT"] = "true"
        env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"

        backend_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(backend_port)],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        frontend_proc = subprocess.Popen(
            ["npm.cmd", "--prefix", str(REPO_ROOT / "frontend"), "run", "dev", "--", "--port", str(frontend_port), "--strictPort"],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        try:
            _wait_http(f"http://127.0.0.1:{backend_port}/health")
            _wait_http(f"http://127.0.0.1:{frontend_port}/")

            with sync_playwright() as p:
                try:
                    browser = p.chromium.launch(headless=True)
                except Exception:
                    browser = p.chromium.launch(channel="chrome", headless=True)
                page = browser.new_page(viewport={"width": 1280, "height": 800})

                # 1. Reviewer logs in -> inspects #/teacher/review
                page.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                page.wait_for_selector("#loginEmail", timeout=12000)
                page.fill("#loginEmail", rev_email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                page.wait_for_selector("#btnAppLogout", timeout=12000)
                page.goto(f"http://127.0.0.1:{frontend_port}/#/teacher/review", wait_until="domcontentloaded")
                page.wait_for_selector("text=9C Reviewer Queue Check", timeout=12000)
                page.wait_for_selector("text=Explanation:", timeout=10000)
                page.screenshot(path=str(SCREENSHOT_DIR / "01_reviewer_9c.png"), full_page=True)

                # 2. Student logs in -> #/student/learning -> Interactive Concept Learning Workspace
                page.click("#btnAppLogout", no_wait_after=True)
                page.wait_for_selector("#loginEmail", timeout=10000)
                page.fill("#loginEmail", stu_email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                page.wait_for_selector("#btnAppLogout", timeout=12000)
                page.goto(f"http://127.0.0.1:{frontend_port}/#/student/learning", wait_until="domcontentloaded")
                page.wait_for_selector("#interactive-learning-workspace", timeout=12000)
                page.wait_for_selector("text=Open Concept Lab Simulation", timeout=10000)
                page.screenshot(path=str(SCREENSHOT_DIR / "02_student_learning_9c.png"), full_page=True)

                browser.close()
                print("SPRINT 9C PLAYWRIGHT LEARNING & REVIEWER E2E: PASS")
        finally:
            backend_proc.terminate()
            frontend_proc.terminate()
            try:
                backend_proc.wait(timeout=5)
            except Exception:
                backend_proc.kill()
            try:
                frontend_proc.wait(timeout=5)
            except Exception:
                frontend_proc.kill()


if __name__ == "__main__":
    main()
