"""
Competitive Examination Corpus Foundation & Reconciliation Service (Sprint 1 — Batch 4).

Builds a non-fabricated 2015–2026 acquisition manifest across:
- NEET UG (2015–2026)
- JEE Main Paper 1 (2015–2026)
- JEE Advanced Paper 1 & Paper 2 (2015–2026)

And provides idempotent reconciliation for verified local paper + official key bundles
(e.g., NEET 2021 Booklet M4 from data/processed/neet_2021_quality_audit.json) into
an isolated database session without touching historical edunavika.db.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.competitive_models import (
    Examination,
    ExamPaper,
    Question,
    QuestionOption,
    QuestionVerificationLog,
)
from backend.app.services.question_ingestion_service import compute_content_hash


REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CE1_INVENTORY = REPO_ROOT / "data" / "processed" / "reports" / "ce1_corpus_inventory.json"
DEFAULT_NEET_2021_AUDIT = REPO_ROOT / "data" / "processed" / "neet_2021_quality_audit.json"
DEFAULT_MANIFEST_OUT = REPO_ROOT / "data" / "processed" / "reports" / "sprint1_pyq_acquisition_manifest.json"

PORTAL_URLS = {
    "NEET_UG": "https://neet.nta.nic.in/",
    "JEE_MAIN": "https://jeemain.nta.nic.in/",
    "JEE_ADVANCED": "https://jeeadv.ac.in/archive.html",
    "NTA_ARCHIVE": "https://nta.gov.in/documents/",
}


def build_pyq_acquisition_manifest(
    inventory_path: Path = DEFAULT_CE1_INVENTORY,
    neet_audit_path: Path = DEFAULT_NEET_2021_AUDIT,
    output_path: Optional[Path] = DEFAULT_MANIFEST_OUT,
) -> Dict[str, Any]:
    """Build structured 2015–2026 PYQ acquisition manifest from local CE.1 inventory."""
    local_pdfs: List[Dict[str, Any]] = []
    if inventory_path.exists():
        inv = json.loads(inventory_path.read_text(encoding="utf-8"))
        local_pdfs = inv.get("competitive_exam_pdfs", [])

    has_neet_2021_audit = neet_audit_path.exists()

    # Index local PDFs by (exam_family, year, paper_token)
    entries: List[Dict[str, Any]] = []
    summary = {
        "total_expected_slots": 0,
        "local_pdf_available_slots": 0,
        "missing_slots": 0,
        "official_key_verified_slots": 0,
    }

    for year in range(2015, 2027):
        # 1. NEET UG
        neet_matches = [
            p
            for p in local_pdfs
            if p.get("dir", "").lower() == "neet" and str(p.get("parsed_year")) == str(year)
        ]
        neet_verified = bool(year == 2021 and has_neet_2021_audit)
        neet_entry = {
            "exam_family": "NEET_UG",
            "year": year,
            "paper_or_shift": "Booklet M4" if year == 2021 else "Single Paper",
            "availability_status": "LOCAL_PDF_AVAILABLE" if neet_matches else "MISSING_FROM_LOCAL_CORPUS",
            "local_files": [
                {"filename": m["filename"], "sha256": m.get("sha256"), "page_count": m.get("page_count")}
                for m in neet_matches
            ],
            "official_source_url": PORTAL_URLS["NEET_UG"],
            "fallback_archive_url": PORTAL_URLS["NTA_ARCHIVE"],
            "official_answer_key_verified": neet_verified,
            "reconciliation_source": str(neet_audit_path.relative_to(REPO_ROOT)) if neet_verified else None,
        }
        entries.append(neet_entry)

        # 2. JEE Main Paper 1 (2015–2026) — not in local CE.1 corpus yet
        jee_main_matches = [
            p
            for p in local_pdfs
            if "main" in p.get("dir", "").lower() and str(p.get("parsed_year")) == str(year)
        ]
        entries.append(
            {
                "exam_family": "JEE_MAIN",
                "year": year,
                "paper_or_shift": "Paper 1 (All Shifts)",
                "availability_status": (
                    "LOCAL_PDF_AVAILABLE" if jee_main_matches else "MISSING_FROM_LOCAL_CORPUS"
                ),
                "local_files": [
                    {"filename": m["filename"], "sha256": m.get("sha256"), "page_count": m.get("page_count")}
                    for m in jee_main_matches
                ],
                "official_source_url": PORTAL_URLS["JEE_MAIN"],
                "fallback_archive_url": PORTAL_URLS["NTA_ARCHIVE"],
                "official_answer_key_verified": False,
                "reconciliation_source": None,
            }
        )

        # 3. JEE Advanced Paper 1 & Paper 2
        for paper_num in (1, 2):
            adv_matches = [
                p
                for p in local_pdfs
                if p.get("dir", "").lower() == "jee"
                and str(p.get("parsed_year")) == str(year)
                and f"{year}_{paper_num}" in p.get("filename", "")
            ]
            entries.append(
                {
                    "exam_family": "JEE_ADVANCED",
                    "year": year,
                    "paper_or_shift": f"Paper {paper_num}",
                    "availability_status": (
                        "LOCAL_PDF_AVAILABLE" if adv_matches else "MISSING_FROM_LOCAL_CORPUS"
                    ),
                    "local_files": [
                        {"filename": m["filename"], "sha256": m.get("sha256"), "page_count": m.get("page_count")}
                        for m in adv_matches
                    ],
                    "official_source_url": PORTAL_URLS["JEE_ADVANCED"],
                    "fallback_archive_url": None,
                    "official_answer_key_verified": False,
                    "reconciliation_source": None,
                }
            )

    summary["total_expected_slots"] = len(entries)
    summary["local_pdf_available_slots"] = sum(
        1 for e in entries if e["availability_status"] == "LOCAL_PDF_AVAILABLE"
    )
    summary["missing_slots"] = summary["total_expected_slots"] - summary["local_pdf_available_slots"]
    summary["official_key_verified_slots"] = sum(1 for e in entries if e["official_answer_key_verified"])

    manifest = {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "target_period": "2015-2026",
        "summary": summary,
        "entries": entries,
    }
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def _ensure_fallback_topic_id(db: Session, subject_name: str) -> str:
    """Resolve or create an anchor Topic for reconciled PYQs in an isolated DB."""
    t = db.query(Topic).first()
    if t:
        return t.id
    std = db.query(Standard).filter(Standard.grade_number == 11).first()
    if not std:
        std = Standard(
            id=str(uuid.uuid4()),
            grade_number=11,
            name="Standard 11",
            is_active=True,
        )
        db.add(std)
        db.flush()
    subj = db.query(Subject).filter(Subject.standard_id == std.id).first()
    if not subj:
        subj = Subject(
            id=str(uuid.uuid4()),
            standard_id=std.id,
            name=subject_name or "Science",
            code="SCI11",
            is_active=True,
        )
        db.add(subj)
        db.flush()
    ch = db.query(Chapter).filter(Chapter.subject_id == subj.id).first()
    if not ch:
        ch = Chapter(
            id=str(uuid.uuid4()),
            subject_id=subj.id,
            chapter_number=1,
            title="Reconciled PYQ Anchor",
            is_active=True,
        )
        db.add(ch)
        db.flush()
    t = Topic(
        id=str(uuid.uuid4()),
        chapter_id=ch.id,
        topic_order=1,
        title="Reconciled PYQ Topic",
        is_active=True,
    )
    db.add(t)
    db.flush()
    return t.id


def reconcile_verified_neet_2021(
    db: Session,
    *,
    audit_path: Path = DEFAULT_NEET_2021_AUDIT,
    limit: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Idempotently reconcile verified NEET 2021 Booklet M4 items from the quality audit
    into an isolated database session, preventing duplicates via content_hash.
    """
    if not audit_path.exists():
        raise FileNotFoundError(f"Audit file not found: {audit_path}")

    items: List[Dict[str, Any]] = json.loads(audit_path.read_text(encoding="utf-8"))
    if limit is not None:
        items = items[:limit]

    exam = db.query(Examination).filter(Examination.code == "NEET_UG").first()
    if not exam:
        exam = Examination(
            code="NEET_UG",
            name="NEET UG",
            conducting_body="NTA",
        )
        db.add(exam)
        db.flush()

    paper_id = "NEET_2021_M4"
    paper = db.query(ExamPaper).filter(ExamPaper.paper_identifier == paper_id).first()
    if not paper:
        paper = ExamPaper(
            id=str(uuid.uuid4()),
            paper_identifier=paper_id,
            exam_code="NEET_UG",
            exam_year=2021,
            session_or_shift="Booklet M4",
            paper_code="M4",
            total_questions=200,
            source_pdf_path="GSEB-Dataset/Dataset/Dataset/Neet/neet-2021.pdf",
        )
        db.add(paper)
        db.flush()

    anchor_topic_id = _ensure_fallback_topic_id(db, "Physics")

    created = 0
    skipped_duplicates = 0
    skipped_ineligible = 0

    for row in items:
        if row.get("scoring_eligibility") != "ELIGIBLE_FOR_SCORING":
            skipped_ineligible += 1
            continue
        stem = (row.get("normalized_stem") or row.get("raw_stem") or "").strip()
        ans = (row.get("normalized_answer") or row.get("official_raw_answer") or "").strip()
        if not stem or not ans:
            skipped_ineligible += 1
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
        chash = compute_content_hash(stem, opts_payload, ans)
        existing = db.query(Question).filter(Question.content_hash == chash).first()
        if existing:
            skipped_duplicates += 1
            continue

        qid = str(uuid.uuid4())
        q = Question(
            id=qid,
            exam_paper_id=paper.id,
            paper_question_number=int(row.get("question_number") or 0),
            topic_id=anchor_topic_id,
            question_type="SCQ",
            question_text=stem,
            content_hash=chash,
            correct_answer_raw=ans,
            answer_verification_status="VERIFIED",
            verification_status="VERIFIED",
            quarantine_status="CLEAN",
            eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
        )
        db.add(q)
        db.flush()

        for sort_i, opt_key in enumerate(["A", "B", "C", "D"]):
            opt_txt = (
                row.get(f"option_{opt_key}_normalized")
                or row.get(f"option_{opt_key}_raw")
                or f"Option {opt_key}"
            )
            db.add(
                QuestionOption(
                    id=str(uuid.uuid4()),
                    question_id=qid,
                    option_key=opt_key,
                    option_text=str(opt_txt),
                    is_correct=(opt_key == ans),
                    sort_order=sort_i,
                )
            )
        db.add(
            QuestionVerificationLog(
                id=str(uuid.uuid4()),
                question_id=qid,
                verified_by="official_nta_reconciliation_audit",
                previous_status="EXTRACTED",
                new_status="VERIFIED",
                action_type="OFFICIAL_KEY_RECONCILED",
                review_notes=f"Reconciled from {row.get('source_pdf_file')} ({row.get('reconciliation_status')})",
            )
        )
        created += 1

    db.commit()
    return {
        "paper_identifier": paper_id,
        "processed": len(items),
        "created": created,
        "skipped_duplicates": skipped_duplicates,
        "skipped_ineligible": skipped_ineligible,
    }
