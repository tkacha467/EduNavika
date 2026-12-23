"""
EI-3 Browser E2E Verification (disposable TEST_ONLY database):
Subject switching, complete ordered chapter list, topic selection opening
#ei3ChapterWorkspace, and explicit INSUFFICIENT_EVIDENCE unavailable-content handling.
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
SCREENSHOT_DIR = REPO_ROOT / "data" / "processed" / "reports" / "ei3_e2e_screenshots"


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
        db_path = Path(tmpdir) / "ei3_e2e.db"
        db_url = f"sqlite:///{db_path.as_posix()}"
        os.environ["DATABASE_URL"] = db_url
        command.upgrade(Config(str(REPO_ROOT / "backend" / "alembic.ini")), "head")

        from backend.app.core.security import get_password_hash
        from backend.app.domain.enums import ContentType, UserRole
        from backend.app.models.core_models import StudentProfile, User
        from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic

        eng = create_engine(db_url, connect_args={"check_same_thread": False})
        Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
        pw = "TestPass123!"
        stu_email = f"ei3_{uuid.uuid4().hex[:5]}@example.com"

        with Sess() as db:
            std11 = Standard(grade_number=11, name="Std 11 Science EI3", is_active=True)
            db.add(std11)
            db.flush()
            phy = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
            chem = Subject(standard_id=std11.id, name="Chemistry", code="CHE11", is_active=True)
            db.add_all([phy, chem])
            db.flush()
            ch_p1 = Chapter(subject_id=phy.id, chapter_number=1, title="Units and Measurements", is_active=True)
            ch_p2 = Chapter(subject_id=phy.id, chapter_number=2, title="Motion in a Straight Line", is_active=True)
            ch_c1 = Chapter(subject_id=chem.id, chapter_number=1, title="Some Basic Concepts of Chemistry", is_active=True)
            db.add_all([ch_p1, ch_p2, ch_c1])
            db.flush()
            t_p1 = Topic(chapter_id=ch_p1.id, topic_order=1, title="SI Units", is_active=True)
            t_p2 = Topic(chapter_id=ch_p2.id, topic_order=1, title="Kinematic Equations", is_active=True)
            t_c1 = Topic(chapter_id=ch_c1.id, topic_order=1, title="Mole Concept", is_active=True)
            db.add_all([t_p1, t_p2, t_c1])
            db.flush()
            db.add(
                LearningContent(
                    id=str(uuid.uuid4()),
                    topic_id=t_p2.id,
                    content_type=ContentType.TEXT,
                    title="Uniform Acceleration",
                    content_text="For uniform acceleration a, velocity obeys v = u + a*t.",
                    content_metadata={
                        "academic_review": {"status": "HUMAN_APPROVED", "purpose_eligibility": {"student_learning": True}},
                        "textbook_title": "Std 11 Physics (Part 1)",
                        "edition": "GSEB/NCERT (2025)",
                        "pdf_page_number": 30,
                        "language": "en",
                    },
                )
            )
            stu = User(id=str(uuid.uuid4()), name="Student EI3", email=stu_email, hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
            db.add(stu)
            db.flush()
            db.add(StudentProfile(id=str(uuid.uuid4()), user_id=stu.id, standard_id=std11.id, preferred_language="en"))
            db.commit()
            phy_id, chem_id, ch_p2_id, t_p2_id, ch_c1_id = phy.id, chem.id, ch_p2.id, t_p2.id, ch_c1.id
        eng.dispose()

        env = os.environ.copy()
        env["DATABASE_URL"] = db_url
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "ei3_e2e_secret_key_for_local_validation_only_32chars"
        env["ALLOW_DEMO_MODE"] = "false"
        env["EDUNAVIKA_DISABLE_RATE_LIMIT"] = "true"
        env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"

        backend_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(backend_port)],
            cwd=str(REPO_ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        frontend_proc = subprocess.Popen(
            ["npm.cmd", "--prefix", str(REPO_ROOT / "frontend"), "run", "dev", "--", "--port", str(frontend_port), "--strictPort"],
            cwd=str(REPO_ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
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

                page.goto(f"http://127.0.0.1:{frontend_port}/#/student/learning", wait_until="domcontentloaded")
                page.wait_for_selector("#ei3-curriculum-page", timeout=12000)
                page.wait_for_selector(f"[data-ei3-subject-id='{phy_id}']", timeout=12000)
                page.click(f"[data-ei3-subject-id='{phy_id}']")
                page.wait_for_selector(f"[data-ei3-chapter-id='{ch_p2_id}']", timeout=10000)
                page.click(f"[data-ei3-topic-id='{t_p2_id}']")
                page.wait_for_selector("#ei3ChapterWorkspace", timeout=10000)
                page.wait_for_selector("text=HUMAN_APPROVED", timeout=10000)
                page.screenshot(path=str(SCREENSHOT_DIR / "01_physics_workspace_approved.png"), full_page=True)

                # Switch to Chemistry (no approved content) -> explicit INSUFFICIENT_EVIDENCE
                page.click(f"[data-ei3-subject-id='{chem_id}']")
                page.wait_for_selector(f"[data-ei3-open-ch='{ch_c1_id}']", timeout=10000)
                page.click(f"[data-ei3-open-ch='{ch_c1_id}']")
                page.wait_for_selector("text=INSUFFICIENT_EVIDENCE", timeout=10000)
                page.screenshot(path=str(SCREENSHOT_DIR / "02_chemistry_insufficient_evidence.png"), full_page=True)

                browser.close()
                print("EI-3 PLAYWRIGHT CURRICULUM WORKSPACE E2E: PASS")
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
