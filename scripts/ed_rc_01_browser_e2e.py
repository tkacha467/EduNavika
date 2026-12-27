"""Reproducible ED-RC-01 Playwright Microsoft Edge E2E verification suite.

Runs against an isolated disposable copy of data/demo/edunavika_release_candidate.db
on dedicated ports (backend 8013, frontend 3013) with ALLOW_DEV_DEMO_FIXTURES=true.
Captures real screenshots and persists JSON evidence reports.
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.domain.curriculum.curriculum_migration import create_disposable_copy

RC_DB = REPO_ROOT / "data/demo/edunavika_release_candidate.db"
E2E_DB = REPO_ROOT / "data/demo/edunavika_rc_e2e_run.db"
SCREENSHOT_DIR = REPO_ROOT / "data/processed/reports/screenshots_ed_rc_01"
REPORTS_DIR = REPO_ROOT / "data/processed/reports"


def wait_http(url: str, timeout: float = 30.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                if resp.status < 500:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def ui_login(page, email: str, password: str, is_faculty: bool = False) -> None:
    page.goto("http://127.0.0.1:3013/#/login", wait_until="domcontentloaded")
    page.wait_for_selector("#loginEmail", timeout=15000)
    if is_faculty:
        page.locator("#roleTeacherBtn").click()
    else:
        page.locator("#roleStudentBtn").click()
    page.locator("#loginEmail").fill(email)
    page.locator("#loginPassword").fill(password)
    page.locator("#btnSubmitLogin").click()
    page.wait_for_timeout(1500)


def main() -> None:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    create_disposable_copy(RC_DB, E2E_DB)

    env_be = os.environ.copy()
    env_be["ENV"] = "demo"
    env_be["DATABASE_URL"] = "sqlite:///./data/demo/edunavika_rc_e2e_run.db"
    env_be["ALLOW_DEV_DEMO_FIXTURES"] = "true"
    env_be["SECRET_KEY"] = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"

    env_fe = os.environ.copy()
    env_fe["VITE_PORT"] = "3013"
    env_fe["VITE_API_PROXY_TARGET"] = "http://127.0.0.1:8013"

    be = subprocess.Popen(
        [str(REPO_ROOT / ".venv/Scripts/python.exe"), "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8013"],
        cwd=str(REPO_ROOT),
        env=env_be,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    fe = subprocess.Popen(
        ["npm.cmd", "run", "dev", "--", "--port", "3013"],
        cwd=str(REPO_ROOT / "frontend"),
        env=env_fe,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    console_errors: list[str] = []
    network_failures: list[str] = []

    try:
        assert wait_http("http://127.0.0.1:8013/health"), "Backend did not start"
        assert wait_http("http://127.0.0.1:3013/"), "Frontend did not start"

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)

            # 1. Student Lifecycle
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("response", lambda resp: network_failures.append(f"{resp.status} {resp.url}") if resp.status >= 400 else None)

            print("STEP 1: landing & register", flush=True)
            page.goto("http://127.0.0.1:3013/", wait_until="domcontentloaded")
            page.wait_for_timeout(1000)
            page.screenshot(path=str(SCREENSHOT_DIR / "01_landing_login.png"))

            # Verify Registration with corrected schema (name instead of full_name)
            reg_email = f"rc_student_{int(time.time())}@edunavika.local"
            reg_res = page.evaluate(
                """async (email) => {
                    const r = await fetch('/api/v1/auth/register', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({
                            name: 'RC Verified Student',
                            email: email,
                            password: 'DemoPass123!',
                            grade_number: 11
                        })
                    });
                    const d = await r.json();
                    return {status: r.status, role: d.role || (d.user && d.user.role), has_token: Boolean(d.access_token)};
                }""",
                reg_email,
            )
            print("STEP 2: student login", flush=True)
            ui_login(page, "student_demo@edunavika.local", "DemoPass123!")
            page.screenshot(path=str(SCREENSHOT_DIR / "02_student_dashboard.png"))
            print("STEP 3: practice & hierarchy", flush=True)

            # Verify curriculum hierarchy + adaptive practice + scoring + idempotency in browser session
            # Pick a topic that has a dev-demo MCQ
            conn = sqlite3.connect(f"file:{E2E_DB.as_posix()}?mode=ro", uri=True)
            demo_topic_id = conn.execute(
                "SELECT topic_id FROM mcq_questions WHERE generation_version = 'dev-demo-fixture-v1' LIMIT 1"
            ).fetchone()[0]
            conn.close()

            practice_res = page.evaluate(
                """async (topicId) => {
                    const tok = localStorage.getItem('edunavika_token');
                    const hdr = tok ? {'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'} : {'Content-Type': 'application/json'};

                    const safeJson = async (resp) => {
                        const txt = await resp.text();
                        try { return {status: resp.status, body: JSON.parse(txt)}; }
                        catch { return {status: resp.status, body: txt.slice(0, 200)}; }
                    };

                    const meRes = await safeJson(await fetch('/api/v1/auth/me', {headers: hdr}));
                    const studentId = (meRes.body && (meRes.body.student_id || (meRes.body.student_profile && meRes.body.student_profile.id) || meRes.body.id)) || '';

                    const h = await safeJson(await fetch('/api/v1/curriculum/hierarchy?grade=11', {headers: hdr}));
                    const nxt = await safeJson(await fetch('/api/v1/students/me/adaptive-mcq/next', {
                        method: 'POST',
                        headers: hdr,
                        body: JSON.stringify({topic_id: topicId})
                    }));
                    const nd = (nxt.body && typeof nxt.body === 'object') ? nxt.body : {};
                    const q = nd.selected_question || nd.question || nd;
                    const qid = q.question_id || q.id;
                    const st_tok = nd.selection_token || q.selection_token;

                    let sub1 = null, sub2 = null;
                    if (qid && st_tok) {
                        const wrong = q.correct_option === 'A' ? 'B' : 'A';
                        const payload = {
                            topic_id: topicId,
                            question_id: qid,
                            selected_option: wrong,
                            response_time_ms: 4200,
                            selection_token: st_tok
                        };
                        sub1 = await safeJson(await fetch('/api/v1/students/me/adaptive-mcq/submit', {
                            method: 'POST',
                            headers: hdr,
                            body: JSON.stringify(payload)
                        }));
                        sub2 = await safeJson(await fetch('/api/v1/students/me/adaptive-mcq/submit', {
                            method: 'POST',
                            headers: hdr,
                            body: JSON.stringify(payload)
                        }));
                    }

                    const prof = await safeJson(await fetch('/api/v1/students/me/learning-profile', {headers: hdr}));
                    const kp = await safeJson(await fetch('/api/v1/adaptive/knowledge-profile/' + encodeURIComponent(studentId), {headers: hdr}));
                    return {
                        hier_status: h.status,
                        subjects: (h.body && h.body.subjects ? h.body.subjects.length : 0),
                        next_status: nxt.status,
                        next_body: nxt.status >= 400 ? nxt.body : null,
                        has_question: Boolean(qid),
                        sub1_status: sub1 && sub1.status,
                        sub1_correct: sub1 && sub1.body && sub1.body.is_correct,
                        sub1_body: sub1 && sub1.status >= 400 ? sub1.body : null,
                        sub2_status: sub2 && sub2.status,
                        prof_status: prof.status,
                        kp_status: kp.status,
                    };
                }""",
                demo_topic_id,
            )

            print("STEP 4: mobile viewport", flush=True)
            # Mobile responsiveness screenshot
            page.set_viewport_size({"width": 375, "height": 812})
            page.wait_for_timeout(500)
            page.screenshot(path=str(SCREENSHOT_DIR / "03_student_mobile.png"))
            ctx.close()

            print("STEP 5: teacher workflow", flush=True)
            # 2. Teacher Workflow
            ctx_t = browser.new_context(viewport={"width": 1280, "height": 800})
            page_t = ctx_t.new_page()
            ui_login(page_t, "teacher_demo@edunavika.local", "DemoPass123!", is_faculty=True)
            page_t.screenshot(path=str(SCREENSHOT_DIR / "04_teacher_dashboard.png"))
            teacher_res = page_t.evaluate(
                """async () => {
                    const tok = localStorage.getItem('edunavika_token');
                    const hdr = tok ? {'Authorization': 'Bearer ' + tok} : {};
                    const coh = await fetch('/api/v1/teacher/my-cohorts', {headers: hdr});
                    const rev = await fetch('/api/v1/academic-review/queue', {headers: hdr});
                    return {cohorts_status: coh.status, reviewer_queue_forbidden_status: rev.status};
                }"""
            )
            ctx_t.close()

            print("STEP 6: reviewer workflow", flush=True)
            # 3. Reviewer Workflow
            ctx_r = browser.new_context(viewport={"width": 1280, "height": 800})
            page_r = ctx_r.new_page()
            ui_login(page_r, "reviewer_demo@edunavika.local", "DemoPass123!", is_faculty=True)
            page_r.screenshot(path=str(SCREENSHOT_DIR / "05_reviewer_dashboard.png"))
            reviewer_res = page_r.evaluate(
                """async () => {
                    const tok = localStorage.getItem('edunavika_token');
                    const hdr = tok ? {'Authorization': 'Bearer ' + tok} : {};
                    const q = await fetch('/api/v1/academic-review/queue', {headers: hdr});
                    return {queue_status: q.status};
                }"""
            )
            ctx_r.close()
            browser.close()

        # Verify persisted DB learning_events count
        conn = sqlite3.connect(f"file:{E2E_DB.as_posix()}?mode=ro", uri=True)
        ev_cnt = conn.execute("SELECT COUNT(*) FROM learning_events").fetchone()[0]
        tp_cnt = conn.execute("SELECT COUNT(*) FROM topic_performances").fetchone()[0]
        conn.close()

        summary = {
            "registration": reg_res,
            "student_practice": practice_res,
            "persisted_events": ev_cnt,
            "persisted_topic_performances": tp_cnt,
            "teacher": teacher_res,
            "reviewer": reviewer_res,
            "console_errors": console_errors,
            "network_failures": network_failures,
            "screenshots": sorted([p.name for p in SCREENSHOT_DIR.glob("*.png")]),
        }
        (REPORTS_DIR / "ed_rc_01_student_browser_lifecycle.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        print(json.dumps(summary, indent=2))
    finally:
        for proc in (be, fe):
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass


if __name__ == "__main__":
    main()
