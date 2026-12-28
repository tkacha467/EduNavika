"""
Verified PYQ Processing Engine (Sprint 2 — Batch 3).

Processes verified official paper+key bundles (e.g. NEET 2021 Booklet M4) and
bounded local digital PDFs (e.g. JEE Advanced) with:
- Support for SCQ, MCQ_MULTIPLE, NUMERICAL, and MATCHING question types
- Explicit handling of REGULAR, DROPPED, BONUS, REVISED_KEY, and UNVERIFIED_KEY
- Immutable source provenance (source_pdf_path, source_pdf_hash, content_hash)
- Strict quarantine of unverified items (never exposed in scored exams)
- Resumable checkpoint reporting
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Sequence
import uuid

from backend.app.core.optional_deps import PdfDependencyUnavailableError, require_pymupdf
from sqlalchemy.orm import Session

if TYPE_CHECKING:
    import pymupdf

from backend.app.domain.pyq_identity import is_rights_cleared
from backend.app.ingestion.competitive_paper_parser import compute_file_sha256, extract_paper_metadata
from backend.app.models.competitive_models import (
    Examination,
    ExamPaper,
    Question,
    QuestionOption,
    QuestionVerificationLog,
)
from backend.app.services.pyq_manifest_service import (
    DEFAULT_NEET_2021_AUDIT,
    REPO_ROOT,
    _ensure_fallback_topic_id,
)
from backend.app.services.question_ingestion_service import compute_content_hash


DEFAULT_CHECKPOINT_PATH = REPO_ROOT / "data" / "processed" / "reports" / "sprint2_pyq_processing_checkpoint.json"
DEFAULT_PYQ_ASSETS_ROOT = REPO_ROOT / "data" / "processed" / "pyq_assets"

_Q_START_RE = re.compile(r"^\s*Q\.?\s*(\d{1,3})\b\s*(.*)", re.DOTALL)
_NEET_Q_START_RE = re.compile(r"^\s*(\d{1,3})\.\s")
_OPT_RE = re.compile(r"\(([A-D])\)\s*(.*?)(?=(?:\([A-D]\))|\Z)", re.DOTALL)
_SECTION_RE = re.compile(r"^\s*(?:SECTION\s+\d+|PART\s+[A-Z0-9]+)\b", re.IGNORECASE)
_END_PAPER_RE = re.compile(r"END\s+OF\s+THE\s+QUESTION\s+PAPER", re.IGNORECASE)


def _infer_question_type_from_section(text_block: str) -> str:
    low = text_block.lower()
    if "one or more than one correct" in low or "multiple correct" in low:
        return "MCQ_MULTIPLE"
    if "match the following" in low or "matching list" in low or "list-i" in low or "column-i" in low:
        return "MATCHING"
    if "numerical value" in low or "integer" in low or "non-negative integer" in low:
        return "NUMERICAL"
    return "SCQ"


def _order_page_text_blocks(page: pymupdf.Page) -> List[tuple]:
    """Order PyMuPDF text blocks respecting 1-column vs 2-column page layout and stripping headers/footers."""
    page_w = float(page.rect.width)
    page_h = float(page.rect.height)
    raw_blocks = [b for b in page.get_text("blocks") if len(b) >= 7 and b[6] == 0 and str(b[4]).strip()]

    filtered: List[tuple] = []
    for b in raw_blocks:
        x0, y0, x1, y1, txt = float(b[0]), float(b[1]), float(b[2]), float(b[3]), str(b[4])
        if y0 < 48.0 and ("JEE (" in txt or "Paper " in txt or "NEET" in txt):
            continue
        if y0 > page_h - 55.0 and re.match(r"^\s*\d+\s*/\s*\d+\s*$", txt.strip()):
            continue
        filtered.append((x0, y0, x1, y1, txt))

    mid = page_w * 0.5
    left_col = [b for b in filtered if b[2] < mid + 8.0]
    right_col = [b for b in filtered if b[0] > mid - 8.0]
    if len(left_col) >= 2 and len(right_col) >= 2 and (len(left_col) + len(right_col) >= len(filtered) * 0.8):
        left_col.sort(key=lambda b: (round(b[1] / 6.0), b[0]))
        right_col.sort(key=lambda b: (round(b[1] / 6.0), b[0]))
        return left_col + right_col

    filtered.sort(key=lambda b: (round(b[1] / 6.0), b[0]))
    return filtered


def _segment_jee_pdf_questions(
    doc: pymupdf.Document,
    *,
    max_pages: Optional[int] = None,
    assets_dir: Optional[Path] = None,
    asset_url_prefix: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Layout-aware block segmentation for JEE Advanced PDFs across all pages.
    Prevents multi-question collapse by anchoring on per-block `Q.<num>` coordinates.
    """
    page_limit = len(doc) if max_pages is None else min(len(doc), max_pages)
    segments: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    current_section_type = "SCQ"
    current_subject = "Mathematics"

    def _flush_current() -> None:
        nonlocal current
        if current is None:
            return
        raw_body = "\n".join(c.strip() for c in current["chunks"] if c.strip())
        raw_body = _END_PAPER_RE.split(raw_body)[0].strip()
        if len(raw_body) >= 12:
            current["body"] = raw_body
            segments.append(current)
        current = None

    for page_idx in range(page_limit):
        page = doc[page_idx]
        blocks = _order_page_text_blocks(page)
        drawings = page.get_drawings()
        for x0, y0, x1, y1, txt in blocks:
            stripped = txt.strip()
            if not stripped:
                continue
            upper_line = stripped.splitlines()[0].strip().upper()
            if upper_line in ("MATHEMATICS", "PHYSICS", "CHEMISTRY"):
                _flush_current()
                current_subject = upper_line.title()
                continue
            if _END_PAPER_RE.search(stripped):
                _flush_current()
                continue
            if _SECTION_RE.match(stripped) or (
                "section" in stripped.lower() and "maximum marks" in stripped.lower()
            ):
                _flush_current()
                current_section_type = _infer_question_type_from_section(stripped)
                continue

            q_match = _Q_START_RE.match(stripped)
            if q_match:
                _flush_current()
                qnum = int(q_match.group(1))
                rest = q_match.group(2).strip()
                current = {
                    "qnum": qnum,
                    "subject": current_subject,
                    "source_pdf_page": page_idx + 1,
                    "page_idx": page_idx,
                    "question_type": current_section_type,
                    "chunks": [rest] if rest else [],
                    "bbox": [x0, y0, x1, y1],
                    "has_drawings": False,
                }
            elif current is not None:
                current["chunks"].append(stripped)
                if current["page_idx"] == page_idx:
                    bx0, by0, bx1, by1 = current["bbox"]
                    current["bbox"] = [min(bx0, x0), min(by0, y0), max(bx1, x1), max(by1, y1)]

        # Check vector drawings intersecting segments on this page
        if current is not None and current["page_idx"] == page_idx and drawings:
            bx0, by0, bx1, by1 = current["bbox"]
            for d in drawings:
                dr = d.get("rect")
                if dr and dr.y1 >= by0 - 8 and dr.y0 <= by1 + 40 and dr.x1 >= bx0 - 20 and dr.x0 <= bx1 + 40:
                    current["has_drawings"] = True
                    current["bbox"] = [
                        min(bx0, float(dr.x0)),
                        min(by0, float(dr.y0)),
                        max(bx1, float(dr.x1)),
                        max(by1, float(dr.y1)),
                    ]
                    bx0, by0, bx1, by1 = current["bbox"]

    _flush_current()

    # Also check earlier segments' drawing intersection + optional figure snapshot
    if assets_dir and asset_url_prefix:
        assets_dir.mkdir(parents=True, exist_ok=True)
    for seg in segments:
        page = doc[seg["page_idx"]]
        if not seg["has_drawings"]:
            bx0, by0, bx1, by1 = seg["bbox"]
            for d in page.get_drawings():
                dr = d.get("rect")
                if dr and (dr.width > 12 or dr.height > 12) and dr.y1 >= by0 - 4 and dr.y0 <= by1 + 24:
                    seg["has_drawings"] = True
                    seg["bbox"] = [
                        min(bx0, float(dr.x0)),
                        min(by0, float(dr.y0)),
                        max(bx1, float(dr.x1)),
                        max(by1, float(dr.y1)),
                    ]
                    break
        if seg["has_drawings"] and assets_dir and asset_url_prefix:
            pymupdf = require_pymupdf()
            bx0, by0, bx1, by1 = seg["bbox"]
            clip = pymupdf.Rect(
                max(20.0, bx0 - 12.0),
                max(36.0, by0 - 6.0),
                min(float(page.rect.width) - 20.0, max(bx1 + 12.0, float(page.rect.width) - 48.0)),
                min(float(page.rect.height) - 42.0, by1 + 12.0),
            )
            subj_tag = str(seg.get("subject", "phy"))[:4].lower()
            fname = f"{subj_tag}_q{seg['qnum']}.png"
            page.get_pixmap(clip=clip, dpi=150).save(str(assets_dir / fname))
            seg["diagram_asset_url"] = f"{asset_url_prefix}/{fname}"
        else:
            seg["diagram_asset_url"] = None

    return segments


