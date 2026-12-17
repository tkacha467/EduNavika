"""
Sprint 7F Integrated Playwright Browser Validation:
Teacher Dashboard -> Individual & Classroom Interventions -> Logout ->
Student Login -> Evidence-Gated Completion Rejection -> Eligible Chapter Exam ->
Verified Completion -> Teacher Re-login Progress Update -> Desktop / Tablet / Mobile.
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

SCREENSHOT_DIR = os.path.join(ROOT, "data", "processed", "reports", "sprint7f_e2e_screenshots")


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
    t_email = f"teacher_{uuid.uuid4().hex[:6]}@example.com"
    s1_email = f"student1_{uuid.uuid4().hex[:6]}@example.com"

    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Standard 10", is_active=True)
    db.add(std10)
    db.flush()
    subj = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science", code="SCI-10-S7F", is_active=True)
    db.add(subj)
    db.flush()
    ch = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Chemical Reactions", is_active=True)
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
        status=QuestionStatus.APPROVED,
        explanation="Mass of reactants equals mass of products.",
    )
    q2 = MCQQuestion(
        id=str(uuid.uuid4()),
        topic_id=top.id,
        question_text="In a balanced chemical equation, total atoms of each element on both sides are:",
        option_a="Equal",
        option_b="Doubled",
        option_c="Halved",
        option_d="Zero",
        correct_option=OptionKey.A,
        difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.APPROVED,
        explanation="Conservation of mass requires equal atom counts.",
    )
    db.add_all([q1, q2])
    db.flush()

    t_u = User(id=str(uuid.uuid4()), email=t_email, name="Prof. S7F", hashed_password=get_password_hash(pw), role=UserRole.TEACHER, is_active=True)
    s1_u = User(id=str(uuid.uuid4()), email=s1_email, name="Student One", hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
    s2_u = User(id=str(uuid.uuid4()), email=f"student2_{uuid.uuid4().hex[:6]}@example.com", name="Student Two", hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
    db.add_all([t_u, s1_u, s2_u])
    db.flush()

    tp = TeacherProfile(id=str(uuid.uuid4()), user_id=t_u.id, employee_id=f"EMP-{uuid.uuid4().hex[:5]}")
    sp1 = StudentProfile(id=str(uuid.uuid4()), user_id=s1_u.id, standard_id=std10.id)
    sp2 = StudentProfile(id=str(uuid.uuid4()), user_id=s2_u.id, standard_id=std10.id)
    db.add_all([tp, sp1, sp2])
    db.flush()

    inst = Institution(id=str(uuid.uuid4()), name="Alpha Science Academy", code="ALPHA-S7F", board="NCERT", is_active=True)
    db.add(inst)
    db.flush()
    ay = AcademicYear(id=str(uuid.uuid4()), institution_id=inst.id, label="2026-27", starts_on=date(2026, 1, 1), ends_on=date(2027, 12, 31), is_current=True, is_active=True)
    db.add(ay)
    db.flush()
    sec = ClassSection(id=str(uuid.uuid4()), institution_id=inst.id, academic_year_id=ay.id, standard_id=std10.id, name="Section A", is_active=True)
    db.add(sec)
    db.flush()

    db.add_all([
        InstitutionMembership(id=str(uuid.uuid4()), institution_id=inst.id, user_id=t_u.id, institutional_role="TEACHER", is_active=True),
        TeacherAssignment(id=str(uuid.uuid4()), institution_id=inst.id, section_id=sec.id, subject_id=subj.id, teacher_id=tp.id, assignment_role="PRIMARY", is_active=True),
        StudentEnrollment(id=str(uuid.uuid4()), institution_id=inst.id, academic_year_id=ay.id, section_id=sec.id, student_id=sp1.id, roll_number="R-101", status="ACTIVE", enrolled_at=now - timedelta(days=2)),
        StudentEnrollment(id=str(uuid.uuid4()), institution_id=inst.id, academic_year_id=ay.id, section_id=sec.id, student_id=sp2.id, roll_number="R-102", status="ACTIVE", enrolled_at=now - timedelta(days=2)),
    ])

    sess = CompetitiveAssessmentSession(
        id=str(uuid.uuid4()),
        student_id=sp1.id,
        exam_code="GENERAL",
        mode="PRACTICE",
        started_at=now - timedelta(hours=3),
        expires_at=now - timedelta(hours=2),
        duration_seconds=900,
        status="SUBMITTED",
        question_snapshot=[{
            "question_id": q1.id,
            "topic_id": top.id,
            "question_type": "SCQ",
            "question_text": q1.question_text,
            "subject_name": "Science",
            "chapter_id": ch.id,
            "chapter_title": ch.title,
            "topic_title": top.title,
            "_correct_options": ["A"],
        }],
        submission_payload={"submitted_at": (now - timedelta(hours=2)).isoformat()},
    )
    db.add(sess)
    db.flush()
    db.add(CompetitiveAssessmentResponse(session_id=sess.id, question_id=q1.id, question_order=1, selected_options=["B"], status="ANSWERED"))

    db.commit()
    db.close()
    eng.dispose()
    return t_email, s1_email, pw


def main() -> None:
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    backend_port = 8001
    frontend_port = 3000

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = os.path.join(tmpdir, "sprint7f_e2e.db")
        t_email, s1_email, pw = _seed_db(db_path)

        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path}"
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "sprint7f_e2e_secret_key_for_local_validation_only_32chars"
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

                # 1. Teacher login -> dashboard
                page.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                page.wait_for_selector("#loginEmail")
                page.fill("#loginEmail", t_email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                page.wait_for_selector("text=Balancing Equations", timeout=12000)
                page.wait_for_selector("#td-int-submit:not([disabled])", timeout=12000)
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_teacher_dashboard.png"), full_page=True)

                # 2. Individual intervention + Classroom intervention
                page.fill("#td-int-reason", "Individual practice check")
                page.click("#td-int-submit", no_wait_after=True)
                page.wait_for_selector("text=Assigned 1 intervention", timeout=10000)

                page.select_option("#td-int-scope", "CLASSROOM")
                page.select_option("#td-int-kind", "REVISION_ASSIGNMENT")
                page.fill("#td-int-reason", "Classroom revision check")
                page.click("#td-int-submit", no_wait_after=True)
                page.wait_for_selector("text=Assigned 2 intervention", timeout=10000)
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_teacher_interventions_created.png"), full_page=True)

                # 3. Switch to Student 1
                page.click("#btnAppLogout", no_wait_after=True)
                page.wait_for_selector("#loginEmail", timeout=10000)
                page.fill("#loginEmail", s1_email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)

                page.wait_for_selector("[data-testid='student-teacher-assigned-card']", timeout=12000)
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_student_assigned_activities.png"), full_page=True)

                # 4. Evidence-gated completion rejected before exam
                page.click("[data-stu-complete-intervention]", no_wait_after=True)
                page.wait_for_selector("text=Completion requires evidence", timeout=10000)
                assert page.locator("[data-testid='student-teacher-assigned-card']").is_visible()

                # 5. Open first activity (Practice) -> navigate to Exams -> submit chapter exam -> verify completion
                page.click("[data-stu-open-intervention]", no_wait_after=True)
                page.wait_for_function("() => window.location.hash.includes('student/practice')", timeout=10000)
                page.evaluate("() => window.navigate('student/exams')")
                page.wait_for_selector("#examDashboardContainer", timeout=10000)
                page.wait_for_selector("text=Chemical Reactions", timeout=10000)
                page.fill("#examInputCount", "1")
                page.click("#btnStartChapterExam", no_wait_after=True)
                page.wait_for_selector("#examCbtContainer", timeout=10000)
                page.click('input[data-exam-option="true"][value="A"]')
                page.click("#btnExamSaveNext", no_wait_after=True)
                page.wait_for_selector('#examSaveIndicator[data-save-status="SAVED"]', timeout=10000)
                page.click("#btnOpenSubmitConfirm", no_wait_after=True)
                page.click("#btnConfirmFinalSubmit", no_wait_after=True)
                page.wait_for_selector("#examResultsContainer", timeout=10000)

                page.evaluate("() => window.navigate('student/dashboard')")
                page.wait_for_selector("[data-testid='student-teacher-assigned-card']", timeout=12000)
                page.click("[data-stu-complete-intervention]", no_wait_after=True)
                page.wait_for_selector("text=Assignment completed", timeout=10000)
                page.wait_for_timeout(400)
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "04_student_completed.png"), full_page=True)

                # 6. Switch back to Teacher -> verify updated Completed: 1 progress
                page.click("#btnAppLogout", no_wait_after=True)
                page.wait_for_selector("#loginEmail", timeout=10000)
                page.fill("#loginEmail", t_email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                page.wait_for_selector("text=Completed: 1", timeout=12000)
                _assert_no_horizontal_overflow(page, "Desktop 1440x900")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "05_teacher_progress_updated.png"), full_page=True)

                # 7. Tablet & Mobile layout checks
                page.set_viewport_size({"width": 768, "height": 1024})
                page.wait_for_timeout(400)
                _assert_no_horizontal_overflow(page, "Tablet 768x1024")

                page.set_viewport_size({"width": 390, "height": 844})
                page.wait_for_timeout(400)
                _assert_no_horizontal_overflow(page, "Mobile 390x844")
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, "06_teacher_mobile.png"), full_page=True)

                browser.close()
                print("SPRINT 7F INTEGRATED PLAYWRIGHT E2E: PASS")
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
