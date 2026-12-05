"""
Phase E.4 Longitudinal Assessment Full-Stack Browser E2E Suite.

Runs real FastAPI (uvicorn) + real Vite dev server against a disposable
Alembic-initialized synthetic SQLite database and drives headless Chrome via
Playwright across desktop and mobile viewports.
"""

from __future__ import annotations

import os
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

from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.models import Chapter, MCQQuestion, Standard, Subject, Topic, User

SCREENSHOT_DIR = os.environ.get(
    "EDUNAVIKA_E2E_SCREENSHOTS",
    os.path.join(tempfile.gettempdir(), "edunavika_e2e_longitudinal_screenshots"),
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


def _seed_longitudinal_db(db_path: str) -> dict:
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    cfg = Config(os.path.join(ROOT, "backend", "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    command.upgrade(cfg, "head")

    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Session = sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    db = Session()

    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Standard 10")
    db.add(std10)
    db.flush()

    subj = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science", code="SCI-10")
    db.add(subj)
    db.flush()

    chap = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Acids and Bases")
    db.add(chap)
    db.flush()

    topic_small = Topic(id=str(uuid.uuid4()), chapter_id=chap.id, topic_order=1, title="Indicators (Small Bank)")
    topic_full = Topic(id=str(uuid.uuid4()), chapter_id=chap.id, topic_order=2, title="pH Scale (Full Bank)")
    db.add_all([topic_small, topic_full])
    db.flush()

    # 2 items in topic_small -> insufficient for STRICT_RESEARCH (20 items)
    for i in range(2):
        db.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=topic_small.id,
                question_text=f"Small Bank Q{i + 1}",
                option_a="Litmus",
                option_b="Salt",
                option_c="Water",
                option_d="None",
                correct_option=OptionKey.A,
                difficulty=QuestionDifficulty.EASY,
                status=QuestionStatus.PUBLISHED,
            )
        )

    # 22 items in topic_full -> sufficient for STRICT_RESEARCH (20 items)
    from datetime import datetime, timezone

    rev_u = User(
        id=str(uuid.uuid4()),
        name="E4 Reviewer",
        email=f"e4_rev_{uuid.uuid4().hex[:6]}@example.test",
        hashed_password="x",
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db.add(rev_u)
    db.flush()
    now_rev = datetime.now(timezone.utc)
    for i in range(22):
        db.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=topic_full.id,
                question_text=f"Full Bank pH Question {i + 1}",
                option_a="7",
                option_b="1",
                option_c="12",
                option_d="3",
                correct_option=OptionKey.A,
                difficulty=QuestionDifficulty.MEDIUM,
                status=QuestionStatus.PUBLISHED,
                language="en",
                formal_assessment_eligible=True,
                reviewer_id=rev_u.id,
                reviewed_at=now_rev,
            )
        )

    db.commit()
    ids = {"std10_id": std10.id, "topic_small_id": topic_small.id, "topic_full_id": topic_full.id}
    db.close()
    eng.dispose()
    return ids


