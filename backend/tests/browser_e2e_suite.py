"""
Phase D.4 Full-Stack Browser End-to-End Validation Suite.
Starts a real FastAPI (uvicorn) backend + real Vite dev server against a
disposable Alembic-initialized synthetic SQLite database and drives headless
Chrome via Playwright across desktop and mobile viewports.
"""
import os
import signal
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
from backend.app.domain.enums import ContentType, OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.models import (
    Chapter,
    Examination,
    ExamPaper,
    LearningContent,
    MCQQuestion,
    Question,
    QuestionOption,
    Standard,
    Subject,
    Topic,
    User,
)

SCREENSHOT_DIR = os.environ.get(
    "EDUNAVIKA_E2E_SCREENSHOTS",
    os.path.join(tempfile.gettempdir(), "edunavika_e2e_screenshots"),
).strip()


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


def _seed_synthetic_db(db_path: str) -> dict:
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    cfg = Config(os.path.join(ROOT, "backend", "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    command.upgrade(cfg, "head")

    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Session = sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    db = Session()

    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Standard 10")
    std11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Class 11")
    db.add_all([std10, std11])
    db.flush()

    subj10 = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science & Technology", code="SCI-10")
    subj11 = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Physics", code="PHYS-11")
    db.add_all([subj10, subj11])
    db.flush()

    chap10 = Chapter(id=str(uuid.uuid4()), subject_id=subj10.id, chapter_number=1, title="Chemical Reactions and Equations")
    chap11 = Chapter(id=str(uuid.uuid4()), subject_id=subj11.id, chapter_number=1, title="Units and Measurements")
    db.add_all([chap10, chap11])
    db.flush()

    topic10 = Topic(id=str(uuid.uuid4()), chapter_id=chap10.id, topic_order=1, title="Chemical Reactions and Equations")
    topic11 = Topic(id=str(uuid.uuid4()), chapter_id=chap11.id, topic_order=1, title="Physical Quantities")
    db.add_all([topic10, topic11])
    db.flush()

    lc11 = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=topic11.id,
        content_type=ContentType.TEXT,
        title="SI Base Units",
        content_text="The SI base unit of electric current is the ampere (A).",
        source_document="Std11_Physics_Ch1.pdf",
        source_page=18,
    )
    db.add(lc11)
    db.flush()

    db.add(Examination(code="JEE_MAIN", name="JEE Main", conducting_body="NTA", is_active=True))
    db.add(
        MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=topic11.id,
            question_text="Which of the following is the SI unit of electric current?",
            option_a="Ampere",
            option_b="Volt",
            option_c="Ohm",
            option_d="Watt",
            correct_option=OptionKey.A,
            explanation="Ampere (A) is the SI base unit of electric current.",
            difficulty=QuestionDifficulty.EASY,
            source_content_id=lc11.id,
            status=QuestionStatus.APPROVED,
            language="en",
            formal_assessment_eligible=True,
        )
    )
    db.flush()

    paper = ExamPaper(
        id=str(uuid.uuid4()),
        exam_code="JEE_MAIN",
        exam_year=2024,
        session_or_shift="Jan Shift 1",
        paper_identifier="JEE_MAIN_2024_E2E",
        total_questions=1,
    )
    db.add(paper)
    db.flush()

    q11 = Question(
        id=str(uuid.uuid4()),
        exam_paper_id=paper.id,
        paper_question_number=1,
        topic_id=topic11.id,
        question_type="SCQ",
        question_text="SI unit of electric current is:",
        correct_answer_raw="A",
        answer_verification_status="VERIFIED",
        rights_status="OWNED_ORIGINAL",
        publish_permission="APPROVED",
        official_status="REGULAR",
        quarantine_status="CLEAN",
        eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
        verification_status="FULLY_VERIFIED",
        evaluation_policy="JEE_MAIN_2025_V1",
        scoring_policy_version="JEE_MAIN_2025_V1",
        content_hash="e2e_hash_1",
    )
    db.add(q11)
    db.flush()
    db.add(QuestionOption(id=str(uuid.uuid4()), question_id=q11.id, option_key="A", option_text="Ampere", is_correct=True, sort_order=0))
    db.add(QuestionOption(id=str(uuid.uuid4()), question_id=q11.id, option_key="B", option_text="Volt", is_correct=False, sort_order=1))

    rev_pw = "ReviewerE2E#2026"
    reviewer = User(
        id=str(uuid.uuid4()),
        name="E2E Reviewer",
        email="reviewer.e2e@edunavika.org",
        hashed_password=get_password_hash(rev_pw),
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db.add(reviewer)
    db.commit()
    ids = {
        "std10_id": std10.id,
        "std11_id": std11.id,
        "topic10_id": topic10.id,
        "topic11_id": topic11.id,
        "paper_id": paper.id,
        "q11_id": q11.id,
        "reviewer_email": "reviewer.e2e@edunavika.org",
        "reviewer_pw": rev_pw,
    }
    db.close()
    eng.dispose()
    return ids


def run_e2e() -> None:
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    fd, db_path = tempfile.mkstemp(suffix=".db", prefix="edunavika_e2e_")
    os.close(fd)
    backend_proc = None
    frontend_proc = None
    try:
        seed_info = _seed_synthetic_db(db_path)

        env = os.environ.copy()
        env["ENV"] = "testing"
        env["DATABASE_URL"] = f"sqlite:///{db_path}"
        env["SECRET_KEY"] = "e2e-ephemeral-secret-key-32-chars-minimum"
        env["VITE_API_PROXY_TARGET"] = "http://127.0.0.1:8000"

        backend_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=(os.name != "nt"),
        )
        frontend_proc = subprocess.Popen(
            "npm run dev -- --host 127.0.0.1 --port 3000",
            cwd=os.path.join(ROOT, "frontend"),
            env=env,
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=(os.name != "nt"),
        )

        _wait_http("http://127.0.0.1:8000/health", timeout=30.0)
        _wait_http("http://127.0.0.1:3000", timeout=30.0)

        console_errors = []
        server_500s = []

        with sync_playwright() as p:
            channel = os.environ.get("EDUNAVIKA_E2E_BROWSER_CHANNEL", "").strip()
            launch_kwargs = {"headless": True}
            if channel:
                launch_kwargs["channel"] = channel
            try:
                browser = p.chromium.launch(**launch_kwargs)
            except Exception:
                # Fallback to system Chrome channel when Playwright-managed Chromium is not preinstalled locally
                browser = p.chromium.launch(channel="chrome", headless=True)
            context = browser.new_context(viewport={"width": 1366, "height": 860})
            page = context.new_page()
            page.on("pageerror", lambda err: console_errors.append(f"pageerror: {err}"))
            page.on("console", lambda msg: console_errors.append(f"console.error: {msg.text}") if msg.type == "error" else None)
            page.on("response", lambda res: server_500s.append(f"{res.status} {res.url}") if res.status >= 500 else None)

            # 1. Public Landing Page (Desktop + Mobile)
            page.goto("http://127.0.0.1:3000/#/landing", wait_until="networkidle")
            page.wait_for_selector("#landingPage")
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_landing_desktop.png"))

            page.set_viewport_size({"width": 375, "height": 812})
            page.wait_for_timeout(250)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_landing_mobile.png"))
            page.set_viewport_size({"width": 1366, "height": 860})

            # 2. Student Registration via UI
            stu_email = f"e2e.student.{uuid.uuid4().hex[:6]}@edunavika.org"
            stu_pw = "E2EStudentPass#2026"
            page.click("#btnLandingRegister")
            page.wait_for_selector("#registerForm")
            page.fill("#regName", "E2E Student")
            page.fill("#regEmail", stu_email)
            page.fill("#regPassword", stu_pw)
            page.fill("#regConfirmPassword", stu_pw)
            page.click("#btnSubmitRegister")
            page.wait_for_timeout(1200)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_post_register.png"))

            # 3. Login via UI (ensure deterministic login flow even if register went to login or onboarding)
            if "#/login" in page.url or page.locator("#loginForm").count() > 0:
                page.fill("#loginEmail", stu_email)
                page.fill("#loginPassword", stu_pw)
                page.click("#btnSubmitLogin")
                page.wait_for_timeout(1200)

            # 4. Onboarding if shown
            if "#/onboarding" in page.url or page.locator("#onboardingPage").count() > 0:
                page.click("#btnFinishOnboarding")
                page.wait_for_timeout(1000)

            # 5. Student Dashboard, Subjects, Practice, Mastery, Revision, Quests
            for route, shot in [
                ("#/student/dashboard", "04_student_dashboard.png"),
                ("#/student/subjects", "05_student_subjects.png"),
                ("#/student/practice", "06_student_practice.png"),
                ("#/student/knowledge", "07_student_knowledge.png"),
                ("#/student/revision", "08_student_revision.png"),
                ("#/student/missions", "09_student_quests.png"),
                ("#/student/pyqs", "10_student_pyqs.png"),
            ]:
                page.goto(f"http://127.0.0.1:3000/{route}", wait_until="networkidle")
                page.wait_for_timeout(400)
                page.screenshot(path=os.path.join(SCREENSHOT_DIR, shot))

            # Mobile authenticated navigation check
            page.set_viewport_size({"width": 375, "height": 812})
            page.wait_for_timeout(250)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "11_student_mobile.png"))
            page.set_viewport_size({"width": 1366, "height": 860})

            # 6. Full-stack API workflows inside live browser session (same origin Vite proxy -> FastAPI):
            #    practice submit, learning-event, mastery, revision, quests, unauthorized 403, refresh, logout
            conn = sqlite3.connect(db_path)
            conn.execute("UPDATE student_profiles SET standard_id = ?", (seed_info["std11_id"],))
            conn.commit()
            conn.close()

            workflow_res = page.evaluate(
                """async ({stuEmail, stuPw, topic10Id, topic11Id, revEmail, revPw, paperId, q11Id, std11Id}) => {
                    const token = localStorage.getItem('edunavika_token') || sessionStorage.getItem('edunavika_token');
                    const meRes = await fetch('/api/v1/auth/login', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({email: stuEmail, password: stuPw})
                    });
                    const meData = await meRes.json();
                    const tok = meData.access_token;
                    const uid = meData.user.id;
                    const authH = {'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'};

                    // Negative-path scope check: retired Std 10 topic must be rejected
                    const pqRetired = await fetch(`/api/v1/adaptive/practice/${uid}?topic_id=${topic10Id}&count=1`, {headers: authH});

                    // Positive-path active Std 11 adaptive MCQ retrieval + submit + learning event + mastery + recommendations + gamification
                    const pq = await fetch('/api/v1/students/me/adaptive-mcq/next', {
                        method: 'POST', headers: authH,
                        body: JSON.stringify({topic_id: topic11Id})
                    });
                    const pqJson = await pq.json();
                    const qObj = pqJson.selected_question || pqJson.question || (Array.isArray(pqJson.questions) ? pqJson.questions[0] : null);
                    if (!pq.ok || !qObj || !qObj.id) {
                        throw new Error(`Expected eligible Std 11 practice question, got status=${pq.status} body=${JSON.stringify(pqJson)}`);
                    }
                    const sub = await fetch('/api/v1/students/me/adaptive-mcq/submit', {
                        method: 'POST', headers: authH,
                        body: JSON.stringify({
                            topic_id: topic11Id,
                            question_id: qObj.id,
                            selected_option: 'B',
                            response_time_ms: 3500,
                            selection_token: pqJson.selection_token
                        })
                    });
                    const kp = await fetch(`/api/v1/adaptive/knowledge-profile/${uid}`, {headers: authH});
                    const kpJson = await kp.json();
                    const ev = await fetch('/api/v1/learning-events', {
                        method: 'POST', headers: authH,
                        body: JSON.stringify({student_id: kpJson.student_id, topic_id: topic11Id, event_type: 'LEARN', response_time_ms: 12000})
                    });
                    const rec = await fetch(`/api/v1/adaptive/recommendations/${uid}`, {headers: authH});
                    const gam = await fetch(`/api/v1/adaptive/gamification/${uid}`, {headers: authH});
                    const unauthRev = await fetch('/api/v1/competitive/review/unverified', {headers: authH});

                    // Refresh token using browser cookie + CSRF cookie
                    const csrfCookie = document.cookie.split('; ').find(r => r.startsWith('edunavika_csrf='))?.split('=')[1] || '';
                    const ref = await fetch('/api/v1/auth/refresh', {method: 'POST', headers: {'X-CSRF-Token': csrfCookie}});
                    const refJson = await ref.json();

                    // Logout & verify old/new session revoked
                    const csrf2 = document.cookie.split('; ').find(r => r.startsWith('edunavika_csrf='))?.split('=')[1] || '';
                    const out = await fetch('/api/v1/auth/logout', {
                        method: 'POST',
                        headers: {'Authorization': 'Bearer ' + refJson.access_token, 'X-CSRF-Token': csrf2}
                    });
                    const postLogout = await fetch(`/api/v1/adaptive/knowledge-profile/${uid}`, {
                        headers: {'Authorization': 'Bearer ' + refJson.access_token}
                    });

                    // Reviewer login + authorized access
                    const revLogin = await fetch('/api/v1/auth/login', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({email: revEmail, password: revPw})
                    });
                    const revJson = await revLogin.json();
                    const revCheck = await fetch('/api/v1/competitive/review/unverified', {
                        headers: {'Authorization': 'Bearer ' + revJson.access_token}
                    });

                    return {
                        pqRetired: pqRetired.status,
                        pq: pq.status, sub: sub.status, ev: ev.status, kp: kp.status,
                        rec: rec.status, gam: gam.status, unauthRev: unauthRev.status,
                        ref: ref.status, out: out.status, postLogout: postLogout.status,
                        revLogin: revLogin.status, revCheck: revCheck.status
                    };
                }""",
                {
                    "stuEmail": stu_email,
                    "stuPw": stu_pw,
                    "topic10Id": seed_info["topic10_id"],
                    "topic11Id": seed_info["topic11_id"],
                    "revEmail": seed_info["reviewer_email"],
                    "revPw": seed_info["reviewer_pw"],
                    "paperId": seed_info["paper_id"],
                    "q11Id": seed_info["q11_id"],
                    "std11Id": seed_info["std11_id"],
                },
            )
            print("BROWSER_WORKFLOW_STATUSES:", workflow_res)
            assert workflow_res["pqRetired"] in (400, 403, 404, 422)
            assert workflow_res["pq"] == 200
            assert workflow_res["sub"] == 200
            assert workflow_res["ev"] == 201
            assert workflow_res["kp"] == 200
            assert workflow_res["rec"] == 200
            assert workflow_res["gam"] == 200
            assert workflow_res["unauthRev"] == 403
            assert workflow_res["ref"] == 200
            assert workflow_res["out"] == 200
            assert workflow_res["postLogout"] == 401
            assert workflow_res["revLogin"] == 200
            assert workflow_res["revCheck"] == 200

            # 7. CBT assessment start, save, reload recovery, and server-authoritative submit for Class 11 student
            cbt_res = page.evaluate(
                """async ({stuEmail, stuPw, paperId, q11Id}) => {
                    const l = await fetch('/api/v1/auth/login', {
                        method: 'POST', headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({email: stuEmail, password: stuPw})
                    });
                    const ld = await l.json();
                    const h = {'Authorization': 'Bearer ' + ld.access_token, 'Content-Type': 'application/json'};
                    const uid = ld.user.id;
                    const start = await fetch('/api/v1/competitive/assessments/start', {
                        method: 'POST', headers: h,
                        body: JSON.stringify({student_id: uid, exam_code: 'JEE_MAIN', mode: 'PAPER_TEST', paper_id: paperId})
                    });
                    const sd = await start.json();
                    const sid = sd.session_id;
                    const save = await fetch(`/api/v1/competitive/assessments/${sid}/save`, {
                        method: 'POST', headers: h,
                        body: JSON.stringify({question_id: q11Id, selected_option: 'A', status: 'ANSWERED', time_spent_seconds: 12})
                    });
                    const recover = await fetch(`/api/v1/competitive/assessments/${sid}`, {headers: h});
                    const recoverJson = await recover.json();
                    const submit = await fetch(`/api/v1/competitive/assessments/${sid}/submit`, {
                        method: 'POST', headers: h,
                        body: JSON.stringify({})
                    });
                    const submitJson = await submit.json();
                    return {start: start.status, save: save.status, recover: recover.status, savedCount: Object.keys(recoverJson.responses || {}).length, submit: submit.status, score: submitJson.total_score};
                }""",
                {"stuEmail": stu_email, "stuPw": stu_pw, "paperId": seed_info["paper_id"], "q11Id": seed_info["q11_id"]},
            )
            print("BROWSER_CBT_STATUSES:", cbt_res)
            assert cbt_res["start"] in (200, 201)
            assert cbt_res["save"] == 200
            assert cbt_res["recover"] == 200
            assert cbt_res["savedCount"] >= 1
            assert cbt_res["submit"] == 200
            assert cbt_res["score"] == 4.0

            browser.close()

        assert not server_500s, f"Server 5xx errors observed: {server_500s}"
        print("CONSOLE_ERRORS:", len(console_errors), console_errors[:5])
        print("E2E_BROWSER_SUITE_PASSED")
    finally:
        for proc in (frontend_proc, backend_proc):
            if proc is not None:
                try:
                    if os.name == "nt":
                        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    else:
                        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                        proc.wait(timeout=5)
                except Exception:
                    pass
        for s in ("", "-wal", "-shm"):
            if os.path.exists(db_path + s):
                try:
                    os.unlink(db_path + s)
                except Exception:
                    pass


if __name__ == "__main__":
    run_e2e()