def _segment_jee_pdf_questions_pdfium(
    pdf_path: Path,
    *,
    max_pages: Optional[int] = None,
    assets_dir: Optional[Path] = None,
    asset_url_prefix: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Capability-based pypdfium2 fallback when PyMuPDF is blocked by OS AppControl."""
    import pypdfium2

    doc = pypdfium2.PdfDocument(str(pdf_path))
    segments: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    current_section_type = "SCQ"
    current_subject = "Mathematics"

    def _flush() -> None:
        nonlocal current
        if current is None:
            return
        raw_body = "\n".join(c.strip() for c in current["chunks"] if c.strip())
        if len(raw_body) >= 12:
            segments.append(
                {
                    "qnum": current["qnum"],
                    "subject": current["subject"],
                    "question_type": current["question_type"],
                    "source_pdf_page": current["page_idx"] + 1,
                    "body": raw_body[:3500],
                    "has_drawings": current["has_drawings"],
                    "diagram_asset_url": current.get("diagram_asset_url"),
                }
            )
        current = None

    try:
        page_limit = len(doc) if max_pages is None else min(len(doc), max_pages)
        for page_idx in range(page_limit):
            page = doc[page_idx]
            txt = page.get_textpage().get_text_range()
            if assets_dir and asset_url_prefix and len(txt.strip()) < 20:
                try:
                    from rapidocr_onnxruntime import RapidOCR
                    img = page.render(scale=2).to_pil()
                    ocr_res, _ = RapidOCR()(img)
                    if ocr_res:
                        txt = "\n".join(r[1] for r in ocr_res)
                except Exception:
                    pass

            for line in txt.splitlines():
                stripped = line.strip()
                if not stripped:
                    continue
                low = stripped.lower()
                if re.match(r"^(mathematics|physics|chemistry)\b", low):
                    if "physics" in low:
                        current_subject = "Physics"
                    elif "chemistry" in low:
                        current_subject = "Chemistry"
                    elif "mathematics" in low:
                        current_subject = "Mathematics"
                if "one or more than one" in low or "multiple correct" in low:
                    current_section_type = "MCQ_MULTIPLE"
                elif "matching list" in low or "match the following" in low:
                    current_section_type = "MATCHING"
                elif "integer" in low or "numerical" in low:
                    current_section_type = "NUMERICAL"
                elif "only one" in low or "single correct" in low:
                    current_section_type = "SCQ"

                qm = _Q_START_RE.match(stripped)
                if qm:
                    _flush()
                    current = {
                        "qnum": int(qm.group(1)),
                        "subject": current_subject,
                        "question_type": current_section_type,
                        "page_idx": page_idx,
                        "chunks": [stripped],
                        "has_drawings": False,
                        "diagram_asset_url": None,
                    }
                elif current is not None:
                    current["chunks"].append(stripped)
        _flush()
    finally:
        doc.close()

    return segments


class PYQProcessingEngine:
    """Resumable, provenance-preserving PYQ extraction & official key reconciliation engine."""

    def __init__(self, db: Session):
        self.db = db

    def _ensure_examination(self, exam_code: str, name: str, body: str) -> None:
        if not self.db.query(Examination).filter(Examination.code == exam_code).first():
            self.db.add(Examination(code=exam_code, name=name, conducting_body=body))
            self.db.flush()

    def process_neet_2021_audit(
        self,
        *,
        audit_path: Path = DEFAULT_NEET_2021_AUDIT,
        limit: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Process NEET 2021 Booklet M4 audit records with full eligibility & status handling."""
        if not audit_path.exists():
            raise FileNotFoundError(f"Audit file not found: {audit_path}")

        rows: List[Dict[str, Any]] = json.loads(audit_path.read_text(encoding="utf-8"))
        if limit is not None:
            rows = rows[:limit]

        self._ensure_examination("NEET_UG", "NEET UG", "National Testing Agency (NTA)")
        paper_identifier = "NEET_2021_M4"
        paper = self.db.query(ExamPaper).filter(ExamPaper.paper_identifier == paper_identifier).first()
        if not paper:
            paper = ExamPaper(
                id=str(uuid.uuid4()),
                paper_identifier=paper_identifier,
                exam_code="NEET_UG",
                exam_year=2021,
                session_or_shift="Booklet M4",
                paper_code="M4",
                total_questions=200,
                source_pdf_path="GSEB-Dataset/Dataset/Dataset/Neet/neet-2021.pdf",
                source_pdf_hash=rows[0].get("source_pdf_hash") if rows else None,
            )
            self.db.add(paper)
            self.db.flush()

        topic_id = _ensure_fallback_topic_id(self.db, "Physics")
        stats = {
            "paper_identifier": paper_identifier,
            "processed": len(rows),
            "verified_eligible": 0,
            "review_pending": 0,
            "skipped_duplicates": 0,
        }

        for row in rows:
            stem = (row.get("normalized_stem") or row.get("raw_stem") or "").strip()
            ans = (row.get("normalized_answer") or row.get("official_raw_answer") or "").strip()
            if not stem:
                stats["review_pending"] += 1
                continue

            opts_payload = [
                {
                    "option_key": opt_key,
                    "option_text": str(
                        row.get(f"option_{opt_key}_normalized")
                        or row.get(f"option_{opt_key}_raw")
                        or f"Option {opt_key}"
                    ),
                }
                for opt_key in ("A", "B", "C", "D")
            ]
            chash = compute_content_hash(stem, opts_payload, ans or "UNVERIFIED")
            if self.db.query(Question).filter(Question.content_hash == chash).first():
                stats["skipped_duplicates"] += 1
                continue

            is_eligible = row.get("scoring_eligibility") == "ELIGIBLE_FOR_SCORING" and bool(ans)
            rec_status = str(row.get("reconciliation_status") or "").upper()
            official_status = "BONUS" if "BONUS" in rec_status else ("DROPPED" if "DROP" in rec_status else "REGULAR")

            qid = str(uuid.uuid4())
            self.db.add(
                Question(
                    id=qid,
                    exam_paper_id=paper.id,
                    paper_question_number=int(row.get("question_number") or 0),
                    topic_id=topic_id,
                    question_type="SCQ",
                    question_text=stem,
                    correct_answer_raw=ans if is_eligible else None,
                    answer_verification_status="VERIFIED" if is_eligible else "UNVERIFIED",
                    official_status=official_status,
                    official_status_evidence=row.get("eligibility_reason"),
                    quarantine_status="CLEAN" if is_eligible else "REVIEW_REQUIRED",
                    eligibility_for_scoring="ELIGIBLE_FOR_SCORING" if is_eligible else "INELIGIBLE_UNVERIFIED_KEY",
                    verification_status="VERIFIED" if is_eligible else "REVIEW_PENDING",
                    publish_permission="FORBIDDEN",
                    rights_status="PENDING_LEGAL_REVIEW",
                    scoring_policy_version="NTA_NEET_2021_V1",
                    content_hash=chash,
                )
            )
            self.db.flush()

            for sort_i, op in enumerate(opts_payload):
                self.db.add(
                    QuestionOption(
                        id=str(uuid.uuid4()),
                        question_id=qid,
                        option_key=op["option_key"],
                        option_text=op["option_text"],
                        is_correct=(is_eligible and op["option_key"] == ans),
                        sort_order=sort_i,
                    )
                )
            self.db.add(
                QuestionVerificationLog(
                    id=str(uuid.uuid4()),
                    question_id=qid,
                    verified_by="pyq_processing_engine",
                    previous_status="EXTRACTED",
                    new_status="VERIFIED" if is_eligible else "REVIEW_PENDING",
                    action_type="OFFICIAL_KEY_RECONCILED" if is_eligible else "HELD_FOR_REVIEW",
                    review_notes=str(row.get("eligibility_reason") or rec_status),
                )
            )
            if is_eligible:
                stats["verified_eligible"] += 1
            else:
                stats["review_pending"] += 1

        self.db.commit()
        return stats

    def parse_local_jee_advanced_pdf(
        self,
        pdf_path: Path,
        *,
        max_pages: Optional[int] = None,
        assets_root: Path = DEFAULT_PYQ_ASSETS_ROOT,
    ) -> Dict[str, Any]:
        """
        Extract digital questions from a local JEE Advanced PDF using layout-aware
        block segmentation into REVIEW_PENDING (never marked VERIFIED/ELIGIBLE_FOR_SCORING
        without an official final answer key).
        """
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {pdf_path}")

        meta = extract_paper_metadata(str(pdf_path))
        exam_year = int(meta.get("exam_year") or 2023)
        paper_num = int(meta.get("paper_number") or 1)
        paper_identifier = f"JEE_ADV_{exam_year}_P{paper_num}_{meta.get('language', 'EN')}"

        self._ensure_examination("JEE_ADVANCED", "JEE Advanced", "IIT Joint Admission Board (JAB)")
        paper = self.db.query(ExamPaper).filter(ExamPaper.paper_identifier == paper_identifier).first()
        if not paper:
            paper = ExamPaper(
                id=str(uuid.uuid4()),
                paper_identifier=paper_identifier,
                exam_code="JEE_ADVANCED",
                exam_year=exam_year,
                session_or_shift=f"Paper {paper_num}",
                paper_code=f"P{paper_num}",
                total_questions=0,
                source_pdf_path=str(pdf_path),
                source_pdf_hash=compute_file_sha256(str(pdf_path)),
            )
            self.db.add(paper)
            self.db.flush()

        topic_ids_by_subj = {
            s: _ensure_fallback_topic_id(self.db, s)
            for s in ("Mathematics", "Physics", "Chemistry")
        }
        asset_subdir = paper_identifier.lower()
        assets_dir = assets_root / asset_subdir
        asset_url_prefix = f"/api/v1/exams/assets/{asset_subdir}"
        segmentation_engine = "layout_block_v2"
        try:
            pymupdf = require_pymupdf()
            doc = pymupdf.open(str(pdf_path))
            try:
                segments = _segment_jee_pdf_questions(
                    doc,
                    max_pages=max_pages,
                    assets_dir=assets_dir,
                    asset_url_prefix=asset_url_prefix,
                )
            finally:
                doc.close()
        except PdfDependencyUnavailableError:
            segmentation_engine = "pdfium_fallback_v1"
            segments = _segment_jee_pdf_questions_pdfium(
                pdf_path,
                max_pages=max_pages,
                assets_dir=assets_dir,
                asset_url_prefix=asset_url_prefix,
            )

        extracted_count = 0
        updated_existing = 0
        skipped_duplicates = 0
        diagram_assets_saved = 0
        type_counts: Dict[str, int] = {}

        for seq_idx, seg in enumerate(segments, start=1):
            subj = str(seg.get("subject", "Physics"))
            subj_qnum = int(seg["qnum"])
            topic_id = topic_ids_by_subj.get(subj, topic_ids_by_subj["Physics"])
            body = seg["body"]
            qtype = seg["question_type"]
            if any(k in body.lower() for k in ("multiple correct", "one or more than one")):
                qtype = "MCQ_MULTIPLE"
            elif any(k in body.lower() for k in ("match the following", "list-i", "column-i")):
                qtype = "MATCHING"

            opts = _OPT_RE.findall(body)
            opts_payload: List[Dict[str, str]] = []
            seen_opt_keys: set[str] = set()
            for k, v in opts:
                k_up = k.strip().upper()
                if k_up in seen_opt_keys:
                    continue
                seen_opt_keys.add(k_up)
                opts_payload.append({"option_key": k_up, "option_text": re.sub(r"\s+", " ", v).strip()[:500]})
                if len(opts_payload) >= 4:
                    break

            chash = compute_content_hash(
                body,
                opts_payload,
                f"{paper_identifier}_{subj[:4].upper()}_Q{subj_qnum}_SEQ{seq_idx}_UNVERIFIED",
            )
            evidence = json.dumps(
                {
                    "source_pdf_page": seg["source_pdf_page"],
                    "subject": subj,
                    "subject_question_number": subj_qnum,
                    "has_drawings": bool(seg["has_drawings"]),
                    "segmentation_engine": segmentation_engine,
                }
            )
            if seg.get("diagram_asset_url"):
                diagram_assets_saved += 1

            existing_by_hash = self.db.query(Question).filter(Question.content_hash == chash).first()
            if existing_by_hash:
                if seg.get("diagram_asset_url") and not existing_by_hash.diagram_asset_url:
                    existing_by_hash.diagram_asset_url = seg["diagram_asset_url"]
                skipped_duplicates += 1
                type_counts[qtype] = type_counts.get(qtype, 0) + 1
                continue

            existing_q = (
                self.db.query(Question)
                .filter(
                    Question.exam_paper_id == paper.id,
                    Question.paper_question_number == seq_idx,
                    Question.answer_verification_status == "UNVERIFIED",
                )
                .first()
            )
            if existing_q:
                existing_q.topic_id = topic_id
                existing_q.question_type = qtype
                existing_q.question_text = body[:2500]
                existing_q.diagram_asset_url = seg.get("diagram_asset_url")
                existing_q.official_status_evidence = evidence
                existing_q.content_hash = chash
                self.db.query(QuestionOption).filter(QuestionOption.question_id == existing_q.id).delete()
                self.db.flush()
                for sort_i, op in enumerate(opts_payload):
                    self.db.add(
                        QuestionOption(
                            id=str(uuid.uuid4()),
                            question_id=existing_q.id,
                            option_key=op["option_key"],
                            option_text=op["option_text"],
                            is_correct=False,
                            sort_order=sort_i,
                        )
                    )
                updated_existing += 1
                type_counts[qtype] = type_counts.get(qtype, 0) + 1
                continue

            qid = str(uuid.uuid4())
            self.db.add(
                Question(
                    id=qid,
                    exam_paper_id=paper.id,
                    paper_question_number=seq_idx,
                    topic_id=topic_id,
                    question_type=qtype,
                    question_text=body[:2500],
                    diagram_asset_url=seg.get("diagram_asset_url"),
                    correct_answer_raw=None,
                    answer_verification_status="UNVERIFIED",
                    official_status="REGULAR",
                    official_status_evidence=evidence,
                    quarantine_status="REVIEW_REQUIRED",
                    eligibility_for_scoring="INELIGIBLE_UNVERIFIED_KEY",
                    verification_status="EXTRACTED",
                    publish_permission="FORBIDDEN",
                    scoring_policy_version=f"IIT_JAB_{exam_year}_PENDING",
                    content_hash=chash,
                )
            )
            self.db.flush()
            for sort_i, op in enumerate(opts_payload):
                self.db.add(
                    QuestionOption(
                        id=str(uuid.uuid4()),
                        question_id=qid,
                        option_key=op["option_key"],
                        option_text=op["option_text"],
                        is_correct=False,
                        sort_order=sort_i,
                    )
                )
            extracted_count += 1
            type_counts[qtype] = type_counts.get(qtype, 0) + 1

        paper.total_questions = max(paper.total_questions, len(segments))
        self.db.commit()
        return {
            "paper_identifier": paper_identifier,
            "segmented_total": len(segments),
            "extracted_unverified": extracted_count,
            "updated_existing": updated_existing,
            "skipped_duplicates": skipped_duplicates,
            "diagram_assets_saved": diagram_assets_saved,
            "question_types": type_counts,
        }

    def recover_neet_2021_visual_assets(
        self,
        *,
        pdf_path: Path = REPO_ROOT / "GSEB-Dataset" / "Dataset" / "Dataset" / "Neet" / "neet-2021.pdf",
        audit_path: Path = DEFAULT_NEET_2021_AUDIT,
        assets_root: Path = DEFAULT_PYQ_ASSETS_ROOT,
    ) -> Dict[str, Any]:
        """
        Crop visual diagram regions from NEET 2021 M4 PDF for quarantined diagram-dependent
        questions and link Question.diagram_asset_url while keeping them REVIEW_PENDING
        until academic reviewer approval.
        """
        if not pdf_path.exists():
            raise FileNotFoundError(f"NEET PDF not found: {pdf_path}")
        if not audit_path.exists():
            raise FileNotFoundError(f"NEET audit JSON not found: {audit_path}")

        paper = self.db.query(ExamPaper).filter(ExamPaper.paper_identifier == "NEET_2021_M4").first()
        if not paper:
            raise ValueError("ExamPaper NEET_2021_M4 not found in database.")

        audit_rows = json.loads(audit_path.read_text(encoding="utf-8"))
        page_by_qnum = {
            int(r["question_number"]): int(r["source_pdf_page"])
            for r in audit_rows
            if r.get("question_number") and r.get("source_pdf_page")
        }
        diagram_qnums = {
            int(r["question_number"])
            for r in audit_rows
            if r.get("question_number")
            and (
                r.get("reconciliation_status") == "RECONCILED_QUARANTINED"
                or r.get("scoring_eligibility") == "INELIGIBLE_REQUIRES_ASSET"
                or bool(r.get("diagram_dependent"))
            )
        }

        all_paper_qs = (
            self.db.query(Question)
            .filter(Question.exam_paper_id == paper.id)
            .order_by(Question.paper_question_number.asc())
            .all()
        )
        quarantined_qs = [
            q for q in all_paper_qs
            if q.quarantine_status != "CLEAN" or int(q.paper_question_number or 0) in diagram_qnums
        ]

        out_dir = assets_root / "neet_2021_m4"
        out_dir.mkdir(parents=True, exist_ok=True)

        pymupdf = require_pymupdf()
        doc = pymupdf.open(str(pdf_path))
        recovered = 0
        missing_anchors: List[int] = []
        try:
            for q in quarantined_qs:
                qnum = int(q.paper_question_number or 0)
                src_page = page_by_qnum.get(qnum)
                if not src_page or src_page < 1 or src_page > len(doc):
                    missing_anchors.append(qnum)
                    continue
                page = doc[src_page - 1]
                pw, ph = float(page.rect.width), float(page.rect.height)
                mid = pw * 0.5
                blocks = [b for b in page.get_text("blocks") if len(b) >= 7 and b[6] == 0]
                target_block = None
                q_pat = re.compile(rf"^\s*{qnum}\.\s")
                for b in blocks:
                    if q_pat.match(str(b[4])):
                        target_block = b
                        break
                is_left = True
                if target_block:
                    is_left = float(target_block[0]) < mid
                    y0 = max(36.0, float(target_block[1]) - 6.0)
                else:
                    # Fallback anchor for image-embedded question numbers (e.g. Q26 below Q25)
                    prev_pat = re.compile(rf"^\s*{qnum - 1}\.\s")
                    prev_block = next((b for b in blocks if prev_pat.match(str(b[4]))), None)
                    if not prev_block:
                        missing_anchors.append(qnum)
                        continue
                    is_left = float(prev_block[0]) < mid
                    y0 = min(ph - 180.0, float(prev_block[3]) + 60.0)

                col_x0 = 24.0 if is_left else mid + 2.0
                col_x1 = mid - 4.0 if is_left else pw - 24.0
                y1 = ph - 45.0
                for b in blocks:
                    bx0, by0 = float(b[0]), float(b[1])
                    if ((bx0 < mid) == is_left) and by0 > y0 + 10.0:
                        if _NEET_Q_START_RE.match(str(b[4])):
                            y1 = min(y1, by0 - 6.0)
                            break
                if y1 <= y0 + 20.0:
                    y1 = min(ph - 45.0, y0 + 220.0)

                pymupdf = require_pymupdf()
                clip = pymupdf.Rect(col_x0, y0, col_x1, y1)
                fname = f"q{qnum}.png"
                page.get_pixmap(clip=clip, dpi=150).save(str(out_dir / fname))
                q.diagram_asset_url = f"/api/v1/exams/assets/neet_2021_m4/{fname}"
                self.db.add(
                    QuestionVerificationLog(
                        id=str(uuid.uuid4()),
                        question_id=q.id,
                        verified_by="pyq_processing_engine",
                        previous_status=q.verification_status,
                        new_status=q.verification_status,
                        action_type="VISUAL_ASSET_RECOVERED",
                        review_notes=f"Cropped visual asset from page {src_page} to {q.diagram_asset_url}; awaiting academic review.",
                    )
                )
                recovered += 1
        finally:
            doc.close()

        self.db.commit()
        return {
            "paper_identifier": "NEET_2021_M4",
            "quarantined_total": len(quarantined_qs),
            "recovered_visual_assets": recovered,
            "missing_anchors": missing_anchors,
            "assets_dir": str(out_dir),
        }

    def audit_competitive_question_inventory(self) -> Dict[str, Any]:
        """
        Audit all persisted PYQ records, reconciling canonical identities by
        (exam_code, exam_year, paper_code, subject/topic, section, paper_question_number)
        without deleting any existing records.
        """
        papers = self.db.query(ExamPaper).all()
        paper_map = {p.id: p for p in papers}
        all_qs = self.db.query(Question).all()

        by_exam: Dict[str, int] = {}
        missing_diagrams = 0
        missing_solutions = 0
        unverified_answers = 0
        qnum_collisions: Dict[str, int] = {}
        canonical_identities: List[str] = []

        for q in all_qs:
            ep = paper_map.get(q.exam_paper_id)
            ex_code = ep.exam_code if ep else "UNKNOWN"
            by_exam[ex_code] = by_exam.get(ex_code, 0) + 1
            if not q.diagram_asset_url and "figure" in (q.question_text or "").lower():
                missing_diagrams += 1
            if not q.solution_text or not q.solution_text.strip():
                missing_solutions += 1
            if not q.correct_answer_raw or q.answer_verification_status != "VERIFIED":
                unverified_answers += 1
            p_key = f"{ex_code}:{ep.exam_year if ep else 0}:{ep.paper_code if ep else ''}:Q{q.paper_question_number}"
            qnum_collisions[p_key] = qnum_collisions.get(p_key, 0) + 1
            sec_tag = (q.question_type or "SCQ")
            canonical_identities.append(f"{p_key}:{q.topic_id}:{sec_tag}:{q.id[:8]}")

        collisions = {k: v for k, v in qnum_collisions.items() if v > 1}
        return {
            "total_questions": len(all_qs),
            "by_exam": by_exam,
            "paper_qnum_multi_subject_collisions": len(collisions),
            "canonical_identity_count": len(set(canonical_identities)),
            "missing_solutions": missing_solutions,
            "unverified_answers": unverified_answers,
            "suspected_missing_diagrams": missing_diagrams,
        }

    def ingest_jee_main_paper(
        self,
        *,
        paper_identifier: str,
        exam_year: int,
        session_or_shift: str,
        paper_code: str,
        questions_payload: Sequence[Dict[str, Any]],
        rights_status: str = "PUBLIC_OFFICIAL_KEY",
        source_pdf_hash: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Ingest an official JEE Main paper (never fabricating questions or LLM-inferred keys).
        Enforces content_hash deduplication and NTA +4/-1 (SCQ) & +4/-1/0 (NUMERICAL) rules.
        """
        self._ensure_examination("JEE_MAIN", "JEE Main", "National Testing Agency (NTA)")
        paper = self.db.query(ExamPaper).filter(ExamPaper.paper_identifier == paper_identifier).first()
        if not paper:
            paper = ExamPaper(
                id=str(uuid.uuid4()),
                paper_identifier=paper_identifier,
                exam_code="JEE_MAIN",
                exam_year=exam_year,
                session_or_shift=session_or_shift,
                paper_code=paper_code,
                total_questions=len(questions_payload),
                source_pdf_hash=source_pdf_hash,
            )
            self.db.add(paper)
            self.db.flush()

        created = 0
        dedup_skipped = 0
        for item in questions_payload:
            q_text = str(item.get("question_text", "")).strip()
            if not q_text:
                continue
            chash = hashlib.sha256(f"{paper_identifier}|{item.get('paper_question_number')}|{q_text}".encode("utf-8")).hexdigest()
            if self.db.query(Question.id).filter(Question.content_hash == chash).first():
                dedup_skipped += 1
                continue

            qtype = str(item.get("question_type", "SCQ")).upper()
            raw_ans = item.get("official_answer")
            has_key = raw_ans is not None and str(raw_ans).strip() != ""
            rights_ok = is_rights_cleared(rights_status)
            eligible = "ELIGIBLE_FOR_SCORING" if (has_key and rights_ok) else "INELIGIBLE_UNVERIFIED_KEY"
            ver_status = "VERIFIED" if has_key else "EXTRACTED"
            q_status = "CLEAN" if (has_key and rights_ok) else "REVIEW_REQUIRED"

            q = Question(
                id=str(uuid.uuid4()),
                exam_paper_id=paper.id,
                paper_question_number=item.get("paper_question_number"),
                topic_id=item["topic_id"],
                question_type=qtype,
                question_text=q_text,
                correct_answer_raw=str(raw_ans).strip() if has_key else None,
                answer_verification_status="VERIFIED" if has_key else "UNVERIFIED",
                solution_text=item.get("solution_text"),
                evaluation_policy="NTA_SCQ_PLUS4_MINUS1" if qtype == "SCQ" else "NTA_NUMERICAL_PLUS4_MINUS1",
                numerical_min_val=item.get("numerical_min_val"),
                numerical_max_val=item.get("numerical_max_val"),
                numerical_tolerance_epsilon=item.get("numerical_tolerance_epsilon", 0.01 if qtype == "NUMERICAL" else None),
                scoring_policy_version=(
                    "JEE_MAIN_2015_2019_V1" if 2015 <= exam_year <= 2019
                    else "JEE_MAIN_2020_V1" if exam_year == 2020
                    else "JEE_MAIN_2021_V1" if exam_year == 2021
                    else "JEE_MAIN_2022_2024_V1" if 2022 <= exam_year <= 2024
                    else "JEE_MAIN_2025_V1" if exam_year == 2025
                    else f"JEE_MAIN_{exam_year}_PENDING"
                ),
                scoring_policy_source="NTA Official Information Bulletin",
                source_type="OFFICIAL_PYQ",
                rights_status=rights_status,
                publish_permission="APPROVED" if rights_ok else "PENDING_RIGHTS_REVIEW",
                official_status="REGULAR",
                quarantine_status=q_status,
                eligibility_for_scoring=eligible,
                verification_status=ver_status,
                content_hash=chash,
            )
            self.db.add(q)
            self.db.flush()
            for opt_key in ("A", "B", "C", "D"):
                opt_text = (item.get("options") or {}).get(opt_key)
                if opt_text is not None:
                    self.db.add(
                        QuestionOption(
                            id=str(uuid.uuid4()),
                            question_id=q.id,
                            option_key=opt_key,
                            option_text=str(opt_text),
                            is_correct=bool(has_key and opt_key == str(raw_ans).strip().upper()),
                        )
                    )
            created += 1

        self.db.commit()
        return {
            "paper_identifier": paper_identifier,
            "exam_code": "JEE_MAIN",
            "created": created,
            "dedup_skipped": dedup_skipped,
        }

    def reconcile_official_answer_key(
        self,
        *,
        paper_identifier: str,
        key_entries: Dict[Any, Dict[str, Any]],
        verified_by: str,
        policy_version: str,
        key_version: str = "final-v1",
    ) -> Dict[str, Any]:
        """
        Apply a versioned official answer key (never LLM-inferred) to extracted paper questions.
        Supports composite (topic_id, qnum) or q.id or qnum keys, multiple-correct ("A,C"),
        numerical tolerances, REVISED_KEY, DROPPED_FULL_MARKS / DROPPED_EXCLUDED, and BONUS.
        """
        paper = self.db.query(ExamPaper).filter(ExamPaper.paper_identifier == paper_identifier).first()
        if not paper:
            raise ValueError(f"ExamPaper '{paper_identifier}' not found.")

        qs = self.db.query(Question).filter(Question.exam_paper_id == paper.id).all()
        updated = 0
        dropped_or_bonus = 0
        for q in qs:
            entry = (
                key_entries.get(q.id)
                or key_entries.get((q.topic_id, q.paper_question_number))
                or key_entries.get(q.paper_question_number or -1)
            )
            if not entry:
                continue
            status_kind = str(entry.get("official_status", "REGULAR")).upper()
            ans_raw = entry.get("answer")
            prev = q.verification_status
            q.official_status = status_kind
            q.official_status_evidence = f"[{key_version}] {entry.get('evidence', '')}".strip()
            q.scoring_policy_version = f"{policy_version}:{key_version}"

            if status_kind in ("DROPPED", "DROPPED_FULL_MARKS", "DROPPED_EXCLUDED", "BONUS"):
                q.evaluation_policy = entry.get("evaluation_policy") or (
                    "DROPPED_EXCLUDED" if status_kind == "DROPPED_EXCLUDED" else "DROPPED_FULL_MARKS"
                )
                q.correct_answer_raw = str(ans_raw).strip() if ans_raw is not None else status_kind
                q.answer_verification_status = "VERIFIED"
                q.verification_status = "VERIFIED"
                q.quarantine_status = "CLEAN"
                q.eligibility_for_scoring = "ELIGIBLE_FOR_SCORING"
                if is_rights_cleared(q.rights_status):
                    q.publish_permission = "APPROVED"
                else:
                    q.publish_permission = "FORBIDDEN"
                dropped_or_bonus += 1
            elif ans_raw is not None and str(ans_raw).strip() != "":
                q.correct_answer_raw = str(ans_raw).strip()
                q.answer_verification_status = "VERIFIED"
                q.verification_status = "VERIFIED"
                q.quarantine_status = "CLEAN"
                q.eligibility_for_scoring = "ELIGIBLE_FOR_SCORING"
                if is_rights_cleared(q.rights_status):
                    q.publish_permission = "APPROVED"
                else:
                    q.publish_permission = "FORBIDDEN"
                if entry.get("numerical_min_val") is not None:
                    q.numerical_min_val = float(entry["numerical_min_val"])
                if entry.get("numerical_max_val") is not None:
                    q.numerical_max_val = float(entry["numerical_max_val"])
                if entry.get("numerical_tolerance_epsilon") is not None:
                    q.numerical_tolerance_epsilon = float(entry["numerical_tolerance_epsilon"])
                valid_keys = {k.strip().upper() for k in str(ans_raw).split(",") if k.strip()}
                for opt in q.options:
                    opt.is_correct = opt.option_key.upper() in valid_keys

            self.db.add(
                QuestionVerificationLog(
                    id=str(uuid.uuid4()),
                    question_id=q.id,
                    verified_by=verified_by,
                    previous_status=prev,
                    new_status=q.verification_status,
                    action_type=f"OFFICIAL_KEY_RECONCILED:{key_version}",
                    review_notes=f"{status_kind}: {entry.get('evidence', '')}".strip(),
                )
            )
            updated += 1

        self.db.commit()
        return {
            "paper_identifier": paper_identifier,
            "key_version": key_version,
            "updated": updated,
            "dropped_or_bonus": dropped_or_bonus,
        }


def write_processing_checkpoint(
    summary: Dict[str, Any],
    output_path: Path = DEFAULT_CHECKPOINT_PATH,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        **summary,
    }
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return output_path
