"""
Sprint 8D Playwright Browser Validation:
Academic Reviewer (Research MCQ Queue + Version-Bound Formal Approval) ->
Student (Longitudinal Knowledge Checkpoints R1 Lifecycle).
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from datetime import datetime, timezone

from alembic import command
from alembic.config import Config
from playwright.sync_api import sync_playwright
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import ContentType, OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic

SCREENSHOT_DIR = os.path.join(ROOT, "data", "processed", "reports", "sprint8d_e2e_screenshots")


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


def _seed_db(db_path: str) -> tuple[str, str, str]:
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    cfg = Config(os.path.join(ROOT, "backend", "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    command.upgrade(cfg, "head")

    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Session = sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    db = Session()

    now = datetime.now(timezone.utc)
    pw = "StrongPass!234"
    rev_email = f"rev8d_{uuid.uuid4().hex[:6]}@example.com"
    stu_email = f"stu8d_{uuid.uuid4().hex[:6]}@example.com"

    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Standard 10", is_active=True)
    db.add(std10)
    db.flush()
    subj = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science", code="SCI-10-S8D", is_active=True)
    db.add(subj)
    db.flush()
    ch = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Chemical Reactions", is_active=True)
    db.add(ch)
    db.flush()
    top = Topic(id=str(uuid.uuid4()), chapter_id=ch.id, topic_order=1, title="Balancing Equations", is_active=True)
    db.add(top)
    db.flush()

    lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=top.id,
        title="Conservation of Mass",
        content_type=ContentType.EXPLANATION,
        content_text="Mass of reactants equals mass of products.",
    )
    db.add(lc)
    db.flush()

    rev_u = User(id=str(uuid.uuid4()), email=rev_email, name="Reviewer 8D", hashed_password=get_password_hash(pw), role=UserRole.REVIEWER, is_active=True)
    stu_u = User(id=str(uuid.uuid4()), email=stu_email, name="Student 8D", hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
    db.add_all([rev_u, stu_u])
    db.flush()
    db.add(StudentProfile(id=str(uuid.uuid4()), user_id=stu_u.id, standard_id=std10.id))

    # 1 DRAFT MCQ candidate for reviewer approval + 6 APPROVED items for LEARNING_PRACTICE R1
    db.add(
        MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=top.id,
            source_content_id=lc.id,
            question_text="8D Reviewer Queue Candidate: Which law governs balancing?",
            option_a="Law of Conservation of Mass",
            option_b="Boyle's Law",
            option_c="Ohm's Law",
            option_d="Hooke's Law",
            correct_option=OptionKey.A,
            explanation="Atoms are conserved.",
            difficulty=QuestionDifficulty.EASY,
            status=QuestionStatus.DRAFT,
            language="en",
            generation_version="pilot-bank-v2.0:R1_DIAGNOSTIC:item-1",
            formal_assessment_eligible=False,
        )
    )
    for i in range(6):
        db.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=top.id,
                source_content_id=lc.id,
                question_text=f"8D Checkpoint Q{i+1}: Which statement holds for balanced equations?",
                option_a="Equal atoms on both sides",
                option_b="More product mass",
                option_c="No reactants needed",
                option_d="Catalyst consumed",
                correct_option=OptionKey.A,
                explanation="Atoms are conserved.",
                difficulty=QuestionDifficulty.EASY,
                status=QuestionStatus.APPROVED,
                language="en",
                formal_assessment_eligible=True,
                reviewer_id=rev_u.id,
                reviewed_at=now,
            )
        )

    db.commit()
    db.close()
    eng.dispose()
    return rev_email, stu_email, pw


def main() -> None:
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    backend_port = 8001
    frontend_port = 3000

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = os.path.join(tmpdir, "sprint8d_e2e.db")
        rev_email, stu_email, pw = _seed_db(db_path)

        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path}"
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "sprint8d_e2e_secret_key_for_local_validation_only_32chars"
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

            with sync_playwright() as p:
                try:
                    browser = p.chromium.launch(headless=True)
                except Exception:
                    browser = p.chromium.launch(channel="chrome", headless=True)
                context = browser.new_context(viewport={"width": 1440, "height": 900})
                context.set_default_timeout(12000)
                page = context.new_page()

                # 1. Academic Reviewer approves Research MCQ Candidate
                page.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                page.wait_for_selector("#loginEmail")
                page.fill("#loginEmail", rev_email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                page.wait_for_selector("#btnAppLogout", timeout=12000)
                page.goto(f"http://127.0.0.1:{frontend_port}/#/teacher/review", wait_until="domcontentloaded")
                page.wait_for_selector("text=Research MCQ Candidates", timeout=12000)
                page.wait_for_selector("text=8D Reviewer Queue Candidate", timeout=10000)
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_reviewer_mcq_queue.png"), full_page=True)
                page.click('button[data-mcq-decision="APPROVE"][data-mcq-formal="true"]', no_wait_after=True)
                page.wait_for_selector("text=No pending DRAFT MCQ candidates", timeout=10000)

                # 2. Student logs in -> Knowledge Checkpoints -> starts LEARNING_PRACTICE cycle & R1
                page.click("#btnAppLogout", no_wait_after=True)
                page.wait_for_selector("#loginEmail", timeout=10000)
                page.fill("#loginEmail", stu_email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                page.wait_for_selector("#kc-mode-select", timeout=12000)
                page.select_option("#kc-mode-select", "LEARNING_PRACTICE")
                page.click("#kc-start-cycle-btn", no_wait_after=True)
                page.wait_for_selector("text=R1", timeout=10000)
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_student_checkpoints_r1.png"), full_page=True)

                browser.close()
                print("SPRINT 8D PLAYWRIGHT RESEARCH & REVIEWER E2E: PASS")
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
