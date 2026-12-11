"""
Sprint 1 Batch 6 — Live Full-Stack Browser E2E Verification & Screenshots.

Runs real FastAPI (uvicorn) + real Vite dev server against a disposable
Alembic-initialized synthetic SQLite database and drives headless Chrome via
Playwright across desktop (1280x800), tablet (768x1024), and mobile (390x844).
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
    "EDUNAVIKA_SPRINT1_SCREENSHOTS",
    os.path.join(tempfile.gettempdir(), "edunavika_sprint1_e2e_screenshots"),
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


def _seed_sprint1_db(db_path: str) -> dict:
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

    subj = Subject(
        id=str(uuid.uuid4()),
        standard_id=std11.id,
        name="Physics",
        code="PHY-11-E2E",
        is_active=True,
    )
    db.add(subj)
    db.flush()

    ch1 = Chapter(
        id=str(uuid.uuid4()),
        subject_id=subj.id,
        chapter_number=1,
        title="Units and Measurements",
        is_active=True,
    )
    ch2 = Chapter(
        id=str(uuid.uuid4()),
        subject_id=subj.id,
        chapter_number=2,
        title="Motion in a Straight Line",
        is_active=True,
    )
    db.add_all([ch1, ch2])
    db.flush()

    t1 = Topic(id=str(uuid.uuid4()), chapter_id=ch1.id, topic_order=1, title="SI Units", is_active=True)
    t2 = Topic(id=str(uuid.uuid4()), chapter_id=ch1.id, topic_order=2, title="Dimensional Analysis", is_active=True)
    t3 = Topic(id=str(uuid.uuid4()), chapter_id=ch2.id, topic_order=1, title="Kinematics Equations", is_active=True)
    db.add_all([t1, t2, t3])
    db.flush()

    # 5 synthetic APPROVED MCQs in ch1, 3 in ch2
    for i in range(5):
        tid = t1.id if i < 3 else t2.id
        db.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=tid,
                question_text=f"[SYNTHETIC E2E Ch1] Question {i + 1}: Choose option A.",
                option_a="Correct Unit",
                option_b="Distractor B",
                option_c="Distractor C",
                option_d="Distractor D",
                correct_option=OptionKey.A,
                explanation=f"Synthetic explanation for Ch1 Q{i + 1}.",
                difficulty=QuestionDifficulty.MEDIUM,
                status=QuestionStatus.APPROVED,
            )
        )
    for i in range(3):
        db.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=t3.id,
                question_text=f"[SYNTHETIC E2E Ch2] Question {i + 1}: Choose option B.",
                option_a="Distractor A",
                option_b="Correct Velocity",
                option_c="Distractor C",
                option_d="Distractor D",
                correct_option=OptionKey.B,
                explanation=f"Synthetic explanation for Ch2 Q{i + 1}.",
                difficulty=QuestionDifficulty.MEDIUM,
                status=QuestionStatus.APPROVED,
            )
        )

    db.commit()
    result = {"std11_id": std11.id, "subj_id": subj.id, "ch1_id": ch1.id, "ch2_id": ch2.id}
    db.close()
    eng.dispose()
    return result


def run_browser_e2e() -> None:
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    tmp_dir = tempfile.mkdtemp(prefix="edunavika_sprint1_e2e_")
    db_path = os.path.join(tmp_dir, "sprint1_e2e.db")
    seeded = _seed_sprint1_db(db_path)

    backend_port = _free_port()
    frontend_port = _free_port()
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_path}"
    env["ENV"] = "development"
    env["SECRET_KEY"] = "sprint1_e2e_secret_key_for_local_validation_only_32chars"
    env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"

    uvicorn_log_path = os.path.join(tmp_dir, "uvicorn.log")
    uvicorn_log = open(uvicorn_log_path, "w", encoding="utf-8")
    uvicorn_proc = None
    vite_proc = None
    try:
        uvicorn_proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(backend_port),
            ],
            cwd=ROOT,
            env=env,
            stdout=uvicorn_log,
            stderr=subprocess.STDOUT,
        )
        try:
            _wait_http(f"http://127.0.0.1:{backend_port}/health", timeout=30.0)
        except Exception as exc:
            uvicorn_log.flush()
            with open(uvicorn_log_path, "r", encoding="utf-8", errors="replace") as lf:
                raise RuntimeError(f"{exc}\n--- uvicorn.log ---\n{lf.read()}") from exc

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

            # 1. Anonymous API rejection
            page.goto(f"{base_url}/#/register", wait_until="networkidle")
            anon_status = page.evaluate("async () => (await fetch('/api/v1/exams/sessions')).status")
            assert anon_status == 401, f"Expected 401 for anonymous, got {anon_status}"

            # 2. Register Student 1 via UI
            email1 = f"s1_stu_{uuid.uuid4().hex[:6]}@example.test"
            pw = "StudentPass#2026"
            page.wait_for_selector("#registerForm", timeout=10000)
            page.fill("#regName", "Sprint1 Student One")
            page.fill("#regEmail", email1)
            page.fill("#regPassword", pw)
            page.fill("#regConfirmPassword", pw)
            page.click("#btnSubmitRegister")
            page.wait_for_timeout(1200)
            if "#/login" in page.url or page.locator("#loginForm").count() > 0:
                page.fill("#loginEmail", email1)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin")
                page.wait_for_timeout(1200)
            if "#/onboarding" in page.url or page.locator("#onboardingPage").count() > 0:
                page.click("#btnFinishOnboarding")
                page.wait_for_timeout(1000)

            # Set Student 1 standard_id to Standard 11 in disposable test DB so Class 11 catalog is authorized
            conn = sqlite3.connect(db_path)
            conn.execute(
                "UPDATE student_profiles SET standard_id = ? WHERE user_id IN (SELECT id FROM users WHERE email = ?)",
                (seeded["std11_id"], email1),
            )
            conn.commit()
            conn.close()

            # 3. Navigate to Exams workspace
            page.on("console", lambda msg: print(f"[CONSOLE {msg.type}] {msg.text}") if msg.type == "error" else None)
            page.goto(f"{base_url}/#/student/exams", wait_until="networkidle")
            page.wait_for_selector("#examDashboardContainer", timeout=15000)
            try:
                page.wait_for_selector("#examSelectStandard", timeout=5000)
            except Exception as exc:
                print("DEBUG URL:", page.url)
                print("DEBUG BODY:", page.inner_text("body")[:600])
                print("DEBUG HTML:", page.inner_html("#examDashboardContainer")[:800])
                raise exc
            page.wait_for_selector("text=Units and Measurements", timeout=10000)
            assert "Units and Measurements" in page.inner_text("#examDashboardContainer")
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_exam_dashboard.png"))

            # 4. Start Single-Chapter Exam (Ch1, 3 questions)
            page.fill("#examInputCount", "3")
            page.fill("#examInputDuration", "15")
            page.click("#btnStartChapterExam")
            page.wait_for_selector("#examCbtContainer", timeout=10000)

            cbt_text = page.inner_text("#examCbtContainer")
            assert "Synthetic explanation" not in cbt_text, "Solution leaked in active CBT!"
            assert page.locator("#examCbtCountdown").count() == 1

            # Answer Q1 -> Save & Next
            page.click('input[data-exam-option="true"][value="A"]')
            page.click("#btnExamSaveNext")
            page.wait_for_selector('#examSaveIndicator[data-save-status="SAVED"]', timeout=5000)
            assert "Question 2 of 3" in page.inner_text("#examCbtContainer")

            # Mark Q2 for review -> Mark & Next
            page.click("#btnExamMarkReview")
            page.wait_for_selector('#examSaveIndicator[data-save-status="SAVED"]', timeout=5000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_active_cbt_desktop.png"))

            # 5. Reload browser & verify active CBT recovers
            active_sid1 = page.evaluate("() => localStorage.getItem('edunavika_active_chapter_exam_session_id')")
            assert active_sid1, "Active session ID should be stored for reload recovery"
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#examCbtContainer", timeout=10000)
            # Click palette item 1 and confirm A is still checked
            page.click('button[data-palette-idx="0"]')
            assert page.is_checked('input[data-exam-option="true"][value="A"]')

            # Record Q IDs from Exam 1
            qids_1 = page.evaluate(
                """async (sid) => {
                  const token = localStorage.getItem('edunavika_token');
                  const r = await fetch(`/api/v1/exams/${sid}`, {headers: {'Authorization': `Bearer ${token}`}});
                  const d = await r.json();
                  return d.questions.map(q => q.question_id);
                }""",
                active_sid1,
            )

            # 6. Submit Exam 1
            page.click("#btnOpenSubmitConfirm")
            page.wait_for_selector("#examSubmitConfirmBox", timeout=5000)
            page.click("#btnConfirmFinalSubmit")
            page.wait_for_selector("#examResultsContainer", timeout=10000)
            res_text = page.inner_text("#examResultsContainer")
            assert "Examination Results" in res_text
            assert "Observed examination performance only" in res_text
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_exam_results_desktop.png"))

            # 7. Back to builder -> Fresh 2nd exam (2 questions on Ch1, disjoint from Exam 1)
            page.click("#btnBackToExamDashboard")
            page.wait_for_selector("#examDashboardContainer", timeout=10000)
            page.fill("#examInputCount", "2")
            page.click("#btnStartChapterExam")
            page.wait_for_selector("#examCbtContainer", timeout=10000)
            active_sid2 = page.evaluate("() => localStorage.getItem('edunavika_active_chapter_exam_session_id')")
            qids_2 = page.evaluate(
                """async (sid) => {
                  const token = localStorage.getItem('edunavika_token');
                  const r = await fetch(`/api/v1/exams/${sid}`, {headers: {'Authorization': `Bearer ${token}`}});
                  const d = await r.json();
                  return d.questions.map(q => q.question_id);
                }""",
                active_sid2,
            )
            assert set(qids_1).isdisjoint(set(qids_2)), "Exam 2 must select disjoint unseen questions!"

            # Tablet & Mobile viewport screenshots while in active CBT
            page.set_viewport_size({"width": 768, "height": 1024})
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "04_cbt_tablet.png"))
            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "05_cbt_mobile.png"))
            page.set_viewport_size({"width": 1280, "height": 800})

            # Submit Exam 2
            page.click("#btnOpenSubmitConfirm")
            page.click("#btnConfirmFinalSubmit")
            page.wait_for_selector("#examResultsContainer", timeout=10000)
            page.click("#btnBackToExamDashboard")
            page.wait_for_selector("#examDashboardContainer", timeout=10000)

            # 8. Combined-Chapter Exam (Ch1 + Ch2, 3 unseen questions from Ch2)
            page.select_option("#examSelectMode", "COMBINED_CHAPTERS")
            page.wait_for_selector('input[data-exam-chapter-pick="true"][type="checkbox"]', timeout=5000)
            page.click("#btnExamSelectAllChapters")
            page.fill("#examInputCount", "3")
            page.click("#btnStartChapterExam")
            page.wait_for_selector("#examCbtContainer", timeout=10000)
            assert "Question 1 of 3" in page.inner_text("#examCbtContainer")

            # 9. Cross-student 403 check
            page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
            page.goto(f"{base_url}/#/register", wait_until="networkidle")
            email2 = f"s1_stu2_{uuid.uuid4().hex[:6]}@example.test"
            page.fill("#regName", "Sprint1 Student Two")
            page.fill("#regEmail", email2)
            page.fill("#regPassword", pw)
            page.fill("#regConfirmPassword", pw)
            page.click("#btnSubmitRegister")
            page.wait_for_timeout(1200)
            if "#/login" in page.url or page.locator("#loginForm").count() > 0:
                page.fill("#loginEmail", email2)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin")
                page.wait_for_timeout(1200)
            cross_status = page.evaluate(
                """async (sid) => {
                  const token = localStorage.getItem('edunavika_token');
                  const r = await fetch(`/api/v1/exams/${sid}/results`, {headers: {'Authorization': `Bearer ${token}`}});
                  return r.status;
                }""",
                active_sid1,
            )
            assert cross_status == 403, f"Expected 403 on cross-student results access, got {cross_status}"

            browser.close()
            print(f"SPRINT1_E2E_PASSED screenshots={SCREENSHOT_DIR}")
    finally:
        if vite_proc is not None:
            vite_proc.terminate()
        if uvicorn_proc is not None:
            uvicorn_proc.terminate()


if __name__ == "__main__":
    run_browser_e2e()
