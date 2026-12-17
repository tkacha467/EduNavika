"""
Sprint 6D Live Full-Stack Browser E2E Suite:
Unified Student Dashboard -> Learning Navigator -> Content Availability -> Knowledge DNA & Mistakes ->
Revision -> Concept Lab -> Contextual Copilot -> Desktop (1440x900), Tablet (768x1024), Mobile (390x844).
"""

from __future__ import annotations

import os
import sqlite3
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

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

from backend.app.domain.enums import ContentType, OptionKey, QuestionDifficulty, QuestionStatus
from backend.app.models import Chapter, LearningContent, MCQQuestion, Standard, Subject, Topic

SCREENSHOT_DIR = os.environ.get(
    "EDUNAVIKA_SPRINT6D_SCREENSHOTS",
    os.path.join(ROOT, "data", "processed", "reports", "sprint6d_e2e_screenshots"),
).strip()


def _wait_http(url: str, timeout: float = 35.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.5) as resp:
                if resp.status < 500:
                    return
        except Exception:
            time.sleep(0.4)
    raise RuntimeError(f"Timed out waiting for {url}")


def _seed_sprint6d_db(db_path: str) -> str:
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    cfg = Config(os.path.join(ROOT, "backend", "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    command.upgrade(cfg, "head")

    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Session = sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    db = Session()

    std11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11", is_active=True)
    db.add(std11)
    db.flush()
    subj = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Physics", code="PHY-11-S6D", is_active=True)
    db.add(subj)
    db.flush()
    ch = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Kinematics", is_active=True)
    db.add(ch)
    db.flush()
    t1 = Topic(id=str(uuid.uuid4()), chapter_id=ch.id, topic_order=1, title="Projectile Motion", is_active=True)
    db.add(t1)
    db.flush()

    db.add(
        LearningContent(
            id=str(uuid.uuid4()),
            topic_id=t1.id,
            title="Projectile Trajectory & Range",
            content_type=ContentType.EXPLANATION,
            content_text=(
                "A projectile launched with speed u at angle theta above horizontal follows a parabolic path. "
                "Horizontal range is R = (u^2 * sin(2*theta)) / g, maximized at 45 degrees."
            ),
            source_document="NCERT_STD11_PHYSICS_PART1_DEMO",
            source_page=78,
            content_metadata={
                "verification_status": "APPROVED",
                "student_publication_status": "APPROVED",
            },
        )
    )

    for i in range(2):
        db.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=t1.id,
                question_text=f"[SYNTHETIC S6D] Projectile Q{i + 1}: Which angle maximizes horizontal range?",
                option_a="45 degrees",
                option_b="30 degrees",
                option_c="60 degrees",
                option_d="90 degrees",
                correct_option=OptionKey.A,
                explanation="Horizontal range sin(2*theta) peaks at 2*theta = 90 degrees, so theta = 45 degrees.",
                difficulty=QuestionDifficulty.MEDIUM,
                status=QuestionStatus.APPROVED,
            )
        )
    std11_id = std11.id
    db.commit()
    db.close()
    eng.dispose()
    return std11_id


def _assert_no_horizontal_overflow(page, label: str) -> None:
    overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 2")
    assert not overflow, f"Horizontal overflow detected at {label}"


