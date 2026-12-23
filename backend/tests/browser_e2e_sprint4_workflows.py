"""
Sprint 4 Live Full-Stack Browser E2E Suite:
Intelligence Hub -> Chapter Exam (incorrect) -> Results -> Mistake Notebook ->
Concept Lab (Projectile & Ideal Gas simulations) -> Desktop & Mobile Screenshots.
"""

from __future__ import annotations

import os
import socket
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

from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus
from backend.app.models import Chapter, MCQQuestion, Standard, Subject, Topic

SCREENSHOT_DIR = os.environ.get(
    "EDUNAVIKA_SPRINT4_SCREENSHOTS",
    os.path.join(tempfile.gettempdir(), "edunavika_sprint4_e2e_screenshots"),
).strip()


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_http(url: str, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.5) as resp:
                if resp.status < 500:
                    return
        except Exception:
            time.sleep(0.4)
    raise RuntimeError(f"Timed out waiting for {url}")


def _seed_sprint4_db(db_path: str) -> dict:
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
    subj = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Physics", code="PHY-11-S4", is_active=True)
    db.add(subj)
    db.flush()
    ch = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Kinematics", is_active=True)
    db.add(ch)
    db.flush()
    t1 = Topic(id=str(uuid.uuid4()), chapter_id=ch.id, topic_order=1, title="Projectile Motion", is_active=True)
    db.add(t1)
    db.flush()

    for i in range(2):
        db.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=t1.id,
                question_text=f"[SYNTHETIC S4] Projectile Q{i + 1}: Choose option A.",
                option_a="Correct Range",
                option_b="Incorrect B",
                option_c="Incorrect C",
                option_d="Incorrect D",
                correct_option=OptionKey.A,
                explanation="Range is maximized at 45 degrees.",
                difficulty=QuestionDifficulty.MEDIUM,
                status=QuestionStatus.APPROVED,
            )
        )
    db.commit()
    out = {"std11_id": std11.id, "t1_id": t1.id}
    db.close()
    eng.dispose()
    return out


def run_browser_e2e() -> None:
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    tmp_dir = tempfile.mkdtemp(prefix="edunavika_sprint4_e2e_")
    db_path = os.path.join(tmp_dir, "sprint4_e2e.db")
    seeded = _seed_sprint4_db(db_path)

    backend_port = _free_port()
    frontend_port = _free_port()
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_path}"
    env["ENV"] = "development"
    env["DISABLE_BACKGROUND_FINALIZER"] = "1"
    env["SECRET_KEY"] = "sprint4_e2e_secret_key_for_local_validation_only_32chars"
    env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"

    uvicorn_proc = None
    vite_proc = None
    try:
        uvicorn_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(backend_port)],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        _wait_http(f"http://127.0.0.1:{backend_port}/health", timeout=30.0)

        vite_proc = subprocess.Popen(
            f"npm run dev -- --host 127.0.0.1 --port {frontend_port}",
            cwd=os.path.join(ROOT, "frontend"),
            env=env,
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        base_url = f"http://127.0.0.1:{frontend_port}"
        _wait_http(base_url, timeout=30.0)

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=True)
            except Exception:
                browser = p.chromium.launch(channel="chrome", headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            page = context.new_page()

            # Register student -> Std 11 -> re-login
            page.goto(f"{base_url}/#/register", wait_until="networkidle")
            email = f"s4_stu_{uuid.uuid4().hex[:6]}@example.test"
            pw = "StudentPass#2026"
            page.fill("#regName", "Sprint4 Student")
            page.fill("#regEmail", email)
            page.fill("#regPassword", pw)
            page.fill("#regConfirmPassword", pw)
            page.click("#btnSubmitRegister")
            page.wait_for_timeout(1200)
            if "#/onboarding" in page.url or page.locator("#onboardingPage").count() > 0:
                page.click("#btnFinishOnboarding")
                page.wait_for_selector("#intelligenceHubCard", timeout=10000)

            conn = sqlite3.connect(db_path)
            conn.execute(
                "UPDATE student_profiles SET standard_id = ? WHERE user_id IN (SELECT id FROM users WHERE email = ?)",
                (seeded["std11_id"], email),
            )
            conn.commit()
            conn.close()

            page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
            page.goto(f"{base_url}/#/login", wait_until="networkidle")
            page.fill("#loginEmail", email)
            page.fill("#loginPassword", pw)
            page.click("#btnSubmitLogin")
            page.wait_for_selector("#intelligenceHubCard", timeout=10000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_intelligence_hub_desktop.png"))

            # Start chapter exam -> answer incorrectly (B) -> submit
            page.evaluate("() => window.navigate('student/exams')")
            page.wait_for_selector("#examDashboardContainer", timeout=10000)
            page.wait_for_selector("text=Kinematics", timeout=10000)
            page.fill("#examInputCount", "1")
            page.click("#btnStartChapterExam")
            page.wait_for_selector("#examCbtContainer", timeout=10000)
            page.click('input[data-exam-option="true"][value="B"]')
            page.click("#btnExamSaveNext")
            page.wait_for_selector('#examSaveIndicator[data-save-status="SAVED"]', timeout=5000)
            page.click("#btnOpenSubmitConfirm")
            page.click("#btnConfirmFinalSubmit")
            page.wait_for_selector("#examResultsContainer", timeout=10000)

            # Open Mistake Notebook -> verify OBSERVED_INCORRECT -> screenshot
            page.evaluate("() => window.navigate('student/mistakes')")
            page.wait_for_selector("#mistakeNotebookContainer", timeout=10000)
            page.wait_for_selector("text=OBSERVED_INCORRECT", timeout=10000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_mistake_notebook_desktop.png"))

            # Open Concept Lab -> Projectile & Ideal Gas simulations
            page.evaluate("() => window.navigate('student/concept-lab')")
            page.wait_for_selector("#conceptLabContainer", timeout=10000)
            page.click('button[data-sim-tab="PROJECTILE"]')
            page.wait_for_selector("#simProjectile", timeout=5000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_concept_lab_projectile.png"))
            page.click('button[data-sim-tab="IDEAL_GAS"]')
            page.wait_for_selector("#simIdealGas", timeout=5000)

            # Mobile screenshot of Mistake Notebook
            page.evaluate("() => window.navigate('student/mistakes')")
            page.wait_for_selector("#mistakeNotebookContainer", timeout=10000)
            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "04_mistake_notebook_mobile.png"))

            browser.close()
            print(f"SPRINT4_E2E_PASSED screenshots={SCREENSHOT_DIR}")
    finally:
        if vite_proc is not None:
            vite_proc.terminate()
        if uvicorn_proc is not None:
            uvicorn_proc.terminate()


if __name__ == "__main__":
    run_browser_e2e()

