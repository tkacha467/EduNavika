"""Comprehensive Playwright Microsoft Edge UI/UX, Responsive & Accessibility E2E (ED-UI-01).

Runs against an isolated disposable copy of data/demo/edunavika_release_candidate.db
on dedicated ports (backend 8015, frontend 3015) with ALLOW_DEV_DEMO_FIXTURES=true.
"""

from __future__ import annotations

import json
import os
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
UI_E2E_DB = REPO_ROOT / "data/demo/edunavika_ui_e2e_run.db"
SCREENSHOT_DIR = REPO_ROOT / "data/processed/reports/screenshots_ed_ui_01"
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
    page.goto("http://127.0.0.1:3015/#/login", wait_until="domcontentloaded")
    page.wait_for_selector("#loginEmail", timeout=15000)
    if is_faculty:
        page.locator("#roleTeacherBtn").click()
    else:
        page.locator("#roleStudentBtn").click()
    page.locator("#loginEmail").fill(email)
    page.locator("#loginPassword").fill(password)
    page.locator("#btnSubmitLogin").click()
    page.wait_for_timeout(1600)


def main() -> None:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    create_disposable_copy(RC_DB, UI_E2E_DB)

    env_be = os.environ.copy()
    env_be["ENV"] = "demo"
    env_be["DATABASE_URL"] = "sqlite:///./data/demo/edunavika_ui_e2e_run.db"
    env_be["ALLOW_DEV_DEMO_FIXTURES"] = "true"
    env_be["SECRET_KEY"] = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"

    env_fe = os.environ.copy()
    env_fe["VITE_PORT"] = "3015"
    env_fe["VITE_API_PROXY_TARGET"] = "http://127.0.0.1:8015"

    be = subprocess.Popen(
        [str(REPO_ROOT / ".venv/Scripts/python.exe"), "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8015"],
        cwd=str(REPO_ROOT),
        env=env_be,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    fe = subprocess.Popen(
        ["npm.cmd", "run", "dev", "--", "--port", "3015"],
        cwd=str(REPO_ROOT / "frontend"),
        env=env_fe,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    console_errors: list[str] = []
    network_failures: list[str] = []
    responsive_results: dict[str, dict[str, object]] = {}

    try:
        assert wait_http("http://127.0.0.1:8015/health"), "Backend did not start"
        assert wait_http("http://127.0.0.1:3015/"), "Frontend did not start"

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)

            # 1. Public Landing & Login
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("response", lambda resp: network_failures.append(f"{resp.status} {resp.url}") if resp.status >= 400 else None)

            page.goto("http://127.0.0.1:3015/#/landing", wait_until="domcontentloaded")
            page.wait_for_timeout(800)
            page.screenshot(path=str(SCREENSHOT_DIR / "01_landing.png"))

            page.goto("http://127.0.0.1:3015/#/login", wait_until="domcontentloaded")
            page.wait_for_selector("#loginEmail", timeout=15000)
            page.screenshot(path=str(SCREENSHOT_DIR / "02_login.png"))

            # 2. Student Workflow
            ui_login(page, "student_demo@edunavika.local", "DemoPass123!")
            page.screenshot(path=str(SCREENSHOT_DIR / "03_student_dashboard.png"))

            # Accessibility checks on shell
            a11y = page.evaluate(
                """() => {
                    const skip = document.querySelector('a.skip-link');
                    const main = document.querySelector('#main');
                    const activeNav = document.querySelector('.nav-item.on[aria-current="page"]');
                    const h1 = document.querySelector('h1, h2');
                    return {
                        has_skip_link: Boolean(skip),
                        has_main_landmark: Boolean(main),
                        has_aria_current_page: Boolean(activeNav),
                        has_heading: Boolean(h1),
                    };
                }"""
            )

            # Navigate across key Student routes
            for route, shot in [
                ("student/learning", "04_learning_workspace.png"),
                ("student/practice", "05_adaptive_practice.png"),
                ("student/exams", "06_exam_workspace.png"),
                ("student/revision", "07_revision_planner.png"),
                ("student/analytics", "08_knowledge_profile.png"),
            ]:
                page.goto(f"http://127.0.0.1:3015/#/{route}", wait_until="domcontentloaded")
                page.wait_for_timeout(900)
                page.screenshot(path=str(SCREENSHOT_DIR / shot))

            # Responsive viewport checks (360, 390, 768, 1024, 1440)
            page.goto("http://127.0.0.1:3015/#/student/dashboard", wait_until="domcontentloaded")
            page.wait_for_timeout(700)
            for w, h in [(360, 800), (390, 844), (768, 1024), (1024, 768), (1440, 900)]:
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(250)
                ov = page.evaluate("() => ({scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth})")
                responsive_results[f"{w}x{h}"] = {
                    "scroll_width": ov["scrollWidth"],
                    "inner_width": ov["innerWidth"],
                    "no_horizontal_overflow": ov["scrollWidth"] <= ov["innerWidth"],
                }
                if w == 390:
                    page.screenshot(path=str(SCREENSHOT_DIR / "09_mobile_390_dashboard.png"))

            page.set_viewport_size({"width": 390, "height": 844})
            page.goto("http://127.0.0.1:3015/#/student/exams", wait_until="domcontentloaded")
            page.wait_for_timeout(700)
            page.screenshot(path=str(SCREENSHOT_DIR / "10_mobile_390_exam.png"))

            # Logout
            if page.locator("#btnAppLogout").count() > 0:
                page.locator("#btnAppLogout").click()
                page.wait_for_timeout(500)
            ctx.close()

            # 3. Teacher Workflow
            ctx_t = browser.new_context(viewport={"width": 1440, "height": 900})
            page_t = ctx_t.new_page()
            ui_login(page_t, "teacher_demo@edunavika.local", "DemoPass123!", is_faculty=True)
            page_t.screenshot(path=str(SCREENSHOT_DIR / "11_teacher_dashboard.png"))
            ctx_t.close()

            # 4. Reviewer Workflow
            ctx_r = browser.new_context(viewport={"width": 1440, "height": 900})
            page_r = ctx_r.new_page()
            ui_login(page_r, "reviewer_demo@edunavika.local", "DemoPass123!", is_faculty=True)
            page_r.goto("http://127.0.0.1:3015/#/teacher/review", wait_until="domcontentloaded")
            page_r.wait_for_timeout(900)
            page_r.screenshot(path=str(SCREENSHOT_DIR / "12_reviewer_workspace.png"))
            ctx_r.close()

            browser.close()

        out = {
            "status": "PASS" if len(console_errors) == 0 and len(network_failures) == 0 else "PARTIAL",
            "browser": "msedge_headless",
            "accessibility_shell_checks": a11y,
            "responsive_viewports": responsive_results,
            "console_errors": console_errors,
            "network_failures": network_failures,
            "screenshots": sorted([p.name for p in SCREENSHOT_DIR.glob("*.png")]),
        }
        (REPORTS_DIR / "ed_ui_01_browser_e2e.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(json.dumps(out, indent=2))
    finally:
        for proc in (be, fe):
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass


if __name__ == "__main__":
    main()
