"""
Sprint 5 Batch 2: Multimodal PYQ layout-aware segmentation, NEET visual recovery,
and controlled visual asset serving security tests.
"""

from __future__ import annotations

from pathlib import Path
import uuid

from backend.app.core.security import create_access_token
from backend.app.models.competitive_models import Examination, ExamPaper, Question
from backend.app.services.pyq_processing_engine import DEFAULT_PYQ_ASSETS_ROOT, PYQProcessingEngine


import pytest
@pytest.mark.native_pymupdf
def test_jee_advanced_layout_aware_segmentation_prevents_collapse(db_session, tmp_path):
    pdf_path = Path("GSEB-Dataset/Dataset/Dataset/jee/2023_1_English.pdf")
    if not pdf_path.exists():
        return

    eng = PYQProcessingEngine(db_session)
    res = eng.parse_local_jee_advanced_pdf(pdf_path, assets_root=tmp_path / "assets")
    assert res["segmented_total"] >= 45
    assert res["extracted_unverified"] >= 45
    assert sum(res["question_types"].values()) == res["segmented_total"]

    rows = db_session.query(Question).all()
    assert len(rows) >= 45
    assert all(q.answer_verification_status == "UNVERIFIED" for q in rows)
    assert all(q.quarantine_status == "REVIEW_REQUIRED" for q in rows)
    assert all(q.eligibility_for_scoring == "INELIGIBLE_UNVERIFIED_KEY" for q in rows)


@pytest.mark.native_pymupdf
def test_neet_2021_visual_asset_recovery_keeps_quarantine(db_session, tmp_path):
    audit_path = Path("data/processed/neet_2021_quality_audit.json")
    pdf_path = Path("GSEB-Dataset/Dataset/Dataset/Neet/neet-2021.pdf")
    if not audit_path.exists() or not pdf_path.exists():
        return

    eng = PYQProcessingEngine(db_session)
    eng.process_neet_2021_audit(audit_path=audit_path, limit=30)
    rec = eng.recover_neet_2021_visual_assets(
        pdf_path=pdf_path,
        audit_path=audit_path,
        assets_root=tmp_path / "pyq_assets",
    )
    assert rec["quarantined_total"] >= 1
    assert rec["recovered_visual_assets"] == rec["quarantined_total"]

    q4 = db_session.query(Question).filter(Question.paper_question_number == 4).first()
    assert q4 is not None
    assert q4.diagram_asset_url == "/api/v1/exams/assets/neet_2021_m4/q4.png"
    assert q4.quarantine_status == "REVIEW_REQUIRED"
    assert (tmp_path / "pyq_assets" / "neet_2021_m4" / "q4.png").is_file()


def test_pyq_visual_asset_anonymous_and_unbound_token_denied(client, seed_data):
    anon = client.get("/api/v1/exams/assets/_test_tmp/sample.png")
    assert anon.status_code == 401

    forged = create_access_token(subject=seed_data["student_user"].id, session_id=str(uuid.uuid4()), token_version=1)
    unbound = client.get(
        "/api/v1/exams/assets/_test_tmp/sample.png",
        headers={"Authorization": f"Bearer {forged}"},
    )
    assert unbound.status_code == 401


def test_pyq_visual_asset_traversal_and_validation_boundaries(client, teacher_auth_headers):
    test_dir = DEFAULT_PYQ_ASSETS_ROOT / "_test_tmp_sec"
    test_dir.mkdir(parents=True, exist_ok=True)
    png_file = test_dir / "sample.png"
    png_file.write_bytes(b"\x89PNG\r\n\x1a\n")

    try:
        # Encoded and double-encoded path traversal
        trav1 = client.get("/api/v1/exams/assets/..%2F..%2Fbackend/app/main.py", headers=teacher_auth_headers)
        assert trav1.status_code == 403

        trav2 = client.get("/api/v1/exams/assets/%252e%252e%252fbackend/app/main.py", headers=teacher_auth_headers)
        assert trav2.status_code == 403

        # Windows separator & leading slash rejected
        win_sep = client.get("/api/v1/exams/assets/_test_tmp_sec%5Csample.png", headers=teacher_auth_headers)
        assert win_sep.status_code == 400

        abs_path = client.get("/api/v1/exams/assets//etc/passwd", headers=teacher_auth_headers)
        assert abs_path.status_code == 400

        # Unsupported extension rejected after authentication
        bad_ext = client.get("/api/v1/exams/assets/_test_tmp_sec/sample.txt", headers=teacher_auth_headers)
        assert bad_ext.status_code == 400

        # Nonexistent safe asset path returns 404
        missing = client.get("/api/v1/exams/assets/_test_tmp_sec/missing.png", headers=teacher_auth_headers)
        assert missing.status_code == 404
    finally:
        if png_file.exists():
            png_file.unlink()
        if test_dir.exists():
            test_dir.rmdir()


