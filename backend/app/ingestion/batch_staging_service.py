"""
Controlled Curriculum Batch-Ingestion & Staging Contract (Phase CE.3A).

Separates ingestion/quality assessment from academic review and student publication.
Supports per-book processing, per-page checkpoints, region retries, duplicate
prevention, processing-version tracking, and explicit publication gates.
"""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
from typing import Any, Dict, List
import uuid

from sqlalchemy.orm import Session

from backend.app.ingestion.content_eligibility import TextbookLifecycleStage
from backend.app.ingestion.scientific_recovery_service import ScientificRecoveryService
from backend.app.ingestion.textbook_pilot_service import TextbookPilotIngestor
from backend.app.models.textbook_models import TextbookPageRecord, TextbookRegionRecord, TextbookVolume

_REPO_ROOT = Path(__file__).resolve().parents[3]


def build_13_textbook_staging_manifest(
    ce1_inventory_path: Path = _REPO_ROOT / "data/processed/reports/ce1_corpus_inventory.json",
    output_path: Path = _REPO_ROOT / "data/processed/reports/ce3a_13_textbooks_staging_manifest.json",
) -> Dict[str, Any]:
    """Build the 13-textbook controlled staging manifest from CE.1 inventory."""
    inv = json.loads(ce1_inventory_path.read_text(encoding="utf-8"))
    books: List[Dict[str, Any]] = []
    for idx, tb in enumerate(inv["textbooks_std_11_12"], start=1):
        years = tb.get("years_mentioned_in_front_matter", [])
        imp = tb.get("imprint_flags", {})
        if not years and not imp.get("ncert") and not imp.get("gseb"):
            edition_status = "EDITION_UNVERIFIED_REQUIRES_NCERT_CHECK"
            edition_label = "UNVERIFIED"
        elif any(y in ("2023", "2024", "2025") for y in years):
            edition_status = "GSEB_NCERT_REPRINT_NEEDS_PAGE_RECONCILIATION"
            edition_label = f"GSEB/NCERT ({max(years)})"
        else:
            edition_status = "LEGACY_2020_NCERT_CHECK_RATIONALISATION"
            edition_label = f"NCERT ({max(years) if years else 'unknown'})"

        is_pilot_phys = tb["standard"] == 11 and tb["subject"] == "Physics" and tb["volume"] == "Part 1"
        is_pilot_maths = tb["standard"] == 11 and tb["subject"] == "Mathematics"
        stage = (
            TextbookLifecycleStage.QUALITY_ASSESSED.value
            if (is_pilot_phys or is_pilot_maths)
            else TextbookLifecycleStage.DISCOVERED.value
        )

        pc = tb.get("page_classification", {})
        books.append(
            {
                "book_id": f"std{tb['standard']}_{tb['subject'].lower()}_{idx:02d}",
                "standard": tb["standard"],
                "subject": tb["subject"],
                "volume": tb["volume"],
                "language": "en",
                "edition": edition_label,
                "edition_verification_status": edition_status,
                "source_imprint_flags": imp,
                "local_file_path": tb["local_path"],
                "document_sha256": tb["sha256"],
                "page_count": tb["page_count"],
                "expected_chapter_inventory_status": "RECONCILED_7_CH" if is_pilot_phys else "PENDING_STAGING",
                "extraction_status": "EXTRACTED" if (is_pilot_phys or is_pilot_maths) else "NOT_STARTED",
                "quality_status": stage,
                "review_backlog_summary": {
                    "scanned_image_only_pages": pc.get("scanned_image_only", 0),
                    "mixed_layout_pages": pc.get("mixed_layout_text_plus_visual", 0),
                    "pages_with_math_or_chem_symbols": pc.get("pages_with_math_or_chem_symbols", 0),
                },
            }
        )

    manifest = {
        "manifest_version": "ce3a-v1.0",
        "total_books": len(books),
        "total_pages": sum(b["page_count"] for b in books),
        "books": books,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


class BatchIngestionCoordinator:
    """Per-book, checkpointed, idempotent staging & publication gate coordinator."""

    @staticmethod
    def stage_single_book(
        db: Session,
        *,
        pdf_path: Path,
        standard_grade: int,
        subject_name: str,
        subject_code: str,
        title: str,
        edition: str,
        volume_part: str,
        language: str = "en",
        publisher: str = "NCERT/GSEB",
        publication_year: int | None = None,
    ) -> Dict[str, Any]:
        res = TextbookPilotIngestor.ingest_pdf(
            db,
            pdf_path=pdf_path,
            standard_grade=standard_grade,
            subject_name=subject_name,
            subject_code=subject_code,
            title=title,
            edition=edition,
            volume_part=volume_part,
            language=language,
            publisher=publisher,
            publication_year=publication_year,
        )
        # Never auto-publish
        tb = db.query(TextbookVolume).filter(TextbookVolume.id == res["textbook_id"]).first()
        if tb and tb.publication_stage == TextbookLifecycleStage.PUBLISHED.value:
            tb.publication_stage = TextbookLifecycleStage.STAGED_FOR_REVIEW.value
            db.commit()
        return res

    @staticmethod
    def get_book_diagnostics(db: Session, *, textbook_id: str) -> Dict[str, Any]:
        tb = db.query(TextbookVolume).filter(TextbookVolume.id == textbook_id).first()
        if not tb:
            return {}
        pages = db.query(TextbookPageRecord).filter(TextbookPageRecord.textbook_id == textbook_id).all()
        regions = db.query(TextbookRegionRecord).filter(TextbookRegionRecord.textbook_id == textbook_id).all()
        return {
            "textbook_id": tb.id,
            "title": tb.title,
            "edition": tb.edition,
            "publication_stage": tb.publication_stage,
            "expected_page_count": tb.page_count,
            "persisted_pages": len(pages),
            "page_status_counts": dict(Counter(p.verification_status for p in pages)),
            "persisted_regions": len(regions),
            "region_status_counts": dict(Counter(r.processing_status for r in regions)),
            "processing_versions": sorted({r.processing_version for r in regions}),
        }

    @staticmethod
    def promote_stage(
        db: Session,
        *,
        textbook_id: str,
        target_stage: TextbookLifecycleStage,
        reviewer_authorized: bool = False,
    ) -> str:
        if target_stage in (
            TextbookLifecycleStage.APPROVED_FOR_SPECIFIC_USE,
            TextbookLifecycleStage.PUBLISHED,
        ) and not reviewer_authorized:
            raise PermissionError("Explicit reviewer/admin authorization required to approve or publish.")

        tb = db.query(TextbookVolume).filter(TextbookVolume.id == textbook_id).first()
        if not tb:
            raise ValueError(f"TextbookVolume {textbook_id} not found.")

        if target_stage == TextbookLifecycleStage.PUBLISHED:
            quarantined_cnt = (
                db.query(TextbookRegionRecord)
                .filter(
                    TextbookRegionRecord.textbook_id == textbook_id,
                    TextbookRegionRecord.processing_status == "QUARANTINED",
                )
                .count()
            )
            if quarantined_cnt > 0:
                raise ValueError(
                    f"Cannot publish textbook {textbook_id}: {quarantined_cnt} QUARANTINED regions remain."
                )

        tb.publication_stage = target_stage.value
        db.commit()
        return tb.publication_stage

    @staticmethod
    def retry_failed_regions(
        db: Session,
        *,
        textbook_id: str,
        pdf_path: Path,
        sample_limit: int = 10,
    ) -> Dict[str, Any]:
        return ScientificRecoveryService.recover_quarantined_sample(
            db, textbook_id=textbook_id, pdf_path=pdf_path, sample_limit=sample_limit
        )


def build_ip_and_license_inventory(
    output_path: Path = _REPO_ROOT / "data/processed/reports/ce3a_ip_and_license_inventory.json",
) -> Dict[str, Any]:
    """Factual dependency & model-license inventory for commercial & IP governance."""
    components = [
        {"component": "pypdf", "version": ">=6.0.0", "source": "PyPI", "code_license": "BSD-3-Clause", "weights_license": "N/A", "commercial_use": "Permitted", "legal_review": "Standard attribution"},
        {"component": "fonttools", "version": ">=4.50.0,<5.0.0", "source": "PyPI", "code_license": "MIT", "weights_license": "N/A", "commercial_use": "Permitted", "legal_review": "None beyond notice"},
        {"component": "pymupdf", "version": "1.27.2", "source": "PyPI", "code_license": "AGPL-3.0 (commercial license required for proprietary distribution)", "weights_license": "N/A", "commercial_use": "CONDITIONAL_AGPL_OR_COMMERCIAL_LICENSE", "legal_review": "REQUIRED before commercial SaaS/binary distribution"},
        {"component": "pypdfium2", "version": "unpinned", "source": "PyPI", "code_license": "Apache-2.0 / BSD-3-Clause (PDFium)", "weights_license": "N/A", "commercial_use": "Permitted", "legal_review": "Standard attribution"},
        {"component": "rapidocr-onnxruntime", "version": "unpinned", "source": "PyPI / RapidAI", "code_license": "Apache-2.0", "weights_license": "PaddleOCR Apache-2.0", "commercial_use": "Permitted", "legal_review": "Verify model-weight provenance"},
        {"component": "rapid_latex_ocr", "version": ">=0.0.9", "source": "PyPI / RapidAI", "code_license": "MIT", "weights_license": "MIT (converted LaTeX-OCR ONNX)", "commercial_use": "Permitted", "legal_review": "Retain copyright notice"},
        {"component": "onnxruntime", "version": "1.31.0", "source": "PyPI / Microsoft", "code_license": "MIT", "weights_license": "N/A", "commercial_use": "Permitted", "legal_review": "Standard notice"},
        {"component": "faiss-cpu", "version": "1.13.2", "source": "PyPI / Meta", "code_license": "MIT", "weights_license": "N/A", "commercial_use": "Permitted", "legal_review": "Standard notice"},
        {"component": "rank-bm25", "version": "PyPI", "code_license": "Apache-2.0", "weights_license": "N/A", "commercial_use": "Permitted", "legal_review": "Standard notice"},
        {"component": "sympy", "version": ">=1.14.0", "source": "PyPI", "code_license": "BSD-3-Clause", "weights_license": "N/A", "commercial_use": "Permitted", "legal_review": "Standard notice"},
        {"component": "sentence-transformers (optional)", "version": "optional", "source": "HuggingFace", "code_license": "Apache-2.0", "weights_license": "Model-dependent (e.g. Apache-2.0)", "commercial_use": "Model-dependent", "legal_review": "Verify selected checkpoint license"},
        {"component": "NCERT / GSEB Textbook PDFs", "version": "2020-2025", "source": "Local GSEB-Dataset / ncert.nic.in", "code_license": "N/A", "weights_license": "Publisher Copyright", "commercial_use": "RESTRICTED_COPYRIGHT_CHECK_REQUIRED", "legal_review": "REQUIRED before publishing/redistributing verbatim textbook excerpts"},
    ]
    data = {"inventory_version": "ce3a-v1.0", "components": components, "uid": uuid.uuid4().hex[:8]}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data
