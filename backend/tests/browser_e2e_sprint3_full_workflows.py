"""
Sprint 3 Live Full-Stack Browser E2E Suite:
1. Academic Reviewer Workspace (REVIEWER approves staged LearningContent)
2. Verified PYQ Workspace
3. Concept Lab + Interactive Scientific Simulations (Ohm's Law, Kinematics, Quadratic)
4. Concept Performance Map (Visual Grid + Accessible List)
5. Connected Student Learning Workflow across Desktop (1280x800) and Mobile (390x844)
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

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import ContentType, UserRole
from backend.app.models import Chapter, LearningContent, Standard, Subject, Topic, User
from backend.app.models.competitive_models import Examination, ExamPaper, Question, QuestionOption

SCREENSHOT_DIR = os.environ.get(
    "EDUNAVIKA_SPRINT3_SCREENSHOTS",
    os.path.join(tempfile.gettempdir(), "edunavika_sprint3_e2e_screenshots"),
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


def _seed_sprint3_db(db_path: str) -> dict:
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

    subj = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Physics", code="PHY-11-S3", is_active=True)
    db.add(subj)
    db.flush()

    ch = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Current Electricity", is_active=True)
    db.add(ch)
    db.flush()

    t1 = Topic(id=str(uuid.uuid4()), chapter_id=ch.id, topic_order=1, title="Ohm's Law", is_active=True)
    db.add(t1)
    db.flush()

    db.add(
        LearningContent(
            id=str(uuid.uuid4()),
            topic_id=t1.id,
            content_type=ContentType.TEXT,
            title="Ohm's Law Staged Explanation",
            content_text="V = I * R for ohmic conductors at constant temperature.",
            source_document="Std-11_Physics_Part1.pdf",
            source_page=12,
        )
    )

    db.add(Examination(code="NEET_UG", name="NEET UG", conducting_body="NTA"))
    db.flush()
    paper = ExamPaper(
        id=str(uuid.uuid4()),
        paper_identifier="NEET_2021_M4",
        exam_code="NEET_UG",
        exam_year=2021,
        session_or_shift="Booklet M4",
        paper_code="M4",
        total_questions=200,
    )
    db.add(paper)
    db.flush()

    qid = str(uuid.uuid4())
    db.add(
        Question(
            id=qid,
            exam_paper_id=paper.id,
            paper_question_number=1,
            topic_id=t1.id,
            question_type="SCQ",
            question_text="[SYNTHETIC PYQ] Ohm's Law verified item.",
            correct_answer_raw="A",
            answer_verification_status="VERIFIED",
            quarantine_status="CLEAN",
            eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
            verification_status="VERIFIED",
            publish_permission="APPROVED",
            content_hash=uuid.uuid4().hex + uuid.uuid4().hex,
        )
    )
    db.flush()
    for idx, k in enumerate(["A", "B", "C", "D"]):
        db.add(
            QuestionOption(
                id=str(uuid.uuid4()),
                question_id=qid,
                option_key=k,
                option_text=f"Option {k}",
                is_correct=(k == "A"),
                sort_order=idx,
            )
        )

    rev_email = f"s3_rev_{uuid.uuid4().hex[:6]}@example.test"
    db.add(
        User(
            id=str(uuid.uuid4()),
            name="Sprint3 Reviewer",
            email=rev_email,
            hashed_password=get_password_hash("ReviewerPass#2026"),
            role=UserRole.REVIEWER,
            is_active=True,
        )
    )

    db.commit()
    out = {"std11_id": std11.id, "t1_id": t1.id, "rev_email": rev_email}
    db.close()
    eng.dispose()
    return out


def run_browser_e2e() -> None:
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    tmp_dir = tempfile.mkdtemp(prefix="edunavika_sprint3_e2e_")
    db_path = os.path.join(tmp_dir, "sprint3_e2e.db")
    seeded = _seed_sprint3_db(db_path)

    backend_port = _free_port()
    frontend_port = _free_port()
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_path}"
    env["ENV"] = "development"
    env["DISABLE_BACKGROUND_FINALIZER"] = "1"
    env["SECRET_KEY"] = "sprint3_e2e_secret_key_for_local_validation_only_32chars"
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

            # 1. Academic Reviewer Workspace
            page.goto(f"{base_url}/#/login", wait_until="networkidle")
            page.wait_for_selector("#loginForm", timeout=10000)
            page.click("#roleTeacherBtn")
            page.fill("#loginEmail", seeded["rev_email"])
            page.fill("#loginPassword", "ReviewerPass#2026")
            page.click("#btnSubmitLogin")
            page.wait_for_selector("#btnAppLogout", timeout=10000)
            page.evaluate("() => window.navigate('teacher/review')")
            try:
                page.wait_for_selector("#academicContentReviewPanel", timeout=10000)
            except Exception as exc:
                print("DEBUG REVIEWER URL:", page.url)
                print("DEBUG REVIEWER BODY:", page.inner_text("body")[:400])
                raise exc
            page.wait_for_selector("text=Ohm's Law Staged Explanation", timeout=10000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_academic_reviewer_desktop.png"))

            # Approve staged LearningContent -> transitions to HUMAN_APPROVED
            page.fill("#acNotes", "Verified by Sprint 3 E2E Reviewer")
            page.click('button[data-ac-decision="APPROVE"]')
            page.wait_for_selector("text=HUMAN_APPROVED", timeout=10000)

            # 2. Register Student -> Upgrade to Std 11 -> Re-login
            page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
            page.goto(f"{base_url}/#/register", wait_until="networkidle")
            stu_email = f"s3_stu_{uuid.uuid4().hex[:6]}@example.test"
            pw = "StudentPass#2026"
            page.wait_for_selector("#registerForm", timeout=10000)
            page.fill("#regName", "Sprint3 Student")
            page.fill("#regEmail", stu_email)
            page.fill("#regPassword", pw)
            page.fill("#regConfirmPassword", pw)
            page.click("#btnSubmitRegister")
            page.wait_for_timeout(1200)
            if "#/onboarding" in page.url or page.locator("#onboardingPage").count() > 0:
                page.click("#btnFinishOnboarding")
                page.wait_for_selector("#knowledge-checkpoints-section", timeout=10000)

            conn = sqlite3.connect(db_path)
            conn.execute(
                "UPDATE student_profiles SET standard_id = ? WHERE user_id IN (SELECT id FROM users WHERE email = ?)",
                (seeded["std11_id"], stu_email),
            )
            conn.commit()
            conn.close()

            page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
            page.goto(f"{base_url}/#/login", wait_until="networkidle")
            page.fill("#loginEmail", stu_email)
            page.fill("#loginPassword", pw)
            page.click("#btnSubmitLogin")
            page.wait_for_selector("#knowledge-checkpoints-section", timeout=10000)

            # 3. Concept Lab + Approved Explanation + 3 Simulations
            page.evaluate("() => window.navigate('student/concept-lab')")
            page.wait_for_selector("#conceptLabContainer", timeout=10000)
            page.wait_for_selector("text=Ohm's Law Staged Explanation", timeout=10000)
            page.wait_for_selector("#simOhmsLaw", timeout=5000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_concept_lab_ohms_desktop.png"))

            page.click('button[data-sim-tab="KINEMATICS"]')
            page.wait_for_selector("#simKinematics", timeout=5000)
            page.click('button[data-sim-tab="QUADRATIC"]')
            page.wait_for_selector("#simQuadratic", timeout=5000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_concept_lab_quadratic_desktop.png"))

            # 4. PYQ Workspace -> Verified Practice -> Submit -> Concept Performance Map
            page.evaluate("() => window.navigate('student/pyqs')")
            page.wait_for_selector("#pyqWorkspaceContainer", timeout=10000)
            page.wait_for_selector("text=Partially Verified", timeout=10000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "04_pyq_workspace_desktop.png"))

            page.click('button[data-pyq-start="NEET_2021_M4"][data-pyq-sim="false"]')
            page.wait_for_selector("#examCbtContainer", timeout=10000)
            page.click('input[data-exam-option="true"][value="A"]')
            page.click("#btnExamSaveNext")
            page.wait_for_selector('#examSaveIndicator[data-save-status="SAVED"]', timeout=5000)
            page.click("#btnOpenSubmitConfirm")
            page.click("#btnConfirmFinalSubmit")
            page.wait_for_selector("#examResultsContainer", timeout=10000)

            page.evaluate("() => window.navigate('student/knowledge')")
            page.wait_for_selector("#conceptPerformanceMapContainer", timeout=10000)
            page.click("#cpmViewList")
            page.wait_for_selector("table[aria-label='Accessible Concept Performance Table']", timeout=5000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "05_concept_map_list_desktop.png"))

            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "06_concept_map_mobile.png"))

            browser.close()
            print(f"SPRINT3_E2E_PASSED screenshots={SCREENSHOT_DIR}")
    finally:
        if vite_proc is not None:
            vite_proc.terminate()
        if uvicorn_proc is not None:
            uvicorn_proc.terminate()


if __name__ == "__main__":
    run_browser_e2e()
