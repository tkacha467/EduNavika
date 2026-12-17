"""
Sprint 7D Playwright E2E — Live Teacher Dashboard & Institutional Experience:
Login (Teacher) -> Cohort Selectors -> Live Observed Metrics & Concept Performance ->
Student Directory & Drill-Down -> Institution Switch (Unassessed N/A) ->
Desktop (1440x900), Tablet (768x1024), Mobile (390x844) Zero Horizontal Overflow.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from datetime import date, datetime, timedelta, timezone

from alembic import command
from alembic.config import Config
from playwright.sync_api import sync_playwright
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.competitive_models import CompetitiveAssessmentResponse, CompetitiveAssessmentSession
from backend.app.models.core_models import StudentProfile, TeacherProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.institutional_models import (
    AcademicYear,
    ClassSection,
    Institution,
    InstitutionMembership,
    StudentEnrollment,
    TeacherAssignment,
)

SCREENSHOT_DIR = os.path.join(ROOT, "data", "processed", "reports", "sprint7d_e2e_screenshots")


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


def _assert_no_horizontal_overflow(page, label: str) -> None:
    overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    assert overflow <= 2, f"Horizontal overflow detected at {label}: {overflow}px"


def _seed_sprint7d_db(db_path: str) -> tuple[str, str]:
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    cfg = Config(os.path.join(ROOT, "backend", "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    command.upgrade(cfg, "head")

    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Session = sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    db = Session()

    now = datetime.now(timezone.utc)
    teacher_email = f"teacher_{uuid.uuid4().hex[:6]}@example.com"
    teacher_pw = "StrongTeacher!234"

    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Standard 10", is_active=True)
    db.add(std10)
    db.flush()
    subj_sci = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science", code="SCI-10-S7D", is_active=True)
    db.add(subj_sci)
    db.flush()
    ch = Chapter(id=str(uuid.uuid4()), subject_id=subj_sci.id, chapter_number=1, title="Chemical Reactions", is_active=True)
    db.add(ch)
    db.flush()
    top = Topic(id=str(uuid.uuid4()), chapter_id=ch.id, topic_order=1, title="Balancing Equations", is_active=True)
    db.add(top)
    db.flush()

    q1 = MCQQuestion(
        id=str(uuid.uuid4()),
        topic_id=top.id,
        question_text="Which law governs balancing of chemical equations?",
        option_a="Law of Conservation of Mass",
        option_b="Law of Gravitation",
        option_c="Ohm's Law",
        option_d="Boyle's Law",
        correct_option=OptionKey.A,
        difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.PUBLISHED,
        explanation="Mass of reactants equals mass of products.",
    )
    db.add(q1)
    db.flush()

    teacher = User(
        id=str(uuid.uuid4()),
        email=teacher_email,
        name="Prof. Sprint7D",
        hashed_password=get_password_hash(teacher_pw),
        role=UserRole.TEACHER,
        is_active=True,
    )
    student = User(
        id=str(uuid.uuid4()),
        email=f"stu_{uuid.uuid4().hex[:6]}@example.com",
        name="Aarav Student",
        hashed_password=get_password_hash(teacher_pw),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db.add_all([teacher, student])
    db.flush()

    tp = TeacherProfile(id=str(uuid.uuid4()), user_id=teacher.id, employee_id=f"EMP-{uuid.uuid4().hex[:5]}")
    sp = StudentProfile(
        id=str(uuid.uuid4()),
        user_id=student.id,
        standard_id=std10.id,
    )
    db.add_all([tp, sp])
    db.flush()

    # Institution 1: Alpha Science Academy (assessed student)
    inst1 = Institution(id=str(uuid.uuid4()), name="Alpha Science Academy", code="ALPHA-S7D", board="NCERT", is_active=True)
    db.add(inst1)
    db.flush()
    ay1 = AcademicYear(
        id=str(uuid.uuid4()),
        institution_id=inst1.id,
        label="2026-27",
        starts_on=date(2026, 1, 1),
        ends_on=date(2027, 12, 31),
        is_current=True,
        is_active=True,
    )
    db.add(ay1)
    db.flush()
    sec1 = ClassSection(
        id=str(uuid.uuid4()),
        institution_id=inst1.id,
        academic_year_id=ay1.id,
        standard_id=std10.id,
        name="Section A",
        is_active=True,
    )
    db.add(sec1)
    db.flush()
    db.add(
        InstitutionMembership(
            id=str(uuid.uuid4()),
            institution_id=inst1.id,
            user_id=teacher.id,
            institutional_role="TEACHER",
            is_active=True,
        )
    )
    db.add(
        TeacherAssignment(
            id=str(uuid.uuid4()),
            institution_id=inst1.id,
            section_id=sec1.id,
            subject_id=subj_sci.id,
            teacher_id=tp.id,
            assignment_role="PRIMARY",
            is_active=True,
        )
    )
    db.add(
        StudentEnrollment(
            id=str(uuid.uuid4()),
            institution_id=inst1.id,
            academic_year_id=ay1.id,
            section_id=sec1.id,
            student_id=sp.id,
            roll_number="R-101",
            status="ACTIVE",
            enrolled_at=now - timedelta(days=2),
        )
    )

    sess = CompetitiveAssessmentSession(
        id=str(uuid.uuid4()),
        student_id=sp.id,
        exam_code="GENERAL",
        mode="PRACTICE",
        started_at=now - timedelta(hours=3),
        expires_at=now - timedelta(hours=2),
        duration_seconds=900,
        status="SUBMITTED",
        question_snapshot=[
            {
                "question_id": q1.id,
                "topic_id": top.id,
                "question_type": "SCQ",
                "question_text": q1.question_text,
                "subject_name": "Science",
                "chapter_id": ch.id,
                "chapter_title": ch.title,
                "topic_title": top.title,
                "_correct_options": ["A"],
            }
        ],
        submission_payload={"submitted_at": (now - timedelta(hours=2)).isoformat()},
    )
    db.add(sess)
    db.flush()
    db.add(
        CompetitiveAssessmentResponse(
            session_id=sess.id,
            question_id=q1.id,
            question_order=1,
            selected_options=["A"],
            status="ANSWERED",
        )
    )

    # Institution 2: Beta Prep (unassessed cohort -> N/A)
    inst2 = Institution(id=str(uuid.uuid4()), name="Beta Prep", code="BETA-S7D", board="GSEB", is_active=True)
    db.add(inst2)
    db.flush()
    ay2 = AcademicYear(
        id=str(uuid.uuid4()),
        institution_id=inst2.id,
        label="2026-27",
        starts_on=date(2026, 1, 1),
        ends_on=date(2027, 12, 31),
        is_current=True,
        is_active=True,
    )
    db.add(ay2)
    db.flush()
    sec2 = ClassSection(
        id=str(uuid.uuid4()),
        institution_id=inst2.id,
        academic_year_id=ay2.id,
        standard_id=std10.id,
        name="Section B",
        is_active=True,
    )
    db.add(sec2)
    db.flush()
    db.add(
        InstitutionMembership(
            id=str(uuid.uuid4()),
            institution_id=inst2.id,
            user_id=teacher.id,
            institutional_role="TEACHER",
            is_active=True,
        )
    )
    db.add(
        TeacherAssignment(
            id=str(uuid.uuid4()),
            institution_id=inst2.id,
            section_id=sec2.id,
            subject_id=subj_sci.id,
            teacher_id=tp.id,
            assignment_role="PRIMARY",
            is_active=True,
        )
    )

    db.commit()
    db.close()
    eng.dispose()
    return teacher_email, teacher_pw


def main() -> None:
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    backend_port = 8001
    frontend_port = 3000

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = os.path.join(tmpdir, "sprint7d_e2e.db")
        teacher_email, teacher_pw = _seed_sprint7d_db(db_path)

        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path}"
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "sprint7d_e2e_secret_key_for_local_validation_only_32chars"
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

                page.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                page.wait_for_selector("#loginEmail")
                page.fill("#loginEmail", teacher_email)
                page.fill("#loginPassword", teacher_pw)
                page.click("#btnSubmitLogin", no_wait_after=True)

                page.wait_for_selector("#td-inst-select", timeout=12000)
                page.wait_for_selector("text=Balancing Equations", timeout=10000)
                body_text = page.inner_text("body")
                assert "100%" in body_text
                assert "R-101" in body_text
                assert "SCIENTIFIC_ML_PREDICTIONS: NOT_READY" in body_text

                page.click("[data-td-inspect-student]", no_wait_after=True)
                page.wait_for_selector("[data-testid='td-drilldown-panel']", timeout=10000)
                drill_text = page.inner_text("[data-testid='td-drilldown-panel']")
                assert "Student Drill-Down" in drill_text
                assert "Model status: NOT_READY" in drill_text

                _assert_no_horizontal_overflow(page, "Desktop 1440x900")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_teacher_desktop_drilldown.png"), full_page=True)

                # Switch institution to Beta Prep (unassessed -> N/A)
                beta_val = page.eval_on_selector(
                    "#td-inst-select",
                    "sel => Array.from(sel.options).find(o => o.text.includes('Beta Prep'))?.value || ''",
                )
                assert beta_val, "Beta Prep institution option missing"
                page.select_option("#td-inst-select", beta_val)
                page.wait_for_selector("text=N/A", timeout=10000)

                page.set_viewport_size({"width": 768, "height": 1024})
                page.wait_for_timeout(400)
                _assert_no_horizontal_overflow(page, "Tablet 768x1024")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_teacher_tablet.png"), full_page=True)

                page.set_viewport_size({"width": 390, "height": 844})
                page.wait_for_timeout(400)
                _assert_no_horizontal_overflow(page, "Mobile 390x844")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_teacher_mobile.png"), full_page=True)

                browser.close()
                print("SPRINT 7D PLAYWRIGHT TEACHER E2E: PASS")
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
