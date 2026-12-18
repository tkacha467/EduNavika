"""
Sprint 9D Playwright E2E: Competitive CBT Experience & Analytics.
Runs on isolated ports 8001/3000 with TEST_ONLY fixtures.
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
SCREENSHOT_DIR = REPO_ROOT / "data" / "processed" / "reports" / "sprint9d_e2e_screenshots"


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
        db_path = Path(tmpdir) / "sprint9d_e2e.db"
        db_url = f"sqlite:///{db_path.as_posix()}"
        os.environ["DATABASE_URL"] = db_url

        cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
        command.upgrade(cfg, "head")

        from backend.app.core.security import get_password_hash
        from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus, UserRole
        from backend.app.models.assessment_models import MCQQuestion
        from backend.app.models.core_models import StudentProfile, User
        from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic

        eng = create_engine(db_url, connect_args={"check_same_thread": False})
        Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
        pw = "TestPass123!"
        stu_email = f"stu9d_{uuid.uuid4().hex[:5]}@example.com"

        with Sess() as db:
            std = Standard(grade_number=11, name="Std 11 9D", is_active=True)
            db.add(std)
            db.flush()
            subj = Subject(standard_id=std.id, name="Physics", code="PHY-9D", is_active=True)
            db.add(subj)
            db.flush()
            ch = Chapter(subject_id=subj.id, chapter_number=1, title="Kinematics", is_active=True)
            db.add(ch)
            db.flush()
            top = Topic(chapter_id=ch.id, topic_order=1, title="Motion in 1D", is_active=True)
            db.add(top)
            db.flush()

            stu = User(id=str(uuid.uuid4()), name="Student 9D", email=stu_email, hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
            rev = User(id=str(uuid.uuid4()), name="Rev 9D", email=f"rev9d_{uuid.uuid4().hex[:5]}@example.com", hashed_password=get_password_hash(pw), role=UserRole.REVIEWER, is_active=True)
            db.add_all([stu, rev])
            db.flush()
            db.add(StudentProfile(id=str(uuid.uuid4()), user_id=stu.id, standard_id=std.id, preferred_language="en"))
            for i in range(5):
                db.add(
                    MCQQuestion(
                        id=str(uuid.uuid4()),
                        topic_id=top.id,
                        question_text=f"9D CBT Q{i+1}: Uniform acceleration equation v = u + at?",
                        option_a="Correct relation",
                        option_b="Incorrect v = u - a/t",
                        option_c="Incorrect v = a*t^2",
                        option_d="Incorrect v = u/t",
                        correct_option=OptionKey.A,
                        explanation="First equation of motion.",
                        difficulty=QuestionDifficulty.EASY,
                        status=QuestionStatus.APPROVED,
                        language="en",
                        formal_assessment_eligible=True,
                        reviewer_id=rev.id,
                    )
                )
            db.commit()
        eng.dispose()

        env = os.environ.copy()
        env["DATABASE_URL"] = db_url
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "sprint9d_e2e_secret_key_for_local_validation_only_32chars"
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

                page.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                page.wait_for_selector("#loginEmail", timeout=12000)
                page.fill("#loginEmail", stu_email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                page.wait_for_selector("#btnAppLogout", timeout=12000)

                page.goto(f"http://127.0.0.1:{frontend_port}/#/student/exams", wait_until="domcontentloaded")
                page.wait_for_selector("#btnStartChapterExam", timeout=12000)
                page.click("#btnStartChapterExam", no_wait_after=True)
                page.wait_for_selector("#examCbtCountdown", timeout=12000)
                page.wait_for_selector("#btnExamMarkReview", timeout=10000)
                page.click('input[data-exam-option="true"][value="A"]', no_wait_after=True)
                page.click("#btnExamMarkReview", no_wait_after=True)
                page.screenshot(path=str(SCREENSHOT_DIR / "01_cbt_active_9d.png"), full_page=True)

                page.click("#btnOpenSubmitConfirm", no_wait_after=True)
                page.wait_for_selector("#btnConfirmFinalSubmit", timeout=10000)
                page.click("#btnConfirmFinalSubmit", no_wait_after=True)
                page.wait_for_selector("#examResultsContainer", timeout=12000)
                page.wait_for_selector("text=Negative Marking Impact", timeout=10000)
                page.screenshot(path=str(SCREENSHOT_DIR / "02_cbt_results_9d.png"), full_page=True)

                browser.close()
                print("SPRINT 9D PLAYWRIGHT CBT E2E: PASS")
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
