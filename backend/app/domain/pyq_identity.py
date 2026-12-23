"""Canonical PYQ Identity, Publication-Rights Gate & Unmapped Topic Detection (EI-7B.1).

Single pure-Python source of truth (no schema migration required):
- Fail-closed publication-rights allowlist (key verification alone NEVER authorizes publication)
- Canonical paper & question identity keys strictly independent of curriculum topic_id
- Language-variant grouping preserving EN/HI variants without double-counting questions
- Fallback / unmapped curriculum mapping classification (excluded from mastery/importance analytics)
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
import json
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set


# Explicit fail-closed allowlist of legally cleared question-redistribution rights statuses.
# Official answer-key availability alone (e.g. PUBLIC_OFFICIAL_KEY) does NOT authorize
# question redistribution. PENDING_LEGAL_REVIEW, RESTRICTED, FORBIDDEN, UNKNOWN, and None
# all fail closed.
CLEARED_PUBLICATION_RIGHTS: frozenset[str] = frozenset(
    {
        "CLEARED",
        "LICENSED_EDUCATIONAL",
        "OPEN_LICENSE",
        "OWNED_ORIGINAL",
        "EXPLICITLY_CLEARED",
    }
)

# Known synthetic/fallback topic titles created during bulk PYQ ingestion.
FALLBACK_TOPIC_TITLES: frozenset[str] = frozenset(
    {
        "reconciled pyq topic",
        "general",
        "unmapped",
        "unmapped pyq",
    }
)

_TOKEN_RE = re.compile(r"[^A-Z0-9]+")


def _norm_token(value: Optional[str], default: str = "NA") -> str:
    if value is None:
        return default
    cleaned = _TOKEN_RE.sub("_", str(value).strip().upper()).strip("_")
    return cleaned or default


def is_rights_cleared(rights_status: Optional[str]) -> bool:
    """Return True only when rights_status is explicitly in CLEARED_PUBLICATION_RIGHTS."""
    if not rights_status:
        return False
    return str(rights_status).strip().upper() in CLEARED_PUBLICATION_RIGHTS


def is_question_publication_eligible(question: Any) -> bool:
    """
    Fail-closed publication eligibility check for a Question ORM/duck-typed object.
    Requires verified key, scoring eligibility, clean quarantine, APPROVED publish_permission,
    AND explicitly cleared rights_status.
    """
    return (
        getattr(question, "answer_verification_status", None) == "VERIFIED"
        and getattr(question, "eligibility_for_scoring", None) == "ELIGIBLE_FOR_SCORING"
        and getattr(question, "quarantine_status", None) == "CLEAN"
        and getattr(question, "publish_permission", None) == "APPROVED"
        and is_rights_cleared(getattr(question, "rights_status", None))
    )


def sqlalchemy_publication_eligible_filters(question_model: Any) -> List[Any]:
    """Return SQLAlchemy filter expressions enforcing fail-closed student PYQ eligibility."""
    return [
        question_model.answer_verification_status == "VERIFIED",
        question_model.eligibility_for_scoring == "ELIGIBLE_FOR_SCORING",
        question_model.quarantine_status == "CLEAN",
        question_model.publish_permission == "APPROVED",
        question_model.rights_status.in_(sorted(CLEARED_PUBLICATION_RIGHTS)),
    ]


def build_canonical_paper_identity(
    *,
    exam_code: str,
    exam_year: int,
    session: Optional[str] = None,
    shift: Optional[str] = None,
    paper_code: Optional[str] = None,
    exam_date: Optional[date | str] = None,
) -> str:
    """
    Language-independent canonical paper event identity.
    EN and HI editions of the same paper share this identity so counts never double.
    """
    date_tok = exam_date.isoformat() if isinstance(exam_date, date) else _norm_token(exam_date, "NODATE")
    return ":".join(
        [
            _norm_token(exam_code),
            str(int(exam_year)),
            date_tok,
            _norm_token(session, "MAIN"),
            _norm_token(shift, "SINGLE"),
            _norm_token(paper_code, "P1"),
        ]
    )


def build_canonical_question_identity(
    *,
    exam_code: str,
    exam_year: int,
    session: Optional[str] = None,
    shift: Optional[str] = None,
    paper_code: Optional[str] = None,
    exam_date: Optional[date | str] = None,
    subject_code: Optional[str] = None,
    section_code: Optional[str] = None,
    official_question_number: Optional[int | str] = None,
) -> str:
    """
    Canonical question identity strictly independent of curriculum topic_id and language.
    Re-mapping a question to its true NCERT chapter/topic never changes this identity.
    """
    paper_id = build_canonical_paper_identity(
        exam_code=exam_code,
        exam_year=exam_year,
        session=session,
        shift=shift,
        paper_code=paper_code,
        exam_date=exam_date,
    )
    qnum_tok = f"Q{_norm_token(str(official_question_number), '0')}" if official_question_number is not None else "QNA"
    return ":".join(
        [
            paper_id,
            _norm_token(subject_code, "GEN"),
            _norm_token(section_code, "SEC1"),
            qnum_tok,
        ]
    )


def extract_subject_from_evidence(official_status_evidence: Optional[str]) -> Optional[str]:
    """Read structured subject hint from JSON official_status_evidence when present."""
    if not official_status_evidence:
        return None
    raw = str(official_status_evidence).strip()
    if not raw.startswith("{"):
        return None
    try:
        payload = json.loads(raw)
        val = payload.get("subject")
        return str(val).strip() if val else None
    except Exception:
        return None


def deduplicate_language_variants(records: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Group question records by canonical_question_id while preserving language variants
    (e.g., EN, HI) under `variants` without double-counting the underlying question.
    """
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for rec in records:
        cid = rec.get("canonical_question_id")
        if not cid:
            cid = build_canonical_question_identity(
                exam_code=str(rec.get("exam_code") or "UNKNOWN"),
                exam_year=int(rec.get("exam_year") or 0),
                session=rec.get("session"),
                shift=rec.get("shift"),
                paper_code=rec.get("paper_code"),
                exam_date=rec.get("exam_date"),
                subject_code=rec.get("subject_code") or rec.get("subject"),
                section_code=rec.get("section_code") or rec.get("section"),
                official_question_number=rec.get("official_question_number") or rec.get("paper_question_number"),
            )
        grouped[cid].append(rec)

    out: List[Dict[str, Any]] = []
    for cid in sorted(grouped.keys()):
        variants = sorted(grouped[cid], key=lambda r: (str(r.get("language") or "EN") != "EN", str(r.get("language") or "")))
        primary = dict(variants[0])
        primary["canonical_question_id"] = cid
        primary["available_languages"] = sorted({str(v.get("language") or "EN").upper() for v in variants})
        primary["variants"] = variants
        out.append(primary)
    return out