def run_longitudinal_browser_e2e() -> None:
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    fd, db_path = tempfile.mkstemp(prefix="edunavika_e4_e2e_", suffix=".db")
    os.close(fd)

    backend_proc = None
    vite_proc = None
    try:
        seeded = _seed_longitudinal_db(db_path)
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path}"
        env["ENV"] = "testing"
        env["SECRET_KEY"] = "e4-browser-e2e-secret-key-32-chars-minimum"

        backend_proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8000",
            ],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        _wait_http("http://127.0.0.1:8000/health", timeout=30.0)

        vite_proc = subprocess.Popen(
            "npm run dev -- --host 127.0.0.1 --port 3000",
            cwd=os.path.join(ROOT, "frontend"),
            env=env,
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        _wait_http("http://127.0.0.1:3000", timeout=30.0)

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=True)
            except Exception:
                browser = p.chromium.launch(channel="chrome", headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            page = context.new_page()

            # 1. Anonymous API rejection
            page.goto("http://127.0.0.1:3000/#/register", wait_until="networkidle")
            anon_status = page.evaluate(
                "async () => (await fetch('/api/v1/longitudinal/cycles')).status"
            )
            assert anon_status == 401, f"Expected 401 for anonymous, got {anon_status}"

            # 2. Register student via UI
            email = f"e4_stu_{uuid.uuid4().hex[:6]}@example.test"
            pw = "StudentPass#2026"
            page.wait_for_selector("#registerForm", timeout=10000)
            page.fill("#regName", "E4 Student")
            page.fill("#regEmail", email)
            page.fill("#regPassword", pw)
            page.fill("#regConfirmPassword", pw)
            page.click("#btnSubmitRegister")
            page.wait_for_timeout(1200)
            if "#/login" in page.url or page.locator("#loginForm").count() > 0:
                page.fill("#loginEmail", email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin")
                page.wait_for_timeout(1200)
            if "#/onboarding" in page.url or page.locator("#onboardingPage").count() > 0:
                page.click("#btnFinishOnboarding")
                page.wait_for_timeout(1000)
            page.wait_for_selector("#knowledge-checkpoints-section", timeout=15000)

            # 3. Verify insufficient-bank warning on topic_small without silent downgrade
            page.wait_for_selector("#kc-topic-select", timeout=10000)
            page.select_option("#kc-topic-select", value=seeded["topic_small_id"])
            page.select_option("#kc-mode-select", value="STRICT_RESEARCH")
            page.wait_for_selector("#kc-strict-warning", timeout=5000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_dashboard_strict_warning.png"))

            # 4. Select topic_full & create STRICT_RESEARCH cycle
            page.select_option("#kc-topic-select", value=seeded["topic_full_id"])
            page.click("#kc-start-cycle-btn")
            page.wait_for_selector("#kc-active-cycle-detail", timeout=10000)

            # 5. Start R1, select first answer, Save Response, reload browser to verify recovery
            page.click('.kc-start-round-btn[data-round-number="1"]')
            page.wait_for_selector("#kc-round-runner", timeout=10000)
            runner_html = page.inner_html("#kc-round-runner")
            assert "correct_option" not in runner_html
            page.click('.kc-option-radio[value="A"]')
            page.click("#kc-save-q-btn")
            page.wait_for_selector(".alert-info", timeout=5000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_r1_runner_desktop.png"))

            # Browser refresh recovery
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#kc-round-runner", timeout=10000)
            assert page.is_checked('.kc-option-radio[value="A"]')

            # Submit R1
            page.click("#kc-submit-round-btn")
            page.wait_for_selector(".alert-info", timeout=10000)

            # 6. R2 guided practice: premature complete rejected (409), then record 3 PRACTICE events and complete R2
            page.click("#kc-complete-r2-btn")
            page.wait_for_selector(".alert-danger", timeout=5000)

            res_ev = page.evaluate(
                """async (topicId) => {
                  const token = localStorage.getItem('edunavika_token');
                  const cResp = await fetch('/api/v1/longitudinal/cycles', {
                    headers: {'Authorization': `Bearer ${token}`}
                  });
                  const cData = await cResp.json();
                  const sid = cData.student_id;
                  const statuses = [];
                  for (let i = 0; i < 3; i++) {
                    const r = await fetch('/api/v1/learning-events', {
                      method: 'POST',
                      headers: {'Content-Type': 'application/json', 'Authorization': `Bearer ${token}`},
                      body: JSON.stringify({
                        student_id: sid,
                        topic_id: topicId,
                        event_type: 'PRACTICE',
                        correctness: true,
                        score: 100
                      })
                    });
                    statuses.push({status: r.status, body: await r.text()});
                  }
                  return statuses;
                }""",
                seeded["topic_full_id"],
            )
            assert all(s["status"] in (200, 201) for s in res_ev), f"Event post failed: {res_ev}"
            page.click("#kc-complete-r2-btn")
            page.wait_for_selector('.kc-start-round-btn[data-round-number="3"]', timeout=10000)

            # 7. Start & Submit R3 -> schedules R4/R5, early R4 not startable
            page.click('.kc-start-round-btn[data-round-number="3"]')
            page.wait_for_selector("#kc-round-runner", timeout=10000)
            page.click('.kc-option-radio[value="A"]')
            page.click("#kc-submit-round-btn")
            page.wait_for_selector(".alert-info", timeout=10000)
            assert page.locator('.kc-start-round-btn[data-round-number="4"]').count() == 0
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_r3_complete_r4_scheduled.png"))

            # 7b. Cross-student unauthorized access check (403) & duplicate submit protection (409)
            cycle_id = page.evaluate("() => sessionStorage.getItem('edunavika_longitudinal_active_cycle')")
            assert cycle_id, "Active cycle ID missing in sessionStorage"
            dup_status = page.evaluate(
                """async (cid) => {
                  const token = localStorage.getItem('edunavika_token');
                  const r = await fetch(`/api/v1/longitudinal/cycles/${cid}/rounds/3/submit`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json', 'Authorization': `Bearer ${token}`},
                    body: JSON.stringify({responses: [], idempotency_key: 'dup-conflict-check'})
                  });
                  return r.status;
                }""",
                cycle_id,
            )
            assert dup_status == 409, f"Expected 409 on duplicate R3 submit, got {dup_status}"

            # 7c. Open R4 window in disposable test DB, start/save/reload/submit R4 via browser UI
            import sqlite3
            from datetime import datetime, timedelta, timezone

            now_utc = datetime.now(timezone.utc)
            past_r3 = (now_utc - timedelta(hours=170)).isoformat()
            open_win = (now_utc - timedelta(hours=2)).isoformat()
            close_win = (now_utc + timedelta(hours=48)).isoformat()
            conn_t = sqlite3.connect(db_path)
            conn_t.execute(
                "UPDATE longitudinal_cycles SET r3_prediction_cutoff_at = ? WHERE id = ?",
                (past_r3, cycle_id),
            )
            conn_t.execute(
                "UPDATE longitudinal_round_records SET available_at = ?, expires_at = ? WHERE cycle_id = ? AND round_number = 4",
                (open_win, close_win, cycle_id),
            )
            conn_t.commit()
            conn_t.close()

            page.reload(wait_until="networkidle")
            page.wait_for_selector('.kc-start-round-btn[data-round-number="4"]', timeout=10000)
            page.click('.kc-start-round-btn[data-round-number="4"]')
            page.wait_for_selector("#kc-round-runner", timeout=10000)
            page.click('.kc-option-radio[value="A"]')
            page.click("#kc-save-q-btn")
            page.wait_for_selector(".alert-info", timeout=5000)
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#kc-round-runner", timeout=10000)
            assert page.is_checked('.kc-option-radio[value="A"]')
            page.click("#kc-submit-round-btn")
            page.wait_for_selector(".alert-info", timeout=10000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03b_r4_submitted.png"))

            # 7d. Open R5 window in disposable test DB, start & submit R5 via browser UI -> cycle COMPLETED
            conn_t = sqlite3.connect(db_path)
            conn_t.execute(
                "UPDATE longitudinal_round_records SET available_at = ?, expires_at = ? WHERE cycle_id = ? AND round_number = 5",
                (open_win, close_win, cycle_id),
            )
            conn_t.commit()
            conn_t.close()

            page.reload(wait_until="networkidle")
            page.wait_for_selector('.kc-start-round-btn[data-round-number="5"]', timeout=10000)
            page.click('.kc-start-round-btn[data-round-number="5"]')
            page.wait_for_selector("#kc-round-runner", timeout=10000)
            page.click('.kc-option-radio[value="A"]')
            page.click("#kc-submit-round-btn")
            page.wait_for_selector(".alert-info", timeout=10000)
            assert "COMPLETED" in page.inner_text("#kc-active-cycle-detail")
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03c_r5_completed_cycle.png"))

            # 8. Revision schedule view & mobile viewport
            page.goto("http://127.0.0.1:3000/#/student/revision", wait_until="networkidle")
            page.wait_for_selector("#longitudinal-schedule-section", timeout=10000)
            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "04_revision_schedule_mobile.png"))

            # 9. Cross-student 403 check: register second student and verify 403 on first student's cycle
            page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
            page.goto("http://127.0.0.1:3000/#/register", wait_until="networkidle")
            email2 = f"e5_stu2_{uuid.uuid4().hex[:6]}@example.test"
            page.fill("#regName", "E5 Student Two")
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
                """async (cid) => {
                  const token = localStorage.getItem('edunavika_token');
                  const r = await fetch(`/api/v1/longitudinal/cycles/${cid}`, {
                    headers: {'Authorization': `Bearer ${token}`}
                  });
                  return r.status;
                }""",
                cycle_id,
            )
            assert cross_status == 403, f"Expected 403 for cross-student cycle access, got {cross_status}"
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "05_cross_student_blocked_mobile.png"))

            browser.close()
        print("E2E_LONGITUDINAL_BROWSER_PASSED")
    finally:
        for proc in (vite_proc, backend_proc):
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except Exception:
                    proc.kill()
        for p in (db_path, f"{db_path}-wal", f"{db_path}-shm"):
            if os.path.exists(p):
                try:
                    os.unlink(p)
                except Exception:
                    pass


if __name__ == "__main__":
    run_longitudinal_browser_e2e()
