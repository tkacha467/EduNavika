"""
EI-6C Playwright Full Adaptive Practice Lifecycle E2E (disposable TEST_ONLY DB):
selection -> submission -> recorded LearningEvent -> updated LearningProfile -> next selection.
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
SCREENSHOT_DIR = REPO_ROOT / "data" / "processed" / "reports" / "ei6c_e2e_screenshots"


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
        db_path = Path(tmpdir) / "ei6c_e2e.db"
        db_url = f"sqlite:///{db_path.as_posix()}"
        os.environ["DATABASE_URL"] = db_url
        command.upgrade(Config(str(REPO_ROOT / "backend" / "alembic.ini")), "head")

        from backend.app.core.security import get_password_hash
        from backend.app.domain.enums import (
            ContentType,
            OptionKey,
            QuestionDifficulty,
            QuestionStatus,
            UserRole,
        )
        from backend.app.models.assessment_models import MCQQuestion
        from backend.app.models.core_models import StudentProfile, User
        from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic

        eng = create_engine(db_url, connect_args={"check_same_thread": False})
        Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
        pw = "TestPass123!"
        stu_email = f"ei6c_{uuid.uuid4().hex[:5]}@example.com"

        with Sess() as db:
            std11 = Standard(grade_number=11, name="Std 11 EI6C", is_active=True)
            db.add(std11)
            db.flush()
            phy = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
            db.add(phy)
            db.flush()
            ch = Chapter(subject_id=phy.id, chapter_number=2, title="Motion in a Straight Line", is_active=True)
            db.add(ch)
            db.flush()
            topic = Topic(chapter_id=ch.id, topic_order=1, title="Kinematic Equations", is_active=True)
            db.add(topic)
            db.flush()
            db.add(LearningContent(id=str(uuid.uuid4()), topic_id=topic.id, content_type=ContentType.TEXT, title="Kin", content_text="v = u + at"))
            db.add(
                MCQQuestion(
                    id=str(uuid.uuid4()), topic_id=topic.id,
                    question_text="With u=0, a=2 m/s², t=3 s, what is final velocity v?",
                    option_a="6 m/s", option_b="4 m/s", option_c="8 m/s", option_d="12 m/s",
                    correct_option=OptionKey.A, explanation="Using v = u + at = 6 m/s.",
                    difficulty=QuestionDifficulty.EASY, status=QuestionStatus.APPROVED,
                    language="en", formal_assessment_eligible=True,
                )
            )
            u = User(id=str(uuid.uuid4()), name="Student EI6C", email=stu_email, hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
            db.add(u)
            db.flush()
            db.add(StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=std11.id, preferred_language="en"))
            db.commit()
        eng.dispose()

        env = os.environ.copy()
        env["DATABASE_URL"] = db_url
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "ei6c_e2e_secret_key_for_local_validation_only_32chars"
        env["ALLOW_DEMO_MODE"] = "false"
        env["EDUNAVIKA_DISABLE_RATE_LIMIT"] = "true"
        env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"

        backend_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(backend_port)],
            cwd=str(REPO_ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        frontend_proc = subprocess.Popen(
            ["cmd", "/c", "npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", str(frontend_port), "--strictPort"],
            cwd=str(REPO_ROOT / "frontend"), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

        try:
            _wait_http(f"http://127.0.0.1:{backend_port}/health")
            _wait_http(f"http://127.0.0.1:{frontend_port}/")

            with sync_playwright() as p:
                try:
                    browser = p.chromium.launch(headless=True)
                except Exception:
                    browser = p.chromium.launch(channel="chrome", headless=True)
                page = browser.new_page(viewport={"width": 1366, "height": 950})
                page.on("console", lambda m: print("CONSOLE:", m.type, m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: print("PAGEERROR:", e))
                page.on("response", lambda r: print("RESP:", r.status, r.url) if "/adaptive-mcq" in r.url or r.status >= 400 else None)
                page.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                page.wait_for_selector("#loginEmail", timeout=12000)
                page.fill("#loginEmail", stu_email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                page.wait_for_selector("#btnAppLogout", timeout=12000)

                page.goto(f"http://127.0.0.1:{frontend_port}/#/student/dashboard", wait_until="networkidle")
                page.wait_for_selector('[data-testid="lp-topic-card"]', timeout=15000)
                page.wait_for_selector("#btnFetchAdaptiveMcq", timeout=15000)
                page.wait_for_timeout(400)
                page.click("#btnFetchAdaptiveMcq")
                try:
                    page.wait_for_selector('[data-testid="adaptive-question-text"]', timeout=8000)
                except Exception:
                    print("ADAPTIVE CARD TEXT:", page.locator("#ei6cAdaptivePracticeCard").inner_text())
                    raise
                assert "FOUNDATIONAL" in page.locator('[data-testid="adaptive-target-diff"]').inner_text()

                page.click('button[data-adaptive-opt="A"]')
                page.wait_for_selector('[data-testid="adaptive-feedback"]', timeout=15000)
                assert "Correct!" in page.locator('[data-testid="adaptive-feedback"]').inner_text()
                page.wait_for_function(
                    "() => document.querySelector('[data-testid=\"lp-topic-card\"]')?.textContent?.includes('100.0%')",
                    timeout=10000,
                )
                page.screenshot(path=str(SCREENSHOT_DIR / "ei6c_adaptive_feedback_and_profile.png"), full_page=True)

                # Request next adaptive selection after submission
                page.click("#btnFetchAdaptiveMcq")
                page.wait_for_selector('[data-testid="adaptive-question-text"]', timeout=15000)
                browser.close()
                print("EI-6C PLAYWRIGHT ADAPTIVE LIFECYCLE E2E: PASS")
        finally:
            frontend_proc.terminate()
            backend_proc.terminate()
            try:
                frontend_proc.wait(timeout=5)
                backend_proc.wait(timeout=5)
            except Exception:
                frontend_proc.kill()
                backend_proc.kill()


if __name__ == "__main__":
    main()
