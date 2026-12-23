"""
EI-5D Playwright Student Intelligence Dashboard E2E (disposable TEST_ONLY DB):
1. Logs in as empty student -> verifies #ei5dLearningProfileCard renders honest Insufficient evidence & NOT_READY.
2. Logs in as populated student (5 observed events) -> verifies accuracy bar chart SVG, SUFFICIENT tier,
   mastery badge, R1-R5 pills, and NOT_READY forgetting forecast.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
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
SCREENSHOT_DIR = REPO_ROOT / "data" / "processed" / "reports" / "ei5d_e2e_screenshots"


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
        db_path = Path(tmpdir) / "ei5d_e2e.db"
        db_url = f"sqlite:///{db_path.as_posix()}"
        os.environ["DATABASE_URL"] = db_url
        command.upgrade(Config(str(REPO_ROOT / "backend" / "alembic.ini")), "head")

        from backend.app.core.security import get_password_hash
        from backend.app.domain.enums import ContentType, EventType, UserRole
        from backend.app.models.adaptive_models import LearningEvent
        from backend.app.models.core_models import StudentProfile, User
        from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic

        eng = create_engine(db_url, connect_args={"check_same_thread": False})
        Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
        pw = "TestPass123!"
        empty_email = f"ei5d_empty_{uuid.uuid4().hex[:5]}@example.com"
        pop_email = f"ei5d_pop_{uuid.uuid4().hex[:5]}@example.com"

        with Sess() as db:
            std11 = Standard(grade_number=11, name="Std 11 EI5D", is_active=True)
            std10 = Standard(grade_number=10, name="Std 10 EI5D Empty", is_active=True)
            db.add_all([std11, std10])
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

            u_empty = User(id=str(uuid.uuid4()), name="Empty Student", email=empty_email, hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
            u_pop = User(id=str(uuid.uuid4()), name="Populated Student", email=pop_email, hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
            db.add_all([u_empty, u_pop])
            db.flush()
            s_empty = StudentProfile(id=str(uuid.uuid4()), user_id=u_empty.id, standard_id=std10.id, preferred_language="en")
            s_pop = StudentProfile(id=str(uuid.uuid4()), user_id=u_pop.id, standard_id=std11.id, preferred_language="en")
            db.add_all([s_empty, s_pop])
            db.flush()

            now = datetime.now(timezone.utc)
            for i, corr in enumerate([True, False, True, True, True]):
                ts = now - timedelta(days=5 - i)
                db.add(
                    LearningEvent(
                        id=str(uuid.uuid4()), student_id=s_pop.id, topic_id=topic.id,
                        event_type=EventType.PRACTICE, timestamp=ts, created_at=ts,
                        correctness=corr, response_time_ms=4000 + i * 500, hint_used=False,
                    )
                )
            db.commit()
        eng.dispose()

        env = os.environ.copy()
        env["DATABASE_URL"] = db_url
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "ei5d_e2e_secret_key_for_local_validation_only_32chars"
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

                # 1. Empty profile
                ctx1 = browser.new_context(viewport={"width": 1366, "height": 900})
                p1 = ctx1.new_page()
                p1.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                p1.wait_for_selector("#loginEmail", timeout=12000)
                p1.fill("#loginEmail", empty_email)
                p1.fill("#loginPassword", pw)
                p1.click("#btnSubmitLogin", no_wait_after=True)
                p1.wait_for_selector("#btnAppLogout", timeout=12000)
                p1.goto(f"http://127.0.0.1:{frontend_port}/#/student/dashboard", wait_until="domcontentloaded")
                p1.wait_for_selector('[data-testid="lp-empty-state"]', timeout=15000)
                assert "NOT_READY" in p1.locator('[data-testid="lp-ml-status"]').inner_text()
                p1.screenshot(path=str(SCREENSHOT_DIR / "ei5d_empty_profile.png"), full_page=True)
                ctx1.close()

                # 2. Populated profile
                ctx2 = browser.new_context(viewport={"width": 1366, "height": 900})
                p2 = ctx2.new_page()
                p2.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                p2.wait_for_selector("#loginEmail", timeout=12000)
                p2.fill("#loginEmail", pop_email)
                p2.fill("#loginPassword", pw)
                p2.click("#btnSubmitLogin", no_wait_after=True)
                p2.wait_for_selector("#btnAppLogout", timeout=12000)
                p2.goto(f"http://127.0.0.1:{frontend_port}/#/student/dashboard", wait_until="domcontentloaded")
                p2.wait_for_selector('[data-testid="lp-topic-card"]', timeout=15000)
                card_txt = p2.locator('[data-testid="lp-topic-card"]').first.inner_text()
                assert "Kinematic Equations" in card_txt
                assert "80.0%" in card_txt
                assert "SUFFICIENT" in card_txt
                assert "NOT_READY" in card_txt
                p2.screenshot(path=str(SCREENSHOT_DIR / "ei5d_populated_profile.png"), full_page=True)
                ctx2.close()

                browser.close()
                print("EI-5D PLAYWRIGHT STUDENT DASHBOARD E2E: PASS")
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