def test_pyq_visual_asset_quarantine_and_role_authorization(
    client,
    db_session,
    seed_data,
    student_auth_headers,
    teacher_auth_headers,
):
    exam = Examination(code="NEET_UG", name="NEET UG", conducting_body="NTA")
    db_session.add(exam)
    db_session.flush()
    paper = ExamPaper(
        id=str(uuid.uuid4()),
        paper_identifier="NEET_ASSET_SEC_TEST",
        exam_code="NEET_UG",
        exam_year=2021,
        session_or_shift="M4",
        paper_code="M4",
        total_questions=2,
        source_pdf_path="test.pdf",
        source_pdf_hash="hash",
    )
    db_session.add(paper)
    db_session.flush()

    test_dir = DEFAULT_PYQ_ASSETS_ROOT / "_test_tmp_role"
    test_dir.mkdir(parents=True, exist_ok=True)
    q_png = test_dir / "quarantined.png"
    a_png = test_dir / "approved.png"
    q_png.write_bytes(b"\x89PNG\r\n\x1a\n")
    a_png.write_bytes(b"\x89PNG\r\n\x1a\n")

    db_session.add(
        Question(
            id=str(uuid.uuid4()),
            exam_paper_id=paper.id,
            paper_question_number=1,
            topic_id=seed_data["topic"].id,
            question_type="SCQ",
            question_text="Quarantined question",
            diagram_asset_url="/api/v1/exams/assets/_test_tmp_role/quarantined.png",
            quarantine_status="REVIEW_REQUIRED",
            publish_permission="FORBIDDEN",
            verification_status="REVIEW_PENDING",
            eligibility_for_scoring="INELIGIBLE_REQUIRES_ASSET",
            content_hash=f"h-q-{uuid.uuid4()}",
        )
    )
    db_session.add(
        Question(
            id=str(uuid.uuid4()),
            exam_paper_id=paper.id,
            paper_question_number=2,
            topic_id=seed_data["topic"].id,
            question_type="SCQ",
            question_text="Approved question",
            diagram_asset_url="/api/v1/exams/assets/_test_tmp_role/approved.png",
            quarantine_status="CLEAN",
            publish_permission="APPROVED",
            rights_status="CLEARED",
            answer_verification_status="VERIFIED",
            verification_status="VERIFIED",
            eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
            content_hash=f"h-a-{uuid.uuid4()}",
        )
    )
    db_session.commit()

    try:
        # Student cannot access quarantined asset
        stu_q = client.get("/api/v1/exams/assets/_test_tmp_role/quarantined.png", headers=student_auth_headers)
        assert stu_q.status_code == 403

        # Reviewer/Teacher CAN inspect quarantined asset for academic review
        rev_q = client.get("/api/v1/exams/assets/_test_tmp_role/quarantined.png", headers=teacher_auth_headers)
        assert rev_q.status_code == 200
        assert rev_q.headers["content-type"].startswith("image/png")

        # Student CAN access approved & clean asset
        stu_a = client.get("/api/v1/exams/assets/_test_tmp_role/approved.png", headers=student_auth_headers)
        assert stu_a.status_code == 200
        assert stu_a.headers["content-type"].startswith("image/png")
    finally:
        for p in (q_png, a_png):
            if p.exists():
                p.unlink()
        if test_dir.exists():
            test_dir.rmdir()
