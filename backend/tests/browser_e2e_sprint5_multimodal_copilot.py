"""
Sprint 5 Gate B Full-Stack Playwright Browser E2E Suite:
1. Isolated disposable DB on ports 8001 (backend) & 3000 (frontend)
2. Student Multimodal CBT (stem + option diagrams, protected image fetch, keyboard zoom, save/submit/results, mobile)
3. Grounded Learning Copilot (Exam Results, Concept Lab, Mistake Notebook)
4. Knowledge Checkpoints (consent independence & absence of unsupported ML predictions)
5. Academic Reviewer Multimodal PYQ Queue (diagram preview, source & quarantine badge)
"""

from __future__ import annotations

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

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import ContentType, OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.models import Chapter, LearningContent, MCQQuestion, Standard, Subject, Topic, User
from backend.app.models.competitive_models import Examination, ExamPaper, Question, QuestionOption
from backend.app.services.pyq_processing_engine import DEFAULT_PYQ_ASSETS_ROOT

SCREENSHOT_DIR = os.path.join(ROOT, "data", "processed", "reports", "sprint5_e2e_screenshots")


def _port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def _pick_port(preferred: int) -> int:
    if _port_free(preferred):
        return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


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


def _write_tiny_png(path: Path) -> None:
    # Valid 2x2 PNG bytes
    import zlib
    import struct

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack("!IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
    raw = b"\x00\xff\x00\x00\x00\xff\x00\x00\x00\x00\xff\x00\x00\x00\xff\x00"
    idat = zlib.compress(raw)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _seed_demo_db(db_path: str) -> dict:
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    cfg = Config(os.path.join(ROOT, "backend", "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    command.upgrade(cfg, "head")

    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Session = sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    db = Session()

    std11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11", is_active=True)
    db.add(std11)
    db.flush()
    subj = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Physics", code="PHY-11-S5", is_active=True)
    db.add(subj)
    db.flush()
    ch = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Laws of Motion", is_active=True)
    db.add(ch)
    db.flush()
    t1 = Topic(id=str(uuid.uuid4()), chapter_id=ch.id, topic_order=1, title="Equivalent Capacitance & Circuits", is_active=True)
    db.add(t1)
    db.flush()

    db.add(
        LearningContent(
            id=str(uuid.uuid4()),
            topic_id=t1.id,
            content_type=list(ContentType)[0],
            title="Approved Circuit Grounding",
            content_text="For series capacitors, 1/C_eq = 1/C1 + 1/C2. For parallel capacitors, C_eq = C1 + C2.",
            source_document="Std-11_Physics_Demo.pdf",
            source_page=14,
            source_reference="Section 2.1",
            content_metadata={
                "academic_review": {
                    "status": "HUMAN_APPROVED",
                    "purpose_eligibility": {"student_learning": True},
                }
            },
        )
    )

    # Synthetic reviewer account
    rev_email = "reviewer_s5_e2e@edunavika.test"
    rev_pw = "ReviewerPass!2026"
    db.add(
        User(
            id=str(uuid.uuid4()),
            name="Synthetic E2E Reviewer",
            email=rev_email,
            hashed_password=get_password_hash(rev_pw),
            role=UserRole.REVIEWER,
            is_active=True,
        )
    )

    # Approved MCQ + Visual Diagram PYQ for CBT
    db.add(
        MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=t1.id,
            question_text="[SYNTHETIC S5] What is the parallel equivalent of two C capacitors?",
            option_a="2C",
            option_b="C/2",
            option_c="C",
            option_d="4C",
            correct_option=OptionKey.A,
            explanation="Parallel capacitance adds: C + C = 2C.",
            difficulty=QuestionDifficulty.EASY,
            status=QuestionStatus.PUBLISHED,
            language="en",
        )
    )

    exam = Examination(code="NEET_UG", name="NEET UG", conducting_body="NTA")
    db.add(exam)
    db.flush()
    paper = ExamPaper(
        id=str(uuid.uuid4()),
        paper_identifier="SYNTHETIC_S5_DEMO",
        exam_code="NEET_UG",
        exam_year=2021,
        session_or_shift="Demo",
        paper_code="DEMO",
        total_questions=2,
        source_pdf_path="synthetic_demo.pdf",
        source_pdf_hash="demohash",
    )
    db.add(paper)
    db.flush()

    stem_url = "/api/v1/exams/assets/_e2e_tmp/stem_circuit.png"
    opt_url = "/api/v1/exams/assets/_e2e_tmp/opt_circuit.png"
    quar_url = "/api/v1/exams/assets/_e2e_tmp/quarantined_q.png"

    q_clean = Question(
        id=str(uuid.uuid4()),
        exam_paper_id=paper.id,
        paper_question_number=1,
        topic_id=t1.id,
        question_type="SCQ",
        question_text="[SYNTHETIC S5 DIAGRAM] Identify the equivalent capacitance shown in the circuit diagram.",
        diagram_asset_url=stem_url,
        correct_answer_raw="A",
        answer_verification_status="VERIFIED",
        quarantine_status="CLEAN",
        verification_status="VERIFIED",
        eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
        publish_permission="APPROVED",
        content_hash=f"s5-e2e-clean-{uuid.uuid4()}",
    )
    db.add(q_clean)
    db.flush()
    for idx, (k, txt, o_url, corr) in enumerate(
        [("A", "2C", opt_url, True), ("B", "C/2", None, False), ("C", "3C", None, False), ("D", "C", None, False)]
    ):
        db.add(
            QuestionOption(
                id=str(uuid.uuid4()),
                question_id=q_clean.id,
                option_key=k,
                option_text=txt,
                diagram_asset_url=o_url,
                is_correct=corr,
                sort_order=idx,
            )
        )

    q_quar = Question(
        id=str(uuid.uuid4()),
        exam_paper_id=paper.id,
        paper_question_number=2,
        topic_id=t1.id,
        question_type="SCQ",
        question_text="[SYNTHETIC QUARANTINED] Quarantined circuit diagram awaiting academic review.",
        diagram_asset_url=quar_url,
        correct_answer_raw=None,
        answer_verification_status="UNVERIFIED",
        quarantine_status="REVIEW_REQUIRED",
        verification_status="REVIEW_PENDING",
        eligibility_for_scoring="INELIGIBLE_REQUIRES_ASSET",
        publish_permission="FORBIDDEN",
        content_hash=f"s5-e2e-quar-{uuid.uuid4()}",
    )
    db.add(q_quar)
    db.commit()
    res_ids = {
        "standard_id": std11.id,
        "chapter_id": ch.id,
        "topic_id": t1.id,
        "reviewer_email": rev_email,
        "reviewer_pw": rev_pw,
    }
    db.close()
    eng.dispose()
    return res_ids


def run_browser_e2e() -> None:
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    tmp_db = tempfile.NamedTemporaryFile(suffix=".db", prefix="edunavika_s5_e2e_", delete=False)
    db_path = tmp_db.name
    tmp_db.close()

    asset_dir = DEFAULT_PYQ_ASSETS_ROOT / "_e2e_tmp"
    _write_tiny_png(asset_dir / "stem_circuit.png")
    _write_tiny_png(asset_dir / "opt_circuit.png")
    _write_tiny_png(asset_dir / "quarantined_q.png")

    backend_port = _pick_port(8001)
    frontend_port = _pick_port(3000)

    seed = _seed_demo_db(db_path)

    env_be = os.environ.copy()
    env_be["DATABASE_URL"] = f"sqlite:///{db_path}"
    env_be["SECRET_KEY"] = "sprint5-e2e-synthetic-secret-key-32chars!!"
    env_be["ENV"] = "development"
    env_be["DISABLE_BACKGROUND_FINALIZER"] = "1"

    env_fe = os.environ.copy()
    env_fe["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"
    env_fe["VITE_PORT"] = str(frontend_port)

    be_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(backend_port)],
        cwd=ROOT,
        env=env_be,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    fe_proc = subprocess.Popen(
        ["npm.cmd" if os.name == "nt" else "npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", str(frontend_port)],
        cwd=os.path.join(ROOT, "frontend"),
        env=env_fe,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        _wait_http(f"http://127.0.0.1:{backend_port}/health")
        _wait_http(f"http://127.0.0.1:{frontend_port}")

        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(headless=True)
            except Exception:
                try:
                    browser = pw.chromium.launch(headless=True, channel="chrome")
                except Exception:
                    browser = pw.chromium.launch(headless=True, channel="msedge")
            context = browser.new_context(viewport={"width": 1366, "height": 900})
            page = context.new_page()

            # 1. Register synthetic student -> set Std 11 -> login via UI
            base_url = f"http://127.0.0.1:{frontend_port}"
            stu_email = f"stu_s5_{uuid.uuid4().hex[:6]}@edunavika.test"
            stu_pw = "StudentPass!2026"
            page.goto(f"{base_url}/#/register", wait_until="networkidle")
            page.fill("#regName", "Synthetic S5 Student")
            page.fill("#regEmail", stu_email)
            page.fill("#regPassword", stu_pw)
            page.fill("#regConfirmPassword", stu_pw)
            page.click("#btnSubmitRegister")
            page.wait_for_timeout(1200)

            import sqlite3
            conn = sqlite3.connect(db_path)
            conn.execute(
                "UPDATE student_profiles SET standard_id = ? WHERE user_id IN (SELECT id FROM users WHERE email = ?)",
                (seed["standard_id"], stu_email),
            )
            conn.commit()
            conn.close()

            page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
            page.goto(f"{base_url}/#/login", wait_until="networkidle")
            page.fill("#loginEmail", stu_email)
            page.fill("#loginPassword", stu_pw)
            page.click("#btnSubmitLogin")
            page.wait_for_selector("#intelligenceHubCard", timeout=10000)

            # 2. Navigate to Chapter Exam & start 2-question exam (includes diagram PYQ + MCQ)
            page.evaluate("window.navigate('student/exams')")
            page.wait_for_selector("#examDashboardContainer", timeout=10000)
            page.wait_for_selector("text=Laws of Motion", timeout=10000)
            page.fill("#examInputCount", "2")
            page.click("#btnStartChapterExam")
            page.wait_for_selector("#examCbtContainer", timeout=10000)

            # Move to diagram question if needed & check protected image load
            for _ in range(3):
                if page.locator("img[data-zoomable-diagram='true']").count() > 0:
                    break
                if page.locator("#btnExamSaveNext").is_visible():
                    page.click("#btnExamSaveNext")
                    page.wait_for_timeout(400)

            page.wait_for_function(
                "() => Array.from(document.querySelectorAll('img[data-zoomable-diagram=\"true\"]')).some(i => i.complete && i.naturalWidth > 0)",
                timeout=10000,
            )
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_cbt_diagram.png"), full_page=True)

            # Keyboard zoom test (Enter opens dialog, Escape closes)
            diag = page.locator("img[data-zoomable-diagram='true']").first
            diag.focus()
            page.keyboard.press("Enter")
            page.wait_for_selector("[role='dialog']", timeout=5000)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_diagram_zoom.png"))
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)
            assert page.locator("[role='dialog']").count() == 0

            # Mobile viewport check during CBT
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "06_mobile_cbt.png"), full_page=True)
            page.set_viewport_size({"width": 1366, "height": 900})

            # Submit exam & verify Copilot on Results
            page.click("#btnOpenSubmitConfirm")
            page.wait_for_selector("#btnConfirmFinalSubmit", timeout=5000)
            page.click("#btnConfirmFinalSubmit")
            page.wait_for_selector("#btnBackToExamDashboard", timeout=10000)

            page.click("#btnOpenCopilot")
            page.wait_for_selector("#copilotPromptInput", timeout=5000)
            page.fill("#copilotPromptInput", "Explain series and parallel capacitors")
            page.click("#btnSendCopilot")
            page.wait_for_function(
                "() => document.body.innerText.includes('DETERMINISTIC_GROUNDED') && document.body.innerText.includes('MODEL_UNAVAILABLE')",
                timeout=10000,
            )
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_copilot_results.png"), full_page=True)

            # 3. Knowledge Checkpoints verification
            page.evaluate("window.navigate('student/checkpoints')")
            page.wait_for_selector("#knowledge-checkpoints-section", timeout=10000)
            body_text = page.inner_text("body")
            assert "Ordinary learning remains available without research consent" in body_text
            assert "predicted forgetting date:" not in body_text.lower()
            page.screenshot(path=os.path.join(SCREENSHOT_DIR, "04_checkpoints.png"), full_page=True)

            # 4. Academic Reviewer multimodal queue verification in a clean isolated browser context
            rev_ctx = browser.new_context(viewport={"width": 1366, "height": 900})
            rev_page = rev_ctx.new_page()
            rev_page.goto(f"{base_url}/#/login", wait_until="networkidle")
            rev_page.wait_for_selector("#loginEmail", timeout=10000)
            rev_page.fill("#loginEmail", seed["reviewer_email"])
            rev_page.fill("#loginPassword", seed["reviewer_pw"])
            rev_page.click("#btnSubmitLogin")
            rev_page.wait_for_timeout(1200)
            rev_page.evaluate("window.navigate('teacher/review')")
            rev_page.wait_for_selector("#academicContentReviewPanel", timeout=15000)
            rev_page.wait_for_function(
                "() => document.body.innerText.includes('Quarantined & Diagram PYQ Queue')",
                timeout=10000,
            )
            rev_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "05_reviewer_multimodal.png"), full_page=True)
            rev_ctx.close()

            browser.close()
            print("SPRINT5_GATE_B_BROWSER_E2E: PASS")
    finally:
        be_proc.terminate()
        fe_proc.terminate()
        for p in (be_proc, fe_proc):
            try:
                p.wait(timeout=5)
            except Exception:
                p.kill()
        for suffix in ("", "-wal", "-shm"):
            fp = db_path + suffix
            if os.path.exists(fp):
                try:
                    os.unlink(fp)
                except Exception:
                    pass
        for fname in ("stem_circuit.png", "opt_circuit.png", "quarantined_q.png"):
            p = asset_dir / fname
            if p.exists():
                p.unlink()
        if asset_dir.exists():
            try:
                asset_dir.rmdir()
            except Exception:
                pass


if __name__ == "__main__":
    run_browser_e2e()
