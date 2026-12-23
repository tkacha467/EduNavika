"""
EI-4R Playwright Reviewer Workflow E2E (disposable TEST_ONLY DB, mocked LLM):
1. Opens /#/teacher/review as REVIEWER.
2. Verifies VALIDATION_FAILED draft has Approve disabled.
3. Edits options & explanation inline -> clicks Save & Revalidate -> verifies VALIDATION_PASSED & audit entry.
4. Queues a new durable batch inside #mcqBatchSection -> verifies QUEUED -> cancels -> verifies CANCELLED.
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
SCREENSHOT_DIR = REPO_ROOT / "data" / "processed" / "reports" / "ei4r_e2e_screenshots"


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
        db_path = Path(tmpdir) / "ei4r_e2e.db"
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
        rev_email = f"ei4r_rev_{uuid.uuid4().hex[:5]}@example.com"

        with Sess() as db:
            std11 = Standard(grade_number=11, name="Std 11 Science EI4R", is_active=True)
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
                name="Reviewer EI4R",
                email=rev_email,
                hashed_password=get_password_hash(pw),
                role=UserRole.REVIEWER,
                is_active=True,
            )
            db.add(reviewer)
            db.commit()

            BatchDraftingService(db).run_batch(
                BatchDraftRequest(
                    standard_grade=11,
                    subject_code=phy.code,
                    chapter_id=ch.id,
                    topic_id=topic.id,
                    intended_difficulty="PROFICIENT",
                    question_count=1,
                    idempotency_key="ei4r-e2e-seed",
                ),
                created_by=reviewer.id,
                llm_runner=lambda *_: json.dumps(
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
            )
            ch_id, topic_id = ch.id, topic.id
        eng.dispose()

        env = os.environ.copy()
        env["DATABASE_URL"] = db_url
        env["DISABLE_BACKGROUND_FINALIZER"] = "1"
        env["SECRET_KEY"] = "ei4r_e2e_secret_key_for_local_validation_only_32chars"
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
                page = browser.new_page(viewport={"width": 1366, "height": 950})
                page.goto(f"http://127.0.0.1:{frontend_port}/#/login", wait_until="domcontentloaded")
                page.wait_for_selector("#loginEmail", timeout=12000)
                page.fill("#loginEmail", rev_email)
                page.fill("#loginPassword", pw)
                page.click("#btnSubmitLogin", no_wait_after=True)
                page.wait_for_selector("#btnAppLogout", timeout=12000)

                page.goto(f"http://127.0.0.1:{frontend_port}/#/teacher/review", wait_until="domcontentloaded")
                page.wait_for_selector('[data-testid="mcq-validation-outcome"]', timeout=15000)
                assert "VALIDATION_FAILED" in page.locator('[data-testid="mcq-validation-outcome"]').inner_text()
                assert page.locator('button[data-mcq-decision="APPROVE"][data-mcq-formal="true"]').is_disabled()

                # Inline edit -> Save & Revalidate -> VALIDATION_PASSED & audit history shown
                page.fill("#mcqEditOptA", "5 m/s²")
                page.fill("#mcqEditOptB", "4 m/s²")
                page.fill("#mcqEditOptC", "10 m/s²")
                page.fill("#mcqEditOptD", "2 m/s²")
                page.fill("#mcqEditExpl", "Using v = u + at, acceleration is 5 m/s².")
                page.fill("#mcqEditNotes", "Fixed unit from kg to m/s²")
                page.click('button[data-mcq-revalidate="true"]')
                page.wait_for_function(
                    "() => document.querySelector('[data-testid=\"mcq-validation-outcome\"]')?.textContent?.includes('VALIDATION_PASSED')",
                    timeout=10000,
                )
                assert page.locator('button[data-mcq-decision="APPROVE"][data-mcq-formal="true"]').is_enabled()
                assert "REVALIDATED" in page.locator("#mcqQaSection").inner_text()
                page.screenshot(path=str(SCREENSHOT_DIR / "ei4r_revalidated_passed.png"), full_page=True)

                # Queue a durable batch and cancel it
                page.fill("#batchChapterInput", ch_id)
                page.fill("#batchTopicInput", topic_id)
                page.fill("#batchIdemInput", "ei4r-ui-batch-1")
                page.click("#btnCreateMcqBatch")
                page.wait_for_function(
                    "() => document.querySelector('#mcqBatchSection')?.textContent?.includes('QUEUED')",
                    timeout=10000,
                )
                page.locator('button[data-batch-cancel]').first.click()
                page.wait_for_function(
                    "() => document.querySelector('#mcqBatchSection')?.textContent?.includes('CANCELLED')",
                    timeout=10000,
                )
                page.screenshot(path=str(SCREENSHOT_DIR / "ei4r_batch_cancelled.png"), full_page=True)

                browser.close()
            print("EI-4R PLAYWRIGHT REVIEWER WORKFLOW E2E: PASS")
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
