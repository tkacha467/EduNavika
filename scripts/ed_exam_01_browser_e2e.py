"""Live Playwright Microsoft Edge CBT Examination E2E suite (ED-EXAM-01).

Runs against an isolated disposable copy of data/demo/edunavika_release_candidate.db
on dedicated ports (backend 8014, frontend 3014) with ALLOW_DEV_DEMO_FIXTURES=true.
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
EXAM_E2E_DB = REPO_ROOT / "data/demo/edunavika_exam_e2e_run.db"
SCREENSHOT_DIR = REPO_ROOT / "data/processed/reports/screenshots_ed_exam_01"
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


def main() -> None:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    create_disposable_copy(RC_DB, EXAM_E2E_DB)

    env_be = os.environ.copy()
    env_be["ENV"] = "demo"
    env_be["DATABASE_URL"] = "sqlite:///./data/demo/edunavika_exam_e2e_run.db"
    env_be["ALLOW_DEV_DEMO_FIXTURES"] = "true"
    env_be["SECRET_KEY"] = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"

    env_fe = os.environ.copy()
    env_fe["VITE_PORT"] = "3014"
    env_fe["VITE_API_PROXY_TARGET"] = "http://127.0.0.1:8014"

    be = subprocess.Popen(
        [str(REPO_ROOT / ".venv/Scripts/python.exe"), "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8014"],
        cwd=str(REPO_ROOT),
        env=env_be,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    fe = subprocess.Popen(
        ["npm.cmd", "run", "dev", "--", "--port", "3014"],
        cwd=str(REPO_ROOT / "frontend"),
        env=env_fe,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    console_errors: list[str] = []
    network_failures: list[str] = []

    try:
        assert wait_http("http://127.0.0.1:8014/health"), "Backend did not start"
        assert wait_http("http://127.0.0.1:3014/"), "Frontend did not start"

        conn = sqlite3.connect(f"file:{EXAM_E2E_DB.as_posix()}?mode=ro", uri=True)
        chapter_id = conn.execute(
            """
            SELECT t.chapter_id
            FROM mcq_questions m
            JOIN topics t ON m.topic_id = t.id
            WHERE m.generation_version = 'dev-demo-fixture-v1'
            LIMIT 1
            """
        ).fetchone()[0]
        conn.close()

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("response", lambda resp: network_failures.append(f"{resp.status} {resp.url}") if resp.status >= 400 else None)

            # 1. Login via UI
            page.goto("http://127.0.0.1:3014/#/login", wait_until="domcontentloaded")
            page.wait_for_selector("#loginEmail", timeout=15000)
            page.locator("#loginEmail").fill("student_demo@edunavika.local")
            page.locator("#loginPassword").fill("DemoPass123!")
            page.locator("#btnSubmitLogin").click()
            page.wait_for_timeout(1500)

            # 2. Navigate to Exam Workspace
            page.goto("http://127.0.0.1:3014/#/student/exams", wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            page.screenshot(path=str(SCREENSHOT_DIR / "01_exam_workspace.png"))

            # 3. Execute full CBT lifecycle in authenticated browser session (start -> save -> refresh/resume -> submit -> results -> mistake-notebook -> recommendations)
            cbt_res = page.evaluate(
                """async (chapterId) => {
                    const tok = localStorage.getItem('edunavika_token');
                    const hdr = {'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'};
                    const safeJson = async (r) => {
                        const t = await r.text();
                        try { return {status: r.status, body: JSON.parse(t)}; }
                        catch { return {status: r.status, body: t.slice(0, 200)}; }
                    };

                    const avail = await safeJson(await fetch('/api/v1/exams/availability?chapter_ids=' + encodeURIComponent(chapterId), {headers: hdr}));
                    const start = await safeJson(await fetch('/api/v1/exams/start', {
                        method: 'POST',
                        headers: hdr,
                        body: JSON.stringify({
                            exam_code: 'JEE_MAIN',
                            mode: 'SINGLE_CHAPTER',
                            chapter_ids: [chapterId],
                            question_count: 2,
                            duration_minutes: 15
                        })
                    }));
                    const sid = start.body && start.body.session_id;
                    const qs = (start.body && start.body.questions) || [];
                    let save1 = null, resume = null, sub1 = null, sub2 = null, res = null, lateSave = null;
                    if (sid && qs.length > 0) {
                        save1 = await safeJson(await fetch('/api/v1/exams/' + sid + '/save', {
                            method: 'POST',
                            headers: hdr,
                            body: JSON.stringify({
                                question_id: qs[0].question_id,
                                selected_options: ['A'],
                                status: 'ANSWERED',
                                time_spent_seconds: 15
                            })
                        }));
                        resume = await safeJson(await fetch('/api/v1/exams/' + sid, {headers: hdr}));
                        sub1 = await safeJson(await fetch('/api/v1/exams/' + sid + '/submit', {method: 'POST', headers: hdr}));
                        sub2 = await safeJson(await fetch('/api/v1/exams/' + sid + '/submit', {method: 'POST', headers: hdr}));
                        res = await safeJson(await fetch('/api/v1/exams/' + sid + '/results', {headers: hdr}));
                        lateSave = await safeJson(await fetch('/api/v1/exams/' + sid + '/save', {
                            method: 'POST',
                            headers: hdr,
                            body: JSON.stringify({
                                question_id: qs[0].question_id,
                                selected_options: ['B'],
                                status: 'ANSWERED',
                                time_spent_seconds: 5
                            })
                        }));
                    }
                    const mn = await safeJson(await fetch('/api/v1/exams/mistake-notebook', {headers: hdr}));
                    const rec = await safeJson(await fetch('/api/v1/exams/recommended-actions', {headers: hdr}));
                    return {
                        avail_status: avail.status,
                        start_status: start.status,
                        question_count: qs.length,
                        save1_status: save1 && save1.status,
                        resume_status: resume && resume.status,
                        sub1_status: sub1 && sub1.status,
                        sub2_status: sub2 && sub2.status,
                        total_score: sub1 && sub1.body && sub1.body.total_score,
                        results_status: res && res.status,
                        late_save_rejected_status: lateSave && lateSave.status,
                        mistake_notebook_status: mn.status,
                        recommended_actions_status: rec.status,
                    };
                }""",
                chapter_id,
            )

            # Browser refresh + mobile screenshot
            page.reload(wait_until="domcontentloaded")
            page.wait_for_timeout(1000)
            page.screenshot(path=str(SCREENSHOT_DIR / "02_exam_refreshed_desktop.png"))
            page.set_viewport_size({"width": 375, "height": 812})
            page.wait_for_timeout(500)
            page.screenshot(path=str(SCREENSHOT_DIR / "03_exam_mobile.png"))
            ctx.close()
            browser.close()

        out = {
            "status": "PASS" if cbt_res.get("sub1_status") == 200 and cbt_res.get("results_status") == 200 else "PARTIAL",
            "browser": "msedge_headless",
            "cbt": cbt_res,
            "console_errors": console_errors,
            "network_failures": network_failures,
            "screenshots": sorted([p.name for p in SCREENSHOT_DIR.glob("*.png")]),
        }
        (REPORTS_DIR / "ed_exam_01_browser_e2e.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(json.dumps(out, indent=2))
    finally:
        for proc in (be, fe):
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass


if __name__ == "__main__":
    main()
