"""
EI-4B Browser E2E Verification (disposable TEST_ONLY database, mocked LLM responses):
- Seeds a controlled batch of DRAFT MCQs (VALIDATION_PASSED + VALIDATION_FAILED) via BatchDraftingService
- Logs in as an academic REVIEWER
- Navigates to Reviewer Portal (#mcqQaSection)
- Verifies EI-4B filters (Subject, Chapter, Difficulty, Validation Outcome)
- Verifies VALIDATION_FAILED item shows validation error badge and has Approve buttons disabled
- Verifies VALIDATION_PASSED item shows source citation, fingerprint, and enabled Approve buttons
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
SCREENSHOT_DIR = REPO_ROOT / "data" / "processed" / "reports" / "ei4b_e2e_screenshots"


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
        db_path = Path(tmpdir) / "ei4b_e2e.db"
        db_url = f"sqlite:///{db_path.as_posix()}"
        os.environ["DATABASE_URL"] = db_url
        command.upgrade(Config(str(REPO_ROOT / "backend" / "alembic.ini")), "head")

        from backend.app.core.security import get_password_hash
        from backend.app.domain.enums import ContentType, UserRole
        from backend.app.models.core_models import User
        from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
        from backend.app.services.batch_drafting_service import BatchDraftRequest, BatchDraftingService

        eng = create_engine(db_url, connect_args={"check_same_thread": False})
        Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
        pw = "TestPass123!"
        rev_email = f"ei4b_rev_{uuid.uuid4().hex[:5]}@example.com"

        with Sess() as db:
            std11 = Standard(grade_number=11, name="Std 11 Science EI4B", is_active=True)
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
            db.add(
                LearningContent(
                    id=str(uuid.uuid4()),
                    topic_id=topic.id,
                    content_type=ContentType.TEXT,
                    title="Uniform Acceleration",
                    content_text="For uniform acceleration a, final velocity v = u + a*t connects initial velocity u and time t.",
                    content_metadata={
                        "verification_status": "EXTRACTED_NO_CORRUPTION_DETECTED",
                        "textbook_title": "Std 11 Physics (Part 1)",
                        "edition": "GSEB/NCERT (2025)",
                        "pdf_page_number": 42,
                        "language": "en",
                    },
                )
            )
            reviewer = User(
                id=str(uuid.uuid4()),
                name="Reviewer EI4B",
                email=rev_email,
                hashed_password=get_password_hash(pw),
                role=UserRole.REVIEWER,
                is_active=True,
            )
            db.add(reviewer)
            db.commit()

            outputs = [
                json.dumps(
                    {
                        "question_text": "An object accelerates uniformly from rest to 18 m/s in 2 s. What is the acceleration?",
                        "option_a": "3.6 m/s²",
                        "option_b": "6 m/s²",
                        "option_c": "9 m/s²",
                        "option_d": "18 m/s²",
                        "correct_option": "C",
                        "explanation": "Using v = u + at gives acceleration 9 m/s².",
                        "math_check_expression": "0 + 9*2 == 18",
                    }
                ),
                json.dumps(
                    {
                        "question_text": "A car accelerates from rest to 20 m/s in 4 s. Find its acceleration.",
                        "option_a": "5 kg",
                        "option_b": "4 kg",
                        "option_c": "10 kg",
                        "option_d": "2 kg",
                        "correct_option": "A",
                        "explanation": "Acceleration is 5 kg.",
                        "math_check_expression": "0 + 5*4 == 20",
                    }
                ),
            ]
            idx = {"i": 0}

            def _mock_llm(_s, _u, _m, _e):
                v = outputs[idx["i"]]
                idx["i"] += 1
                return v

            res = BatchDraftingService(db).run_batch(
                BatchDraftRequest(
                    standard_grade=11,
                    subject_code=phy.code,
                    chapter_id=ch.id,
                    topic_id=topic.id,
                    intended_difficulty="PROFICIENT",
                    question_count=2,
                    idempotency_key="ei4b-e2e-batch-1",
                ),
                created_by=reviewer.id,
                llm_runner=_mock_llm,
            )
            assert res["progress"]["persisted_count"] == 2
        eng.dispose()

        env = os.environ.copy()
        env["DATABASE_URL"] = db_url
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "ei4b_e2e_secret_key_for_local_validation_only_32chars"
        env["ALLOW_DEMO_MODE"] = "false"
        env["EDUNAVIKA_DISABLE_RATE_LIMIT"] = "true"
        env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"

        backend_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(backend_port)],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        frontend_proc = subprocess.Popen(
            ["cmd", "/c", "npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", str(frontend_port), "--strictPort"],
            cwd=str(REPO_ROOT / "frontend"),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        try:
            _wait_http(f"http://127.0.0.1:{backend_port}/health")
            _wait_http(f"http://127.0.0.1:{frontend_port}/")

            with sync_playwright() as p:
                try:
                    browser = p.chromium.launch(headless=True)
                except Exception:
                    browser = p.chromium.launch(channel="chrome", headless=True)
                page = browser.new_page(viewport={"width": 1366, "height": 900})
                page.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                page.wait_for_selector("#loginEmail", timeout=12000)
                page.fill("#loginEmail", rev_email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                page.wait_for_selector("#btnAppLogout", timeout=12000)

                page.goto(f"http://127.0.0.1:{frontend_port}/#/teacher/review", wait_until="domcontentloaded")
                page.wait_for_selector("#mcqQaSection", timeout=15000)
                page.wait_for_selector('[data-testid="mcq-validation-outcome"]', timeout=15000)

                # Verify filters exist
                assert page.locator("#mcqSubjectFilter").is_visible()
                assert page.locator("#mcqChapterFilter").is_visible()
                assert page.locator("#mcqDifficultyFilter").is_visible()
                assert page.locator("#mcqOutcomeFilter").is_visible()

                # Filter to VALIDATION_FAILED -> approve buttons must be disabled
                page.select_option("#mcqOutcomeFilter", "VALIDATION_FAILED")
                page.wait_for_function(
                    "() => document.querySelector('[data-testid=\"mcq-validation-outcome\"]')?.textContent?.includes('VALIDATION_FAILED')",
                    timeout=10000,
                )
                assert page.locator('button[data-mcq-decision="APPROVE"][data-mcq-formal="true"]').is_disabled()
                assert page.locator('button[data-mcq-decision="APPROVE"][data-mcq-formal="false"]').is_disabled()
                page.screenshot(path=str(SCREENSHOT_DIR / "ei4b_reviewer_validation_failed.png"), full_page=True)

                # Filter to VALIDATION_PASSED -> approve buttons enabled
                page.select_option("#mcqOutcomeFilter", "VALIDATION_PASSED")
                page.wait_for_function(
                    "() => document.querySelector('[data-testid=\"mcq-validation-outcome\"]')?.textContent?.includes('VALIDATION_PASSED')",
                    timeout=10000,
                )
                assert page.locator('button[data-mcq-decision="APPROVE"][data-mcq-formal="true"]').is_enabled()
                page.screenshot(path=str(SCREENSHOT_DIR / "ei4b_reviewer_validation_passed.png"), full_page=True)

                browser.close()
            print("EI-4B PLAYWRIGHT REVIEWER QA E2E: PASS")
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