def detect_single_topic_fallback_ids(question_rows: Sequence[Any]) -> Set[str]:
    """
    Detect paper-wide single-topic fallback collapse: if a paper has >= 10 questions
    and 100% of them share the exact same topic_id (e.g., NEET/JEE all anchored to
    `1.1 INTRODUCTION`), flag that topic_id as a fallback anchor for those papers.
    """
    by_paper: Dict[str, List[str]] = defaultdict(list)
    for q in question_rows:
        pid = getattr(q, "exam_paper_id", None)
        tid = getattr(q, "topic_id", None)
        if pid and tid:
            by_paper[str(pid)].append(str(tid))

    fallback_ids: Set[str] = set()
    for tids in by_paper.values():
        if len(tids) >= 10 and len(set(tids)) == 1:
            fallback_ids.add(tids[0])
    return fallback_ids


def is_fallback_curriculum_mapping(
    question: Any,
    topic: Any = None,
    *,
    detected_fallback_topic_ids: Optional[Set[str]] = None,
) -> bool:
    """
    Return True when a PYQ question's topic_id represents a fallback placeholder rather
    than a verified NCERT/syllabus topic mapping. Fallback mappings MUST be treated as
    UNMAPPED and excluded from chapter-wise mastery and importance analytics.
    """
    tid = getattr(question, "topic_id", None)
    if not tid:
        return True
    if detected_fallback_topic_ids and str(tid) in detected_fallback_topic_ids:
        return True
    title = str(getattr(topic, "title", "") or "").strip().lower()
    if title in FALLBACK_TOPIC_TITLES:
        return True
    return False
