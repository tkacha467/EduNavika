"""
Sprint 9F Integrated Playwright E2E (TEST_ONLY disposable database):
Reviewer inspection -> authorized test-fixture publication -> student dashboard &
study planner -> student lesson -> revision view, with teacher intervention integration.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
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
SCREENSHOT_DIR = REPO_ROOT / "data" / "processed" / "reports" / "sprint9f_e2e_screenshots"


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
        db_path = Path(tmpdir) / "sprint9f_e2e.db"
        db_url = f"sqlite:///{db_path.as_posix()}"
        os.environ["DATABASE_URL"] = db_url

        cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
        command.upgrade(cfg, "head")

        from backend.app.core.security import get_password_hash
        from backend.app.domain.enums import (
            ContentType,
            OptionKey,
            QuestionDifficulty,
            QuestionStatus,
            RevisionCompletionState,
            TeacherActionType,
            UserRole,
        )
        from backend.app.models.adaptive_models import RevisionPlan, TeacherAction
        from backend.app.models.assessment_models import MCQQuestion
        from backend.app.models.core_models import StudentProfile, TeacherProfile, User
        from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
        from backend.app.models.institutional_models import (
            AcademicYear,
            ClassSection,
            Institution,
            InstitutionMembership,
            StudentEnrollment,
            TeacherAssignment,
        )

        eng = create_engine(db_url, connect_args={"check_same_thread": False})
        Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
        pw = "TestPass123!"
        rev_email = f"rev9f_{uuid.uuid4().hex[:5]}@example.com"
        stu_email = f"stu9f_{uuid.uuid4().hex[:5]}@example.com"
        tea_email = f"tea9f_{uuid.uuid4().hex[:5]}@example.com"

        with Sess() as db:
            std = Standard(grade_number=10, name="Std 10 9F", is_active=True)
            db.add(std)
            db.flush()
            subj = Subject(standard_id=std.id, name="Science", code="SCI-9F", is_active=True)
            db.add(subj)
            db.flush()
            ch = Chapter(subject_id=subj.id, chapter_number=1, title="Light - Reflection and Refraction", is_active=True)
            db.add(ch)
            db.flush()
            top = Topic(chapter_id=ch.id, topic_order=1, title="Reflection of Light", is_active=True)
            db.add(top)
            db.flush()

            rev_user = User(id=str(uuid.uuid4()), name="Reviewer 9F", email=rev_email, hashed_password=get_password_hash(pw), role=UserRole.REVIEWER, is_active=True)
            stu_user = User(id=str(uuid.uuid4()), name="Student 9F", email=stu_email, hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
            tea_user = User(id=str(uuid.uuid4()), name="Teacher 9F", email=tea_email, hashed_password=get_password_hash(pw), role=UserRole.TEACHER, is_active=True)
            db.add_all([rev_user, stu_user, tea_user])
            db.flush()

            sp = StudentProfile(id=str(uuid.uuid4()), user_id=stu_user.id, standard_id=std.id, preferred_language="en")
            tp = TeacherProfile(id=str(uuid.uuid4()), user_id=tea_user.id, employee_id="T9F-01")
            db.add_all([sp, tp])
            db.flush()

            # Authorized test-fixture published content (never auto-approved in production)
            db.add(
                LearningContent(
                    id=str(uuid.uuid4()),
                    topic_id=top.id,
                    content_type=ContentType.TEXT,
                    title="Laws of Reflection (TEST_ONLY)",
                    content_text="Angle of incidence equals angle of reflection in the same plane.",
                    content_metadata={"academic_review": {"status": "HUMAN_APPROVED", "purpose_eligibility": {"student_learning": True}}},
                )
            )
            db.add(
                MCQQuestion(
                    id=str(uuid.uuid4()),
                    topic_id=top.id,
                    question_text="TEST_ONLY: If angle of incidence is 35 deg, angle of reflection is?",
                    option_a="35 deg",
                    option_b="55 deg",
                    option_c="70 deg",
                    option_d="90 deg",
                    correct_option=OptionKey.A,
                    explanation="i = r.",
                    difficulty=QuestionDifficulty.EASY,
                    status=QuestionStatus.APPROVED,
                    language="en",
                    formal_assessment_eligible=True,
                )
            )

            now = datetime.now(timezone.utc)
            db.add(
                RevisionPlan(
                    id=str(uuid.uuid4()),
                    student_id=sp.id,
                    topic_id=top.id,
                    recommended_revision_at=now - timedelta(hours=2),
                    completion_state=RevisionCompletionState.PENDING,
                )
            )

            inst = Institution(code="INST9F", name="9F Demo School", board="NCERT", is_active=True)
            db.add(inst)
            db.flush()
            ay = AcademicYear(institution_id=inst.id, label="2026-27", starts_on=now.date(), ends_on=(now + timedelta(days=365)).date(), is_current=True, is_active=True)
            db.add(ay)
            db.flush()
            sec = ClassSection(institution_id=inst.id, academic_year_id=ay.id, standard_id=std.id, name="10-A", is_active=True)
            db.add(sec)
            db.flush()
            db.add(InstitutionMembership(institution_id=inst.id, user_id=tea_user.id, institutional_role="TEACHER", is_active=True))
            db.add(TeacherAssignment(institution_id=inst.id, section_id=sec.id, teacher_id=tp.id, subject_id=subj.id, is_active=True))
            db.add(StudentEnrollment(institution_id=inst.id, academic_year_id=ay.id, section_id=sec.id, student_id=sp.id, status="ACTIVE"))
            db.add(
                TeacherAction(
                    id=str(uuid.uuid4()),
                    teacher_id=tp.id,
                    student_id=sp.id,
                    institution_id=inst.id,
                    academic_year_id=ay.id,
                    section_id=sec.id,
                    subject_id=subj.id,
                    topic_id=top.id,
                    action_type=TeacherActionType.ASSIGN_PRACTICE,
                    intervention_kind="TARGETED_PRACTICE",
                    note="Practice reflection problems",
                    status="ASSIGNED",
                )
            )
            db.commit()
        eng.dispose()

        env = os.environ.copy()
        env["DATABASE_URL"] = db_url
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "sprint9f_e2e_secret_key_for_local_validation_only_32chars"
        env["ALLOW_DEMO_MODE"] = "false"
        env["EDUNAVIKA_DISABLE_RATE_LIMIT"] = "true"
        env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"

        backend_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(backend_port)],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        frontend_proc = subprocess.Popen(
            ["npm.cmd", "--prefix", str(REPO_ROOT / "frontend"), "run", "dev", "--", "--port", str(frontend_port), "--strictPort"],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        try:
            _wait_http(f"http://127.0.0.1:{backend_port}/health")
            _wait_http(f"http://127.0.0.1:{frontend_port}/")

            with sync_playwright() as p:
                try:
                    browser = p.chromium.launch(headless=True)
                except Exception:
                    browser = p.chromium.launch(channel="chrome", headless=True)
                # 1. Reviewer inspection (isolated browser context)
                rev_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                rev_page = rev_ctx.new_page()
                rev_page.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                rev_page.wait_for_selector("#loginEmail", timeout=12000)
                rev_page.fill("#loginEmail", rev_email)
                rev_page.fill("#loginPassword", pw)
                rev_page.click("#btnSubmitLogin", no_wait_after=True)
                rev_page.wait_for_selector("#btnAppLogout", timeout=12000)
                rev_page.goto(f"http://127.0.0.1:{frontend_port}/#/reviewer/queue", wait_until="domcontentloaded")
                rev_page.wait_for_timeout(1200)
                rev_page.screenshot(path=str(SCREENSHOT_DIR / "01_reviewer_queue_9f.png"), full_page=True)
                rev_ctx.close()

                # 2. Student dashboard + study planner + intervention integration (fresh browser context)
                stu_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                page = stu_ctx.new_page()
                page.on("pageerror", lambda e: print(f"[PAGEERROR] {e}"))
                page.on("console", lambda m: print(f"[CONSOLE {m.type}] {m.text}") if m.type == "error" else None)
                page.on("response", lambda r: print(f"[API {r.status}] {r.url}") if "/api/" in r.url else None)
                page.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="networkidle")
                page.wait_for_selector("#loginEmail", timeout=12000)
                page.fill("#loginEmail", stu_email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                try:
                    page.wait_for_selector("#btnAppLogout", timeout=15000)
                except Exception:
                    btn_txt = page.locator("#btnSubmitLogin").inner_text() if page.locator("#btnSubmitLogin").count() else "missing"
                    alert_txt = page.locator("#loginAlertBox").inner_text() if page.locator("#loginAlertBox").count() else "none"
                    print(f"[DEBUG] url={page.url} btn={btn_txt!r} alert={alert_txt!r}")
                    raise
                page.goto(f"http://127.0.0.1:{frontend_port}/#/student/dashboard", wait_until="domcontentloaded")
                page.wait_for_selector("#student-study-planner-card", timeout=12000)
                page.wait_for_selector("text=Scientific ML Predictions: NOT_READY", timeout=10000)
                page.select_option("#studyPlannerBudgetSelect", "30")
                page.wait_for_selector("text=7-day observed activity", timeout=10000)
                page.screenshot(path=str(SCREENSHOT_DIR / "02_student_dashboard_9f.png"), full_page=True)

                # 3. Student learning workspace
                page.goto(f"http://127.0.0.1:{frontend_port}/#/student/learn", wait_until="domcontentloaded")
                page.wait_for_timeout(1200)
                page.screenshot(path=str(SCREENSHOT_DIR / "03_student_learn_9f.png"), full_page=True)

                # 4. Student revision queue
                page.goto(f"http://127.0.0.1:{frontend_port}/#/student/revision", wait_until="domcontentloaded")
                page.wait_for_timeout(1200)
                page.screenshot(path=str(SCREENSHOT_DIR / "04_student_revision_9f.png"), full_page=True)

                stu_ctx.close()
                browser.close()
                print("SPRINT 9F INTEGRATED PLAYWRIGHT E2E: PASS")
        except Exception:
            backend_proc.terminate()
            try:
                out, _ = backend_proc.communicate(timeout=3)
                print("[BACKEND LOG TAIL]\n" + out.decode("utf-8", errors="replace")[-1500:])
            except Exception:
                pass
            raise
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
