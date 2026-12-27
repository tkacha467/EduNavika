"""
Phase CE.2R Scientific Content Recovery & Downstream Safety Service.

Recovers unresolved NEEDS_OCR and NEEDS_MATH_REVIEW pages in bounded,
resumable batches into TextbookRegionRecord without overwriting original
extracted evidence. Quarantines 2D stacked math and PUA-glyph regions.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Sequence
import uuid

from backend.app.core.optional_deps import require_pymupdf
from sqlalchemy.orm import Session

if TYPE_CHECKING:
    import pymupdf

from backend.app.ingestion.content_eligibility import (
    ContentEligibilityPolicy,
    ContentUsagePurpose,
)
from backend.app.ingestion.math.formula_recognizer import (
    FormulaRecognitionProvider,
    RapidLaTeXOCRProvider,
)
from backend.app.ingestion.math.normalizer import CanonicalLaTeXNormalizer
from backend.app.ingestion.math.quality_gate import MathQualityGate
from backend.app.ingestion.math.region_detector import MathRegionDetector
from backend.app.ingestion.ocr.ocr_engine import HAS_OCR_DEPS, OCREngine
from backend.app.models.textbook_models import (
    RegionProcessingStatus,
    RegionType,
    TextbookPageRecord,
    TextbookRegionRecord,
    TextbookVolume,
)


_PUA_OR_GARBLED_RE = re.compile(r"[\uf8e0-\uf8ff\u0275\u02c6]")
_COLLAPSED_OP_RE = re.compile(r"=\s*[+\-*/×÷]")
_COLLAPSED_FRAC_RE = re.compile(r"\b\d+\s+\d+\s+[a-zA-Z]\b")


def spatial_reconstruct_bbox(page: pymupdf.Page, bbox: tuple[float, float, float, float]) -> str:
    """Reconstruct superscripts and subscripts from PyMuPDF span baseline y-coordinates."""
    pymupdf = require_pymupdf()
    clip = pymupdf.Rect(bbox)
    d = page.get_text("dict", clip=clip)
    tokens: List[str] = []
    for block in d.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            if not spans:
                continue
            sizes = sorted(s["size"] for s in spans if s["text"].strip())
            ys = sorted(s["origin"][1] for s in spans if s["text"].strip())
            if not sizes or not ys:
                continue
            med_size = sizes[len(sizes) // 2]
            med_y = ys[len(ys) // 2]
            parts: List[str] = []
            for s in spans:
                t = s["text"]
                if not t.strip():
                    parts.append(t)
                    continue
                dy = s["origin"][1] - med_y
                if s["size"] < med_size * 0.85:
                    if dy < -1.5:
                        parts.append(f"^{{{t.strip()}}}")
                    elif dy > 1.5:
                        parts.append(f"_{{{t.strip()}}}")
                    else:
                        parts.append(t)
                else:
                    parts.append(t)
            tokens.append("".join(parts).strip())
    return " ".join(t for t in tokens if t)


class ScientificRecoveryService:
    """Resumable region-level recovery and downstream safety enforcement."""

    PROCESSING_VERSION = "ce2r-v1.0"

    @staticmethod
    def is_region_eligible_for_question_generation(
        region: TextbookRegionRecord,
        *,
        purpose: ContentUsagePurpose = ContentUsagePurpose.QUESTION_GENERATION_SOURCE,
        reviewer_authorized: bool = False,
    ) -> bool:
        """
        Strict gate: quarantined, failed, recovered-unverified, and unreviewed
        diagrams/graphs/math must never enter automatic question generation.
        """
        return ContentEligibilityPolicy.check_region_eligibility(
            region_type=region.region_type,
            processing_status=region.processing_status,
            purpose=purpose,
            reviewer_authorized=reviewer_authorized,
        )

    @staticmethod
    def build_safe_retrieval_corpus(
        db: Session,
        *,
        textbook_id: str,
        include_quarantined: bool = False,
        purpose: Optional[ContentUsagePurpose] = None,
        reviewer_authorized: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Returns retrieval-ready text entries with full edition/page/region provenance.
        Enforces ContentEligibilityPolicy so quarantined, unverified math/OCR, blank,
        and raw-page fallbacks cannot bypass region restrictions.
        """
        effective_purpose = purpose or (
            ContentUsagePurpose.INTERNAL_ACADEMIC_REVIEW
            if include_quarantined
            else ContentUsagePurpose.STUDENT_LEARNING_RETRIEVAL
        )
        if effective_purpose == ContentUsagePurpose.INTERNAL_ACADEMIC_REVIEW and not reviewer_authorized:
            raise PermissionError("Reviewer/admin authorization required for internal academic review corpus.")

        tb = db.query(TextbookVolume).filter(TextbookVolume.id == textbook_id).first()
        if not tb:
            return []
        tb_stage = getattr(tb, "publication_stage", None)
        pages = (
            db.query(TextbookPageRecord)
            .filter(TextbookPageRecord.textbook_id == textbook_id)
            .order_by(TextbookPageRecord.pdf_page_number.asc())
            .all()
        )
        regions_by_page: Dict[str, List[TextbookRegionRecord]] = {}
        for r in (
            db.query(TextbookRegionRecord)
            .filter(TextbookRegionRecord.textbook_id == textbook_id)
            .order_by(TextbookRegionRecord.region_index.asc())
            .all()
        ):
            regions_by_page.setdefault(r.textbook_page_id, []).append(r)

        docs: List[Dict[str, Any]] = []
        for p in pages:
            p_regions = regions_by_page.get(p.id, [])
            is_blank_page = p.page_classification == "BLANK" or p.verification_status in (
                "BLANK",
                "BLANK_OR_NON_SUBSTANTIVE",
            )
            if p_regions:
                for reg in p_regions:
                    eligible = ContentEligibilityPolicy.check_region_eligibility(
                        region_type=reg.region_type,
                        processing_status=reg.processing_status,
                        purpose=effective_purpose,
                        reviewer_authorized=reviewer_authorized,
                        textbook_stage=tb_stage,
                        is_blank=is_blank_page,
                    )
                    if not eligible:
                        continue
                    text = reg.recovered_representation or reg.original_representation
                    if text and text.strip():
                        docs.append(
                            {
                                "text": text,
                                "metadata": {
                                    "textbook_id": tb.id,
                                    "edition": tb.edition,
                                    "textbook_stage": tb_stage,
                                    "pdf_page_number": p.pdf_page_number,
                                    "printed_page_number": p.printed_page_number,
                                    "chapter_id": p.chapter_id,
                                    "region_id": reg.id,
                                    "region_type": reg.region_type,
                                    "processing_status": reg.processing_status,
                                    "page_verification_status": p.verification_status,
                                    "usage_purpose": effective_purpose.value,
                                    "eligibility_policy_version": ContentEligibilityPolicy.POLICY_VERSION,
                                },
                            }
                        )
            elif (
                not is_blank_page
                and p.verification_status == "EXTRACTED_NO_CORRUPTION_DETECTED"
                and p.cleaned_text.strip()
                and ContentEligibilityPolicy.check_region_eligibility(
                    region_type=RegionType.DIAGRAM if p.has_diagrams else RegionType.TEXT,
                    processing_status=RegionProcessingStatus.EXTRACTED,
                    purpose=effective_purpose,
                    reviewer_authorized=reviewer_authorized,
                    textbook_stage=tb_stage,
                    is_blank=False,
                )
            ):
                docs.append(
                    {
                        "text": p.cleaned_text,
                        "metadata": {
                            "textbook_id": tb.id,
                            "edition": tb.edition,
                            "textbook_stage": tb_stage,
                            "pdf_page_number": p.pdf_page_number,
                            "printed_page_number": p.printed_page_number,
                            "chapter_id": p.chapter_id,
                            "region_id": None,
                            "region_type": RegionType.TEXT,
                            "processing_status": RegionProcessingStatus.EXTRACTED,
                            "page_verification_status": p.verification_status,
                            "usage_purpose": effective_purpose.value,
                            "eligibility_policy_version": ContentEligibilityPolicy.POLICY_VERSION,
                        },
                    }
                )
        return docs

    @classmethod
    def recover_unresolved_pages(
        cls,
        db: Session,
        *,
        textbook_id: str,
        pdf_path: Path,
        page_limit: Optional[int] = None,
        enable_ocr: bool = True,
    ) -> Dict[str, Any]:
        """
        Resumable bounded recovery of NEEDS_OCR and NEEDS_MATH_REVIEW pages.
        Skips pages that already have TextbookRegionRecord entries.
        """
        unresolved: Sequence[TextbookPageRecord] = (
            db.query(TextbookPageRecord)
            .filter(
                TextbookPageRecord.textbook_id == textbook_id,
                TextbookPageRecord.verification_status.in_(["NEEDS_OCR", "NEEDS_MATH_REVIEW"]),
            )
            .order_by(TextbookPageRecord.pdf_page_number.asc())
            .all()
        )
        already_done_page_ids = {
            row[0]
            for row in db.query(TextbookRegionRecord.textbook_page_id)
            .filter(TextbookRegionRecord.textbook_id == textbook_id)
            .distinct()
            .all()
        }
        pending = [p for p in unresolved if p.id not in already_done_page_ids]
        if page_limit is not None:
            pending = pending[:page_limit]

        if not pending:
            return {
                "pages_processed_now": 0,
                "remaining_pending_pages": 0,
                "region_status_counts": {},
            }

        pymupdf = require_pymupdf()
        doc = pymupdf.open(str(pdf_path))
        detector = MathRegionDetector(min_confidence=0.35)
        normalizer = CanonicalLaTeXNormalizer()
        gate = MathQualityGate()
        ocr_engine = OCREngine(render_scale=2.0) if (enable_ocr and HAS_OCR_DEPS) else None

        status_counts: Counter[str] = Counter()
        type_counts: Counter[str] = Counter()

        for page_rec in pending:
            pnum = page_rec.pdf_page_number
            fitz_page = doc[pnum - 1]
            region_idx = 0

            if page_rec.verification_status == "NEEDS_OCR":
                if ocr_engine is None:
                    db.add(
                        TextbookRegionRecord(
                            id=str(uuid.uuid4()),
                            textbook_id=textbook_id,
                            textbook_page_id=page_rec.id,
                            region_index=0,
                            pdf_page_number=pnum,
                            printed_page_number=page_rec.printed_page_number,
                            region_type=RegionType.TEXT,
                            original_representation=page_rec.raw_text,
                            recovery_method="rapidocr_unavailable",
                            processing_status=RegionProcessingStatus.FAILED,
                            error_reason="OCR dependencies unavailable",
                            processing_version=cls.PROCESSING_VERSION,
                        )
                    )
                    status_counts[RegionProcessingStatus.FAILED] += 1
                    continue

                ocr_res = ocr_engine.ocr_page(pdf_path, pnum)
                if ocr_res.char_count <= 15:
                    # Genuine blank/crop-mark/notes page
                    p_status = RegionProcessingStatus.AUTOMATICALLY_VALIDATED
                    page_rec.page_classification = "BLANK"
                    page_rec.verification_status = "BLANK_OR_NON_SUBSTANTIVE"
                else:
                    p_status = RegionProcessingStatus.RECOVERED_UNVERIFIED
                    page_rec.verification_status = "OCR_RECOVERED_UNVERIFIED"

                db.add(
                    TextbookRegionRecord(
                        id=str(uuid.uuid4()),
                        textbook_id=textbook_id,
                        textbook_page_id=page_rec.id,
                        region_index=0,
                        pdf_page_number=pnum,
                        printed_page_number=page_rec.printed_page_number,
                        region_type=RegionType.TABLE if "APPENDICES" in ocr_res.text else RegionType.TEXT,
                        original_representation=page_rec.raw_text,
                        recovery_method="rapidocr_onnxruntime",
                        recovered_representation=ocr_res.text,
                        verification_evidence_json={"ocr_confidence": round(ocr_res.confidence, 3), "char_count": ocr_res.char_count},
                        processing_status=p_status,
                        processing_version=cls.PROCESSING_VERSION,
                    )
                )
                status_counts[p_status] += 1
                type_counts[RegionType.TEXT] += 1
                continue

            # NEEDS_MATH_REVIEW: inspect detected math regions + page-level false-positive check
            txt = page_rec.cleaned_text or ""
            has_hard_corruption = bool(
                _PUA_OR_GARBLED_RE.search(txt)
                or _COLLAPSED_OP_RE.search(txt)
                or _COLLAPSED_FRAC_RE.search(txt)
            )
            math_regions = detector.detect_regions(str(pdf_path), pnum, max_regions=4)

            if not has_hard_corruption and not math_regions:
                # False-positive Unicode symbol (e.g. clean minus/approx in prose/units)
                db.add(
                    TextbookRegionRecord(
                        id=str(uuid.uuid4()),
                        textbook_id=textbook_id,
                        textbook_page_id=page_rec.id,
                        region_index=0,
                        pdf_page_number=pnum,
                        printed_page_number=page_rec.printed_page_number,
                        region_type=RegionType.TEXT,
                        original_representation=txt,
                        recovery_method="false_positive_unicode_audit",
                        recovered_representation=normalizer.normalize(txt),
                        verification_evidence_json={"false_positive_unicode_only": True},
                        processing_status=RegionProcessingStatus.AUTOMATICALLY_VALIDATED,
                        processing_version=cls.PROCESSING_VERSION,
                    )
                )
                page_rec.verification_status = "EXTRACTED_NO_CORRUPTION_DETECTED"
                status_counts[RegionProcessingStatus.AUTOMATICALLY_VALIDATED] += 1
                type_counts[RegionType.TEXT] += 1
                continue

            page_quarantined = False
            for mreg in math_regions:
                sp = spatial_reconstruct_bbox(fitz_page, mreg.bbox)
                norm = normalizer.normalize(sp)
                still_corrupted = bool(
                    _PUA_OR_GARBLED_RE.search(sp)
                    or _COLLAPSED_OP_RE.search(sp)
                    or _COLLAPSED_FRAC_RE.search(sp)
                    or mreg.has_stacked_geometry
                )
                if still_corrupted:
                    r_status = RegionProcessingStatus.QUARANTINED
                    err = "2D_STACKED_MATH_OR_PUA_GLYPH_REQUIRES_FORMULA_OCR_OR_HUMAN_REVIEW"
                    page_quarantined = True
                else:
                    r_status = RegionProcessingStatus.RECOVERED_UNVERIFIED
                    err = None

                db.add(
                    TextbookRegionRecord(
                        id=str(uuid.uuid4()),
                        textbook_id=textbook_id,
                        textbook_page_id=page_rec.id,
                        region_index=region_idx,
                        pdf_page_number=pnum,
                        printed_page_number=page_rec.printed_page_number,
                        bbox_json=[round(c, 2) for c in mreg.bbox],
                        region_type=RegionType.MATHEMATICAL_EXPRESSION,
                        original_representation=mreg.raw_text,
                        recovery_method="spatial_span_reconstruction",
                        recovered_representation=norm,
                        verification_evidence_json={"signals": mreg.signals, "gate": gate.analyze(norm)},
                        processing_status=r_status,
                        error_reason=err,
                        processing_version=cls.PROCESSING_VERSION,
                    )
                )
                region_idx += 1
                status_counts[r_status] += 1
                type_counts[RegionType.MATHEMATICAL_EXPRESSION] += 1

            # If page had hard corruption outside detected math boxes, quarantine a fallback region
            if has_hard_corruption and not math_regions:
                db.add(
                    TextbookRegionRecord(
                        id=str(uuid.uuid4()),
                        textbook_id=textbook_id,
                        textbook_page_id=page_rec.id,
                        region_index=0,
                        pdf_page_number=pnum,
                        printed_page_number=page_rec.printed_page_number,
                        region_type=RegionType.MATHEMATICAL_EXPRESSION,
                        original_representation=txt[:1000],
                        recovery_method="none",
                        processing_status=RegionProcessingStatus.QUARANTINED,
                        error_reason="CORRUPTED_PAGE_MATH_OUTSIDE_LOCALIZED_BOXES",
                        processing_version=cls.PROCESSING_VERSION,
                    )
                )
                page_quarantined = True
                status_counts[RegionProcessingStatus.QUARANTINED] += 1
                type_counts[RegionType.MATHEMATICAL_EXPRESSION] += 1

            page_rec.verification_status = (
                "QUARANTINED_MATH_REGIONS" if page_quarantined else "MATH_RECOVERED_UNVERIFIED"
            )

        doc.close()
        db.commit()

        remaining = len(unresolved) - len(already_done_page_ids) - len(pending)
        return {
            "pages_processed_now": len(pending),
            "remaining_pending_pages": max(0, remaining),
            "region_status_counts": dict(status_counts),
            "region_type_counts": dict(type_counts),
        }

    @classmethod
    def recover_quarantined_sample(
        cls,
        db: Session,
        *,
        textbook_id: str,
        pdf_path: Path,
        sample_limit: int = 12,
        provider: Optional[FormulaRecognitionProvider] = None,
    ) -> Dict[str, Any]:
        """
        Bounded 2D formula recognition on a sample of QUARANTINED regions.
        Preserves original_representation; promotes to RECOVERED_UNVERIFIED only
        when non-empty LaTeX is produced without PUA/corrupted glyphs.
        """
        quarantined = (
            db.query(TextbookRegionRecord)
            .filter(
                TextbookRegionRecord.textbook_id == textbook_id,
                TextbookRegionRecord.processing_status == RegionProcessingStatus.QUARANTINED,
                TextbookRegionRecord.bbox_json.isnot(None),
            )
            .order_by(TextbookRegionRecord.pdf_page_number.asc(), TextbookRegionRecord.region_index.asc())
            .limit(sample_limit)
            .all()
        )
        if not quarantined:
            return {"sampled": 0, "promoted_to_recovered_unverified": 0, "remained_quarantined": 0, "details": []}

        rec_provider = provider or RapidLaTeXOCRProvider()
        pymupdf = require_pymupdf()
        doc = pymupdf.open(str(pdf_path))
        promoted = 0
        remained = 0
        details: List[Dict[str, Any]] = []

        for reg in quarantined:
            bbox = tuple(reg.bbox_json)
            pix = doc[reg.pdf_page_number - 1].get_pixmap(clip=pymupdf.Rect(bbox), dpi=200)
            res = rec_provider.recognize_image_bytes(
                pix.tobytes("png"),
                source_document_id=textbook_id,
                pdf_page_number=reg.pdf_page_number,
                bbox=bbox,
            )
            latex_txt = res.recognized_latex or ""
            # Reject obviously malformed / PUA / empty / single-token noise
            is_plausible = bool(
                latex_txt
                and len(latex_txt) >= 3
                and not _PUA_OR_GARBLED_RE.search(latex_txt)
                and res.verification_status != RegionProcessingStatus.FAILED
            )
            if is_plausible:
                reg.recovery_method = f"{res.provider_name}:{res.model_version}"
                reg.recovered_representation = latex_txt
                reg.processing_status = RegionProcessingStatus.RECOVERED_UNVERIFIED
                reg.error_reason = None
                reg.verification_evidence_json = {
                    **(reg.verification_evidence_json or {}),
                    "formula_ocr_duration_s": res.processing_duration_s,
                    "provider": res.provider_name,
                    "model_version": res.model_version,
                }
                promoted += 1
            else:
                reg.error_reason = res.error_reason or "FORMULA_OCR_UNRESOLVED_KEPT_QUARANTINED"
                remained += 1

            details.append(
                {
                    "region_id": reg.id,
                    "pdf_page_number": reg.pdf_page_number,
                    "status": reg.processing_status,
                    "duration_s": res.processing_duration_s,
                    "recognized_latex": latex_txt[:120],
                }
            )

        doc.close()
        db.commit()
        return {
            "sampled": len(quarantined),
            "promoted_to_recovered_unverified": promoted,
            "remained_quarantined": remained,
            "details": details,
        }
