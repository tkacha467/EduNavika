"""
EI-5C Bounded Browser Workflow (disposable TEST_ONLY database):
Student logs in -> submits a practice attempt -> verifies recorded LearningEvent ->
verifies updated GET /api/v1/students/me/learning-profile reflects server-scored accuracy
with forgetting_forecast.status == 'NOT_READY'.
"""

from __future__ import annotations

import json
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
    backend_port = _free_port(8001)
    frontend_port = _free_port(3000)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = Path(tmpdir) / "ei5c_e2e.db"
        db_url = f"sqlite:///{db_path.as_posix()}"
        os.environ["DATABASE_URL"] = db_url
        command.upgrade(Config(str(REPO_ROOT / "backend" / "alembic.ini")), "head")

        from backend.app.core.security import get_password_hash
        from backend.app.domain.enums import (
            ContentType,
            OptionKey,
            QuestionDifficulty,
            QuestionStatus,
            UserRole,
        )
        from backend.app.models.assessment_models import MCQQuestion
        from backend.app.models.core_models import StudentProfile, User
        from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic

        eng = create_engine(db_url, connect_args={"check_same_thread": False})
        Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
        pw = "TestPass123!"
        stu_email = f"ei5c_{uuid.uuid4().hex[:5]}@example.com"

        with Sess() as db:
            std11 = Standard(grade_number=11, name="Std 11 Science EI5C", is_active=True)
            db.add(std11)
            db.flush()
            phy = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
            db.add(phy)
            db.flush()
            ch = Chapter(subject_id=phy.id, chapter_number=2, title="Motion in a Straight Line", is_active=True)
            db.add(ch)
            db.flush()
            topic = Topic(chapter_id=ch.id, topic_order=1, title="Kinematic Equations", is_active=True)
            db.add(topic)
            db.flush()
            db.add(LearningContent(id=str(uuid.uuid4()), topic_id=topic.id, content_type=ContentType.TEXT, title="Kinematics", content_text="v = u + at"))
            mcq = MCQQuestion(
                id=str(uuid.uuid4()), topic_id=topic.id,
                question_text="With u=0, a=2 m/s², t=3 s, what is v?",
                option_a="6 m/s", option_b="4 m/s", option_c="8 m/s", option_d="12 m/s",
                correct_option=OptionKey.A, explanation="v = u + at = 6 m/s.",
                difficulty=QuestionDifficulty.EASY, status=QuestionStatus.APPROVED,
                language="en", formal_assessment_eligible=True,
            )
            stu_user = User(id=str(uuid.uuid4()), name="Student EI5C", email=stu_email, hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
            db.add_all([mcq, stu_user])
            db.flush()
            stu_prof = StudentProfile(id=str(uuid.uuid4()), user_id=stu_user.id, standard_id=std11.id, preferred_language="en")
            db.add(stu_prof)
            db.commit()
            topic_id, mcq_id, phy_code, stu_id = topic.id, mcq.id, phy.code, stu_prof.id
        eng.dispose()

        env = os.environ.copy()
        env["DATABASE_URL"] = db_url
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "ei5c_e2e_secret_key_for_local_validation_only_32chars"
        env["ALLOW_DEMO_MODE"] = "false"
        env["EDUNAVIKA_DISABLE_RATE_LIMIT"] = "true"
        env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"

        backend_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(backend_port)],
            cwd=str(REPO_ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        frontend_proc = subprocess.Popen(
            ["cmd", "/c", "npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", str(frontend_port), "--strictPort"],
            cwd=str(REPO_ROOT / "frontend"), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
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

                # Obtain bearer token from browser session & run practice submission -> learning profile check
                result = page.evaluate(
                    """async ({email, password, studentId, topicId, mcqId, subjectCode}) => {
                        const rLog = await fetch('/api/v1/auth/login', {
                            method: 'POST', credentials: 'include',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ email, password })
                        });
                        const logData = await rLog.json();
                        const tok = logData.access_token || '';
                        const hdrs = { 'Content-Type': 'application/json', Authorization: 'Bearer ' + tok };
                        const rAtt = await fetch('/api/v1/attempts', {
                            method: 'POST', credentials: 'include', headers: hdrs,
                            body: JSON.stringify({ student_id: studentId, topic_id: topicId, mcq_id: mcqId, selected_option: 'A', response_time_ms: 4200, hint_requested: false })
                        });
                        const att = await rAtt.json();
                        const rProf = await fetch(`/api/v1/students/me/learning-profile?subject_id=${encodeURIComponent(subjectCode)}&topic_id=${encodeURIComponent(topicId)}`, {
                            credentials: 'include', headers: hdrs
                        });
                        const prof = await rProf.json();
                        return { attStatus: rAtt.status, att, profStatus: rProf.status, prof };
                    }""",
                    {"email": stu_email, "password": pw, "studentId": stu_id, "topicId": topic_id, "mcqId": mcq_id, "subjectCode": phy_code},
                )
                assert result["attStatus"] == 201, f"Attempt failed: {result}"
                assert result["att"]["is_correct"] is True
                assert result["profStatus"] == 200, f"Profile failed: {result}"
                tp = result["prof"]["topics"][0]
                assert tp["evidence_status"]["evaluative_events_count"] == 1
                assert tp["observed_behaviour"]["accuracy_percent"] == 100.0
                assert tp["observed_behaviour"]["hint_telemetry_available"] is True
                assert tp["observed_behaviour"]["hint_rate"] == 0.0
                assert tp["forgetting_forecast"]["status"] == "NOT_READY"
                print("EI-5C BROWSER TELEMETRY WORKFLOW: PASS", json.dumps({
                    "evaluative_events_count": tp["evidence_status"]["evaluative_events_count"],
                    "accuracy_percent": tp["observed_behaviour"]["accuracy_percent"],
                    "forgetting_forecast": tp["forgetting_forecast"]["status"],
                }))
                browser.close()
        finally:
            frontend_proc.terminate()
            backend_proc.terminate()
            try:
                frontend_proc.wait(timeout=5)
                backend_proc.wait(timeout=5)
            except Exception:
                frontend_proc.kill()
                backend_proc.kill()


if __name__ == "__main__":
    main()