def run_sprint6d_browser_suite() -> None:
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    backend_port = int(os.environ.get("EDUNAVIKA_BACKEND_PORT", "8001"))
    frontend_port = int(os.environ.get("EDUNAVIKA_FRONTEND_PORT", "3000"))

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = os.path.join(tmpdir, "sprint6d_e2e.db")
        std11_id = _seed_sprint6d_db(db_path)

        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path}"
        env["ENV"] = "development"
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "sprint6d_e2e_secret_key_for_local_validation_only_32chars"
        env["ALLOW_DEMO_MODE"] = "false"
        env["EDUNAVIKA_DISABLE_RATE_LIMIT"] = "true"
        env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"

        py_exe = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
        if not os.path.exists(py_exe):
            py_exe = sys.executable

        backend_proc = subprocess.Popen(
            [py_exe, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(backend_port)],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        frontend_proc = subprocess.Popen(
            f"npm run dev -- --host 127.0.0.1 --port {frontend_port}",
            cwd=os.path.join(ROOT, "frontend"),
            env=env,
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        try:
            _wait_http(f"http://127.0.0.1:{backend_port}/health", timeout=35.0)
            _wait_http(f"http://127.0.0.1:{frontend_port}/", timeout=35.0)
            print("SERVERS READY", flush=True)

            with sync_playwright() as p:
                print("LAUNCHING BROWSER", flush=True)
                try:
                    browser = p.chromium.launch(headless=True)
                except Exception:
                    browser = p.chromium.launch(channel="chrome", headless=True)
                context = browser.new_context(viewport={"width": 1440, "height": 900})
                context.set_default_timeout(10000)
                page = context.new_page()
                print("OPENING REGISTER", flush=True)

                # 1. Register & land on empty-history student dashboard
                page.goto(f"http://127.0.0.1:{frontend_port}/#/register", wait_until="domcontentloaded")
                page.wait_for_selector("#regName", timeout=10000)
                email = f"s6d_{uuid.uuid4().hex[:8]}@example.com"
                pw = "StrongPass!234"
                page.fill("#regName", "Aarav Sprint6D")
                page.fill("#regEmail", email)
                page.fill("#regPassword", pw)
                page.fill("#regConfirmPassword", pw)
                page.click("#btnSubmitRegister", no_wait_after=True)
                try:
                    page.wait_for_selector("#btnFinishOnboarding", timeout=8000)
                    page.click("#btnFinishOnboarding", no_wait_after=True)
                    page.wait_for_timeout(800)
                except Exception:
                    pass
                print("POST REGISTER", page.url, flush=True)

                conn = sqlite3.connect(db_path)
                conn.execute(
                    "UPDATE student_profiles SET standard_id = ? WHERE user_id IN (SELECT id FROM users WHERE email = ?)",
                    (std11_id, email),
                )
                conn.commit()
                conn.close()

                page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
                page.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                page.wait_for_selector("#loginEmail", timeout=10000)
                page.fill("#loginEmail", email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                try:
                    page.wait_for_selector("#intelligenceHubCard", timeout=12000)
                except Exception:
                    print("DEBUG URL:", page.url, flush=True)
                    print("DEBUG BODY:", page.inner_text("body")[:500], flush=True)
                    raise
                page.wait_for_timeout(1200)

                dash_text = page.inner_text("body")
                assert "Learning Navigator" in dash_text
                assert "Insufficient evidence" in dash_text
                assert "NOT_READY" in dash_text
                assert "MODEL_UNAVAILABLE" in dash_text
                _assert_no_horizontal_overflow(page, "Desktop Dashboard")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_dashboard_no_history.png"), full_page=True)
                page.locator("#intelligenceHubCard").screenshot(
                    path=os.path.join(SCREENSHOT_DIR, "02_learning_navigator_action.png")
                )

                # 2. Content availability states on Learn by Chapter
                page.evaluate("() => window.navigate('student/learning')")
                page.wait_for_timeout(900)
                _assert_no_horizontal_overflow(page, "Learn by Chapter")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_content_availability_states.png"), full_page=True)

                # 3. Knowledge DNA & Topic Readiness + Mistake Notebook
                page.evaluate("() => window.navigate('student/knowledge')")
                page.wait_for_timeout(900)
                kn_text = page.inner_text("body")
                assert "KNOWLEDGE DNA & TOPIC READINESS" in kn_text.upper()
                assert "NOT_READY" in kn_text
                _assert_no_horizontal_overflow(page, "Knowledge DNA")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "04_knowledge_dna_and_mistakes.png"), full_page=True)

                # 4. Revision Planner
                page.evaluate("() => window.navigate('student/revision')")
                page.wait_for_timeout(900)
                _assert_no_horizontal_overflow(page, "Revision Planner")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "05_revision_interface.png"), full_page=True)

                # 5. Concept Lab
                page.evaluate("() => window.navigate('student/concept-lab')")
                page.wait_for_timeout(900)
                _assert_no_horizontal_overflow(page, "Concept Lab")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "06_concept_lab_integration.png"), full_page=True)

                # 6. Contextual Copilot on Dashboard
                page.evaluate("() => window.navigate('student/dashboard')")
                page.wait_for_selector("#btnOpenCopilot", timeout=10000)
                page.click("#btnOpenCopilot")
                page.wait_for_selector("#copilotDrawer", timeout=10000)
                page.fill("#copilotPromptInput", "Explain projectile range")
                page.click("#btnSendCopilot")
                page.wait_for_timeout(1200)
                cop_text = page.inner_text("#copilotDrawer")
                assert "MODEL_UNAVAILABLE" in cop_text
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "07_contextual_copilot.png"), full_page=True)

                # 7. Tablet viewport check (768x1024)
                page.set_viewport_size({"width": 768, "height": 1024})
                page.wait_for_timeout(400)
                _assert_no_horizontal_overflow(page, "Tablet Dashboard")

                # 8. Mobile viewport & bottom navigation check (390x844)
                page.set_viewport_size({"width": 390, "height": 844})
                page.wait_for_timeout(400)
                assert page.locator(".mobile-bottom-nav").is_visible()
                _assert_no_horizontal_overflow(page, "Mobile Dashboard")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "08_mobile_navigation.png"), full_page=True)

                browser.close()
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
            if os.path.exists(db_path):
                try:
                    sqlite3.connect(db_path).close()
                except Exception:
                    pass


if __name__ == "__main__":
    run_sprint6d_browser_suite()
    print("SPRINT 6D BROWSER E2E: PASS")
