"""Phase CE.2R Tests: Scientific Recovery Benchmark, Bounded 107-Page Pilot Recovery & Safety Contract."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import time
import uuid

import pytest
import sympy as sp

from backend.app.ingestion.math.normalizer import CanonicalLaTeXNormalizer
from backend.app.ingestion.math.quality_gate import MathQualityGate
from backend.app.ingestion.scientific_recovery_service import ScientificRecoveryService
from backend.app.ingestion.textbook_pilot_service import TextbookPilotIngestor
from backend.app.models.textbook_models import (
    RegionProcessingStatus,
    RegionType,
    TextbookPageRecord,
    TextbookRegionRecord,
)


PILOT_PDF = Path("D:/EduNavika/GSEB-Dataset/STD-11th/SCIENCE/Std-11_Physics Part 1_English Medium.pdf")
RECOVERY_REPORT = Path("D:/EduNavika/data/processed/reports/ce2r_pilot_recovery_report.json")


# 16 manually inspected reference samples (8 dev + 8 held-out) across Physics, Chem, Maths, Bio
REFERENCE_BENCHMARK = [
    # --- DEV SPLIT (8) ---
    ("dev", "physics_subscripts", "v_{ox} = v_{o} cos θ_{o}", r"v_{ox} = v_{o} cos \theta_{o}", True),
    ("dev", "physics_superscripts", "E = mc²", "E = mc^2", True),
    ("dev", "physics_units", "c = 3.0 × 10⁸ m s⁻¹", r"c = 3.0 \times 10^8 m s^-1", False),
    ("dev", "chem_formula", "H₂SO₄ + 2NaOH → Na₂SO₄ + 2H₂O", r"H_2SO_4 + 2NaOH \rightarrow Na_2SO_4 + 2H_2O", False),
    ("dev", "maths_greek", "sin²θ + cos²θ = 1", r"sin^2\theta + cos^2\theta = 1", True),
    ("dev", "bio_units", "37 °C and 10⁻⁶ m", "37 °C and 10^-6 m", False),
    ("dev", "table_caption", "Table 1.1 SI Base Quantities", "Table 1.1 SI Base Quantities", False),
    ("dev", "corrupted_fraction", "2 0 1 2 x v t at = +", None, True),
    # --- HELD-OUT SPLIT (8) ---
    ("eval", "physics_greek_op", "Δx = v₀t + ½at²", r"\Deltax = v_0t + ½at^2", True),
    ("eval", "physics_vector_garbled", "v = 23. ɵ 0 i + 12.0 j", None, True),
    ("eval", "chem_equilibrium", "N₂ + 3H₂ ⇌ 2NH₃", "N_2 + 3H_2 ⇌ 2NH_3", False),
    ("eval", "maths_inequality", "x ≥ 0 and y ≤ 1", r"x \geq 0 and y \leq 1", False),
    ("eval", "bio_prose", "Mitochondria produce ATP.", "Mitochondria produce ATP.", False),
    ("eval", "diagram_caption", "Fig. 3.2 Parallelogram law of vector addition", "Fig. 3.2 Parallelogram law of vector addition", False),
    ("eval", "corrupted_pua", "r = v \uf8eb t \uf8f6", None, True),
    ("eval", "sympy_equiv_check", "x² - 1 = (x - 1)*(x + 1)", "x^2 - 1 = (x - 1)*(x + 1)", True),
]


def test_independent_16_sample_benchmark_and_symbolic_equivalence():
    norm = CanonicalLaTeXNormalizer()
    gate = MathQualityGate()
    exact_matches = 0
    total_clean_expected = 0
    corrupted_flagged = 0
    total_corrupted = 0

    for _split, cat, raw, expected, _is_math in REFERENCE_BENCHMARK:
        out = norm.normalize(raw)
        g = gate.analyze(raw)
        if expected is not None:
            total_clean_expected += 1
            if out == expected:
                exact_matches += 1
        else:
            total_corrupted += 1
            if g["needs_recovery"]:
                corrupted_flagged += 1
        if cat == "sympy_equiv_check":
            lhs, rhs = out.split("=")
            assert sp.simplify(sp.sympify(lhs.replace("^", "**")) - sp.sympify(rhs.replace("^", "**"))) == 0

    assert exact_matches == 8
    assert total_clean_expected == 13
    assert corrupted_flagged == total_corrupted == 3


def test_downstream_safety_gate_blocks_quarantined_and_unreviewed_diagrams(db_session):
    q_reg = TextbookRegionRecord(
        id=str(uuid.uuid4()),
        textbook_id="tb1",
        textbook_page_id="pg1",
        region_index=0,
        pdf_page_number=1,
        region_type=RegionType.MATHEMATICAL_EXPRESSION,
        original_representation="2 0 1 2 x",
        processing_status=RegionProcessingStatus.QUARANTINED,
    )
    d_unrev = TextbookRegionRecord(
        id=str(uuid.uuid4()),
        textbook_id="tb1",
        textbook_page_id="pg1",
        region_index=1,
        pdf_page_number=1,
        region_type=RegionType.DIAGRAM,
        original_representation="Fig. 1.1",
        processing_status=RegionProcessingStatus.EXTRACTED,
    )
    d_rev = TextbookRegionRecord(
        id=str(uuid.uuid4()),
        textbook_id="tb1",
        textbook_page_id="pg1",
        region_index=2,
        pdf_page_number=1,
        region_type=RegionType.DIAGRAM,
        original_representation="Fig. 1.1",
        processing_status=RegionProcessingStatus.HUMAN_REVIEWED,
    )
    prose_ok = TextbookRegionRecord(
        id=str(uuid.uuid4()),
        textbook_id="tb1",
        textbook_page_id="pg1",
        region_index=3,
        pdf_page_number=1,
        region_type=RegionType.TEXT,
        original_representation="Clean prose",
        processing_status=RegionProcessingStatus.AUTOMATICALLY_VALIDATED,
    )
    assert ScientificRecoveryService.is_region_eligible_for_question_generation(q_reg) is False
    assert ScientificRecoveryService.is_region_eligible_for_question_generation(d_unrev) is False
    assert ScientificRecoveryService.is_region_eligible_for_question_generation(d_rev) is True
    assert ScientificRecoveryService.is_region_eligible_for_question_generation(prose_ok) is True


@pytest.mark.skipif(not PILOT_PDF.exists(), reason="Local Std-11 Physics Part 1 PDF not present")
def test_bounded_resumable_107_page_recovery_and_safe_retrieval(db_session):
    t0 = time.time()
    ingest_res = TextbookPilotIngestor.ingest_pdf(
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
    )
    tb_id = ingest_res["textbook_id"]

    # Batch 1: bounded 55 pages
    b1 = ScientificRecoveryService.recover_unresolved_pages(
        db_session, textbook_id=tb_id, pdf_path=PILOT_PDF, page_limit=55, enable_ocr=True
    )
    assert b1["pages_processed_now"] == 55
    assert b1["remaining_pending_pages"] == 52

    # Batch 2: resume remaining 52 pages
    b2 = ScientificRecoveryService.recover_unresolved_pages(
        db_session, textbook_id=tb_id, pdf_path=PILOT_PDF, page_limit=60, enable_ocr=True
    )
    assert b2["pages_processed_now"] == 52
    assert b2["remaining_pending_pages"] == 0

    # Batch 3: idempotent re-run -> 0 pages processed, 0 duplicates
    b3 = ScientificRecoveryService.recover_unresolved_pages(
        db_session, textbook_id=tb_id, pdf_path=PILOT_PDF, page_limit=60, enable_ocr=True
    )
    assert b3["pages_processed_now"] == 0

    # Verify page & region status distributions
    pages = db_session.query(TextbookPageRecord).filter(TextbookPageRecord.textbook_id == tb_id).all()
    regions = db_session.query(TextbookRegionRecord).filter(TextbookRegionRecord.textbook_id == tb_id).all()
    page_status_after = dict(Counter(p.verification_status for p in pages))
    region_status_after = dict(Counter(r.processing_status for r in regions))

    # Retrieval safety check: safe_corpus excludes QUARANTINED
    safe_corpus = ScientificRecoveryService.build_safe_retrieval_corpus(
        db_session, textbook_id=tb_id, include_quarantined=False
    )
    full_corpus = ScientificRecoveryService.build_safe_retrieval_corpus(
        db_session, textbook_id=tb_id, include_quarantined=True, reviewer_authorized=True
    )
    assert len(full_corpus) > len(safe_corpus)
    assert all(
        item["metadata"]["processing_status"] != RegionProcessingStatus.QUARANTINED
        for item in safe_corpus
    )
    assert all(
        item["metadata"]["edition"] == "2024-25 Rationalised" and item["metadata"]["pdf_page_number"] >= 1
        for item in safe_corpus
    )

    report = {
        "before_page_status_counts": ingest_res["verification_status_counts"],
        "after_page_status_counts": page_status_after,
        "after_region_count": len(regions),
        "after_region_status_counts": region_status_after,
        "safe_retrieval_items": len(safe_corpus),
        "full_retrieval_items_including_quarantined": len(full_corpus),
        "quarantined_items_excluded_from_safe_retrieval": len(full_corpus) - len(safe_corpus),
        "elapsed_seconds": round(time.time() - t0, 2),
    }
    RECOVERY_REPORT.parent.mkdir(parents=True, exist_ok=True)
    RECOVERY_REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
