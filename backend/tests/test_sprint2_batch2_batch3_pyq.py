"""
Focused tests for Sprint 2 Batches 2 & 3 — Granular PYQ Manifest & Verified Processing Engine.
"""

from __future__ import annotations

from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base
from backend.app.models.competitive_models import Question
from backend.app.services.chapter_exam_service import ChapterExamService
from backend.app.services.pyq_manifest_service import build_granular_pyq_manifest
from backend.app.services.pyq_processing_engine import (
    PYQProcessingEngine,
    write_processing_checkpoint,
)


def test_granular_manifest_and_pyq_processing_engine(tmp_path):
    # 1. Batch 2 Granular Manifest
    manifest_out = tmp_path / "granular.json"
    granular = build_granular_pyq_manifest(output_path=manifest_out)
    assert manifest_out.exists()
    assert granular["summary"]["total_granular_records"] == 71
    assert granular["summary"]["complete_verified_count"] == 1
    assert granular["summary"]["local_pdf_only_count"] == 45
    assert granular["summary"]["missing_count"] == 25

    # 2. Batch 3 Processing Engine in isolated DB
    db_path = tmp_path / "pyq_engine.db"
    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    SessionLocal = sessionmaker(bind=eng)

    with SessionLocal() as db:
        engine = PYQProcessingEngine(db)

        # Process NEET 2021 Booklet M4 (first 25 items) + verify idempotency
        neet_res = engine.process_neet_2021_audit(limit=25)
        assert neet_res["processed"] == 25
        assert neet_res["verified_eligible"] > 0
        neet_res_2 = engine.process_neet_2021_audit(limit=25)
        assert neet_res_2["skipped_duplicates"] == neet_res["verified_eligible"] + neet_res["review_pending"]

        # Process local JEE Advanced 2023 Paper 1 PDF (first 6 pages) -> must stay UNVERIFIED
        jee_pdf = Path("GSEB-Dataset/Dataset/Dataset/jee/2023_1_English.pdf")
        if jee_pdf.exists():
            jee_res = engine.parse_local_jee_advanced_pdf(jee_pdf, max_pages=6)
            assert jee_res["extracted_unverified"] >= 1
            unverified_qs = (
                db.query(Question)
                .filter(
                    Question.answer_verification_status == "UNVERIFIED",
                    Question.exam_paper.has(paper_identifier=jee_res["paper_identifier"]),
                )
                .all()
            )
            assert len(unverified_qs) == jee_res["extracted_unverified"]
            assert all(q.eligibility_for_scoring == "INELIGIBLE_UNVERIFIED_KEY" for q in unverified_qs)

            # Confirm ChapterExamService NEVER exposes unverified JEE questions
            exam_svc = ChapterExamService(db)
            pool = exam_svc._collect_eligible_pool(
                chapter_ids=[unverified_qs[0].topic.chapter_id],
                student_id="stu-check",
            )
            unverified_ids = {q.id for q in unverified_qs}
            assert all(c["question_id"] not in unverified_ids for c in pool["candidates"])

            # Reconcile explicit official key for first extracted question + BONUS item
            first_qnum = unverified_qs[0].paper_question_number or 1
            rec_res = engine.reconcile_official_answer_key(
                paper_identifier=jee_res["paper_identifier"],
                key_entries={
                    first_qnum: {"official_status": "BONUS", "answer": "BONUS", "evidence": "IIT JAB Final Key"}
                },
                verified_by="academic_reviewer_1",
                policy_version="IIT_JAB_2023_FINAL",
            )
            assert rec_res["updated"] >= 1
            assert rec_res["dropped_or_bonus"] >= 1

        cp = write_processing_checkpoint(
            {"neet": neet_res},
            output_path=tmp_path / "checkpoint.json",
        )
        assert cp.exists()
