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
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import uuid

import pymupdf
from sqlalchemy.orm import Session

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

_Q_START_RE = re.compile(r"(?:^|\n)\s*Q\.?\s*(\d{1,2})\s+([A-Z0-9].+?)(?=(?:\n\s*Q\.?\s*\d{1,2}\s)|\Z)", re.DOTALL)
_OPT_RE = re.compile(r"\(([A-D])\)\s*([^\n(]+)")


def _infer_question_type_from_section(text_block: str) -> str:
    low = text_block.lower()
    if "one or more than one correct" in low or "multiple correct" in low:
        return "MCQ_MULTIPLE"
    if "match the following" in low or "list-i" in low or "column-i" in low:
        return "MATCHING"
    if "numerical value" in low or "integer" in low:
        return "NUMERICAL"
    return "SCQ"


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
                    publish_permission="APPROVED" if is_eligible else "FORBIDDEN",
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
        max_pages: int = 12,
    ) -> Dict[str, Any]:
        """
        Extract digital questions from a local JEE Advanced PDF into REVIEW_PENDING
        (never marked VERIFIED/ELIGIBLE_FOR_SCORING without an official final answer key).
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

        topic_id = _ensure_fallback_topic_id(self.db, "Physics")
        doc = pymupdf.open(str(pdf_path))
        extracted_count = 0
        skipped_duplicates = 0
        type_counts: Dict[str, int] = {}

        try:
            page_limit = min(len(doc), max_pages)
            full_text = "\n".join(doc[i].get_text("text") for i in range(page_limit))
        finally:
            doc.close()

        inferred_type = _infer_question_type_from_section(full_text)
        matches = list(_Q_START_RE.finditer(full_text))
        for m in matches:
            qnum = int(m.group(1))
            body = m.group(2).strip()
            if len(body) < 15:
                continue
            qtype = _infer_question_type_from_section(body) if any(
                k in body.lower() for k in ("multiple", "numerical", "integer", "match")
            ) else inferred_type

            opts = _OPT_RE.findall(body)
            opts_payload = [
                {"option_key": k, "option_text": v.strip()} for k, v in opts[:4]
            ]
            chash = compute_content_hash(body, opts_payload, f"{paper_identifier}_Q{qnum}_UNVERIFIED")
            if self.db.query(Question).filter(Question.content_hash == chash).first():
                skipped_duplicates += 1
                continue

            qid = str(uuid.uuid4())
            self.db.add(
                Question(
                    id=qid,
                    exam_paper_id=paper.id,
                    paper_question_number=qnum,
                    topic_id=topic_id,
                    question_type=qtype,
                    question_text=body[:2500],
                    correct_answer_raw=None,
                    answer_verification_status="UNVERIFIED",
                    official_status="REGULAR",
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

        paper.total_questions = max(paper.total_questions, extracted_count)
        self.db.commit()
        return {
            "paper_identifier": paper_identifier,
            "extracted_unverified": extracted_count,
            "skipped_duplicates": skipped_duplicates,
            "question_types": type_counts,
        }

    def reconcile_official_answer_key(
        self,
        *,
        paper_identifier: str,
        key_entries: Dict[int, Dict[str, Any]],
        verified_by: str,
        policy_version: str,
    ) -> Dict[str, Any]:
        """
        Apply an official final answer key to extracted paper questions.
        Supports REGULAR, REVISED_KEY, DROPPED, and BONUS items explicitly.
        """
        paper = self.db.query(ExamPaper).filter(ExamPaper.paper_identifier == paper_identifier).first()
        if not paper:
            raise ValueError(f"ExamPaper '{paper_identifier}' not found.")

        qs = (
            self.db.query(Question)
            .filter(Question.exam_paper_id == paper.id)
            .all()
        )
        updated = 0
        dropped_or_bonus = 0
        for q in qs:
            entry = key_entries.get(q.paper_question_number or -1)
            if not entry:
                continue
            status_kind = str(entry.get("official_status", "REGULAR")).upper()
            ans_raw = entry.get("answer")
            prev = q.verification_status
            q.official_status = status_kind
            q.official_status_evidence = entry.get("evidence")
            q.scoring_policy_version = policy_version

            if status_kind in ("DROPPED", "BONUS"):
                q.correct_answer_raw = ans_raw
                q.answer_verification_status = "VERIFIED"
                q.verification_status = "VERIFIED"
                q.quarantine_status = "CLEAN"
                q.eligibility_for_scoring = "ELIGIBLE_FOR_SCORING"
                q.publish_permission = "APPROVED"
                dropped_or_bonus += 1
            elif ans_raw is not None and str(ans_raw).strip() != "":
                q.correct_answer_raw = str(ans_raw).strip()
                q.answer_verification_status = "VERIFIED"
                q.verification_status = "VERIFIED"
                q.quarantine_status = "CLEAN"
                q.eligibility_for_scoring = "ELIGIBLE_FOR_SCORING"
                q.publish_permission = "APPROVED"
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
                    action_type="OFFICIAL_KEY_RECONCILED",
                    review_notes=f"{status_kind}: {entry.get('evidence', '')}".strip(),
                )
            )
            updated += 1

        self.db.commit()
        return {
            "paper_identifier": paper_identifier,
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
