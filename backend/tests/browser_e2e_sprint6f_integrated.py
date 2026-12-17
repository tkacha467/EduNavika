"""
Sprint 6F Final Integrated Product Validation — Full Student Journey Playwright E2E:
Login -> Learning Navigator -> Concept Learning -> Concept Lab -> Chapter Exam (incorrect) ->
Performance Analysis -> Mistake Notebook -> Revision Planner -> Knowledge DNA ->
Next Recommendation (TARGETED_REMEDIATION) -> Desktop / Tablet / Mobile Viewports.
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
    "EDUNAVIKA_SPRINT6F_SCREENSHOTS",
    os.path.join(ROOT, "data", "processed", "reports", "sprint6f_e2e_screenshots"),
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


def _seed_sprint6f_db(db_path: str) -> str:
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
    subj = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Physics", code="PHY-11-S6F", is_active=True)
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
                "academic_review": {
                    "status": "HUMAN_APPROVED",
                    "purpose_eligibility": {"student_learning": True},
                },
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
                question_text=f"[SYNTHETIC S6F] Projectile Q{i + 1}: Which angle maximizes horizontal range?",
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


def run_sprint6f_integrated_e2e() -> None:
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    backend_port = int(os.environ.get("EDUNAVIKA_BACKEND_PORT", "8001"))
    frontend_port = int(os.environ.get("EDUNAVIKA_FRONTEND_PORT", "3000"))

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = os.path.join(tmpdir, "sprint6f_e2e.db")
        std11_id = _seed_sprint6f_db(db_path)

        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path}"
        env["ENV"] = "development"
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "sprint6f_e2e_secret_key_for_local_validation_only_32chars"
        env["ALLOW_DEMO_MODE"] = "false"
        env["EDUNAVIKA_DISABLE_RATE_LIMIT"] = "true"
        env["EDUNAVIKA_LLM_PROVIDER"] = "deterministic"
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

            with sync_playwright() as p:
                try:
                    browser = p.chromium.launch(headless=True)
                except Exception:
                    browser = p.chromium.launch(channel="chrome", headless=True)
                context = browser.new_context(viewport={"width": 1440, "height": 900})
                context.set_default_timeout(12000)
                page = context.new_page()

                # 1. Register -> Onboard -> Login -> Learning Navigator
                page.goto(f"http://127.0.0.1:{frontend_port}/#/register", wait_until="domcontentloaded")
                page.wait_for_selector("#regName")
                email = f"s6f_{uuid.uuid4().hex[:8]}@example.com"
                pw = "StrongPass!234"
                page.fill("#regName", "Sprint6F Student")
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

                conn = sqlite3.connect(db_path)
                conn.execute(
                    "UPDATE student_profiles SET standard_id = ? WHERE user_id IN (SELECT id FROM users WHERE email = ?)",
                    (std11_id, email),
                )
                conn.commit()
                conn.close()

                page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
                page.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                page.wait_for_selector("#loginEmail")
                page.fill("#loginEmail", email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                page.wait_for_selector("#intelligenceHubCard")
                page.wait_for_timeout(1000)
                _assert_no_horizontal_overflow(page, "Desktop Dashboard")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_login_and_navigator.png"), full_page=True)

                # 2. Concept Learning -> Concept Lab
                page.evaluate("() => window.navigate('student/learning')")
                page.wait_for_timeout(800)
                _assert_no_horizontal_overflow(page, "Concept Learning")
                page.evaluate("() => window.navigate('student/concept-lab')")
                page.wait_for_timeout(800)
                _assert_no_horizontal_overflow(page, "Concept Lab")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_concept_lab.png"), full_page=True)

                # 3. Practice / Chapter Exam (answer B incorrectly -> submit)
                page.evaluate("() => window.navigate('student/exams')")
                page.wait_for_selector("#examDashboardContainer")
                page.wait_for_selector("text=Kinematics")
                page.fill("#examInputCount", "1")
                page.click("#btnStartChapterExam", no_wait_after=True)
                page.wait_for_selector("#examCbtContainer")
                page.click('input[data-exam-option="true"][value="B"]')
                page.click("#btnExamSaveNext", no_wait_after=True)
                page.wait_for_selector('#examSaveIndicator[data-save-status="SAVED"]')
                page.click("#btnOpenSubmitConfirm", no_wait_after=True)
                page.click("#btnConfirmFinalSubmit", no_wait_after=True)
                page.wait_for_selector("#examResultsContainer", timeout=10000)
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_exam_submitted.png"), full_page=True)

                # 4. Performance Analysis -> Mistake Notebook -> Revision -> Knowledge DNA
                page.evaluate("() => window.navigate('student/analytics')")
                page.wait_for_timeout(800)
                _assert_no_horizontal_overflow(page, "Performance Analysis")

                page.evaluate("() => window.navigate('student/mistakes')")
                page.wait_for_selector("#mistakeNotebookContainer")
                page.wait_for_timeout(900)
                assert "Projectile" in page.inner_text("#mistakeNotebookContainer")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "04_mistake_notebook.png"), full_page=True)

                page.evaluate("() => window.navigate('student/revision')")
                page.wait_for_timeout(700)
                _assert_no_horizontal_overflow(page, "Revision Planner")

                page.evaluate("() => window.navigate('student/knowledge')")
                page.wait_for_timeout(800)
                assert "NOT_READY" in page.inner_text("body")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "05_knowledge_dna.png"), full_page=True)

                # 5. Next Recommendation on Dashboard reflects observed exam/mistake evidence
                page.evaluate("() => window.navigate('student/dashboard')")
                page.wait_for_selector("#intelligenceHubCard")
                page.wait_for_timeout(1500)
                hub_text = page.inner_text("#intelligenceHubCard")
                print("DEBUG HUB TEXT:", hub_text, flush=True)
                assert "SUFFICIENT OBSERVED EVIDENCE" in hub_text.upper() or "TARGETED REMEDIATION" in hub_text.upper()
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "06_next_recommendation.png"), full_page=True)

                # 6. Tablet & Mobile viewports
                page.set_viewport_size({"width": 768, "height": 1024})
                page.wait_for_timeout(350)
                _assert_no_horizontal_overflow(page, "Tablet Dashboard")

                page.set_viewport_size({"width": 390, "height": 844})
                page.wait_for_timeout(350)
                assert page.locator(".mobile-bottom-nav").is_visible()
                _assert_no_horizontal_overflow(page, "Mobile Dashboard")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "07_mobile_dashboard.png"), full_page=True)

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
    run_sprint6f_integrated_e2e()
    print("SPRINT 6F INTEGRATED E2E: PASS")
