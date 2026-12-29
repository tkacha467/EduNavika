"""Phase CE.2 Batch 2 & 3 Tests: Versioned Textbook Architecture, Pilot Ingestion & Grounded Retrieval."""

from __future__ import annotations

import json
from pathlib import Path
import uuid

import pytest

from backend.app.ingestion.textbook_pilot_service import TextbookPilotIngestor
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.models.textbook_models import CurriculumConcept, TextbookPageRecord, TextbookVolume
from backend.app.retrieval.lexical.bm25 import BM25Retriever


PILOT_PDF = Path("D:/EduNavika/GSEB-Dataset/STD-11th/SCIENCE/Std-11_Physics Part 1_English Medium.pdf")
PILOT_REPORT = Path("D:/EduNavika/data/processed/reports/ce2_pilot_std11_physics_p1_report.json")


def test_grade10_curriculum_preserved_alongside_versioned_textbook(db_session):
    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Standard 10")
    db_session.add(std10)
    db_session.flush()
    subj10 = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science & Technology", code="SCI10")
    db_session.add(subj10)
    db_session.flush()
    ch10 = Chapter(id=str(uuid.uuid4()), subject_id=subj10.id, chapter_number=1, title="Chemical Reactions")
    db_session.add(ch10)
    db_session.commit()

    assert db_session.query(Chapter).filter(Chapter.subject_id == subj10.id).count() == 1


@pytest.mark.skipif(not PILOT_PDF.exists(), reason="Local Std-11 Physics Part 1 PDF not present")
def test_std11_physics_part1_complete_pilot_ingestion_idempotency_and_retrieval(db_session):
    # 1. First complete 186-page ingestion into isolated test DB
    res1 = TextbookPilotIngestor.ingest_pdf(
        db_session,
        pdf_path=PILOT_PDF,
        standard_grade=11,
        subject_name="Physics",
        subject_code="PHY11",
        title="Physics Part 1 (Class XI)",
        edition="2024-25 Rationalised",
        volume_part="Part 1",
        language="en",
        publisher="NCERT/GSEB",
        publication_year=2025,
        source_url="https://ncert.nic.in/textbook.php",
    )

    assert res1["total_pages_processed"] == 186
    assert res1["chapters_reconciled"] == 7
    # Updated 58 -> 59 in Stage 1.6.1: fixing chapter-opening sidebar 'Exercises' guard
    # genuinely recovered Ch 3 section '3.6 VECTOR ADDITION – ANALYTICAL' (PDF p.50 / printed p.33).
    assert res1["topics_reconciled"] == 59
    assert db_session.query(TextbookVolume).count() == 1
    assert db_session.query(TextbookPageRecord).count() == 186
    # Ensure corrupted math pages are flagged NEEDS_MATH_REVIEW, never silently marked VERIFIED
    assert res1["verification_status_counts"].get("NEEDS_MATH_REVIEW", 0) > 0

    # 2. Idempotent second run -> ZERO duplicates
    lc_before = db_session.query(LearningContent).count()
    res2 = TextbookPilotIngestor.ingest_pdf(
        db_session,
        pdf_path=PILOT_PDF,
        standard_grade=11,
        subject_name="Physics",
        subject_code="PHY11",
        title="Physics Part 1 (Class XI)",
        edition="2024-25 Rationalised",
        volume_part="Part 1",
        language="en",
        publisher="NCERT/GSEB",
        publication_year=2025,
        source_url="https://ncert.nic.in/textbook.php",
    )
    assert res2["concepts_created"] == 0
    assert db_session.query(TextbookVolume).count() == 1
    assert db_session.query(TextbookPageRecord).count() == 186
    assert db_session.query(Chapter).count() == 7
    assert db_session.query(Topic).count() == 59
    assert db_session.query(CurriculumConcept).count() == 59
    assert db_session.query(LearningContent).count() == lc_before

    # 3. Grounded BM25 retrieval across all 7 chapters
    pages = (
        db_session.query(TextbookPageRecord)
        .filter(TextbookPageRecord.chapter_id.isnot(None))
        .order_by(TextbookPageRecord.pdf_page_number.asc())
        .all()
    )
    ch_map = {c.id: c.chapter_number for c in db_session.query(Chapter).all()}

    retriever = BM25Retriever()
    texts = [p.cleaned_text for p in pages if p.cleaned_text.strip()]
    metas = [
        {"pdf_page_number": p.pdf_page_number, "chapter_number": ch_map.get(p.chapter_id), "status": p.verification_status}
        for p in pages
        if p.cleaned_text.strip()
    ]
    retriever.add(texts, metas)

    chapter_queries = [
        (1, "dimensional analysis significant figures international system of units"),
        (2, "instantaneous velocity acceleration uniformly accelerated motion straight line"),
        (3, "projectile motion uniform circular motion scalars vectors plane"),
        (4, "Newton first law inertia conservation of momentum circular motion"),
        (5, "work-energy theorem kinetic energy potential energy spring collisions"),
        (6, "centre of mass torque angular momentum moment of inertia rotational"),
        (7, "Kepler laws universal law of gravitation escape speed satellite"),
    ]
    retrieval_evidence = []
    for expected_ch, q in chapter_queries:
        hits = retriever.search(q, top_k=3)
        assert len(hits) >= 1
        top_meta = hits[0]["metadata"]
        top_ch = top_meta["chapter_number"]
        assert top_ch == expected_ch, f"Expected Ch {expected_ch} for '{q}', got Ch {top_ch}"
        retrieval_evidence.append(
            {
                "expected_chapter": expected_ch,
                "query": q,
                "top_hit_chapter": top_ch,
                "top_hit_pdf_page": top_meta["pdf_page_number"],
                "top_hit_score": round(float(hits[0]["score"]), 3),
            }
        )

    res1["grounded_retrieval_evidence"] = retrieval_evidence
    PILOT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    PILOT_REPORT.write_text(json.dumps(res1, indent=2), encoding="utf-8")
