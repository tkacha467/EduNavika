"""
Deterministic, evidence-backed Section Role Classifier (Stage 1.7.6).

Classifies textbook `learning_contents` rows using existing `content_metadata`
JSON without requiring any schema migration:
  - Preserves all unrelated metadata keys.
  - Parses malformed JSON defensively.
  - Never silently overwrites an existing VERIFIED classification.
  - Fails closed for ordinary instructional explanation retrieval unless:
        classification_status == "VERIFIED" AND section_role == "BODY"
"""

from __future__ import annotations

from enum import Enum
import json
import re
from typing import Any, Dict, Mapping, Optional, Tuple


CLASSIFICATION_STAGE = "1.7.6"


class SectionRole(str, Enum):
    BODY = "BODY"
    SUMMARY = "SUMMARY"
    EXERCISES = "EXERCISES"
    POINTS_TO_PONDER = "POINTS_TO_PONDER"
    ANSWERS = "ANSWERS"
    BIBLIOGRAPHY = "BIBLIOGRAPHY"
    INDEX = "INDEX"
    NOTES = "NOTES"
    GLYPH_CORRUPTED = "GLYPH_CORRUPTED"
    UNKNOWN = "UNKNOWN"


class ClassificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    UNRESOLVED = "UNRESOLVED"
    REJECTED = "REJECTED"


_GLYPH_ESCAPE_RE = re.compile(r"/c\d{2,3}")
_SUMMARY_HDR_RE = re.compile(r"(?im)^\s*SUMMARY\s*$")
_POINTS_HDR_RE = re.compile(r"(?im)^\s*POINTS\s+TO\s+PONDER\s*$")
_EXERCISES_HDR_RE = re.compile(r"(?im)^\s*(?:ADDITIONAL\s+)?EXERCISES\s*$")
_ANSWERS_HDR_RE = re.compile(r"(?im)^\s*(?:ANSWERS|CHAPTER\s+\d+\s*\n\s*\d+\.\d+)\b")
_ANSWER_KEY_LINE_RE = re.compile(r"(?m)^\s*\d{1,2}\.\d{1,2}\s+(?:\([a-d]\)|[−\-]?\d|\d+\.\d+)")
_BIBLIOGRAPHY_HDR_RE = re.compile(r"(?im)^\s*BIBLIOGRAPHY\s*$")
_INDEX_LINE_RE = re.compile(r"(?m)^[A-Za-z][A-Za-z0-9 ,'\-\(\)]+\s+\d{1,3}\s*$")
_EX_PROMPT_RE = re.compile(r"(?m)^\s*\d{1,2}\.\d{1,2}\s+(?:A|An|The|If|Find|Calculate|Show|Determine|Read|Two|Four|In|What|Why|How|Consider|State)\b")


def classify_page_section_role(
    content_text: Optional[str],
    *,
    title: str = "",
) -> Dict[str, str]:
    """Classify a single textbook passage deterministically from actual text evidence."""
    text = (content_text or "").strip()
    if not text:
        return {
            "section_role": SectionRole.UNKNOWN.value,
            "classification_status": ClassificationStatus.UNRESOLVED.value,
            "classification_method": "EMPTY_TEXT_CHECK",
            "classification_evidence": "Empty content_text",
            "classification_stage": CLASSIFICATION_STAGE,
        }

    # 1. Glyph-escape corruption (e.g. /c80/c72/c89... ASCII escape streams)
    glyph_hits = len(_GLYPH_ESCAPE_RE.findall(text))
    if glyph_hits >= 5:
        return {
            "section_role": SectionRole.GLYPH_CORRUPTED.value,
            "classification_status": ClassificationStatus.UNRESOLVED.value,
            "classification_method": "GLYPH_ESCAPE_DETECTOR",
            "classification_evidence": f"Detected {glyph_hits} /cNN glyph escapes; requires decoding/OCR",
            "classification_stage": CLASSIFICATION_STAGE,
        }

    top_chunk = text[:400]
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    # 2. Blank NOTES back-matter page
    if len(text) <= 40 and text.upper().strip(" .:-") in ("NOTES", "NOTE"):
        return {
            "section_role": SectionRole.NOTES.value,
            "classification_status": ClassificationStatus.VERIFIED.value,
            "classification_method": "SOURCE_HEADING",
            "classification_evidence": "Back-matter NOTES page",
            "classification_stage": CLASSIFICATION_STAGE,
        }

    # 3. BIBLIOGRAPHY
    if _BIBLIOGRAPHY_HDR_RE.search(top_chunk) or "Conceptual Physics, Paul G. Hewitt" in text:
        return {
            "section_role": SectionRole.BIBLIOGRAPHY.value,
            "classification_status": ClassificationStatus.VERIFIED.value,
            "classification_method": "SOURCE_HEADING",
            "classification_evidence": "BIBLIOGRAPHY heading or reference-list pattern",
            "classification_stage": CLASSIFICATION_STAGE,
        }

    # 4. POINTS TO PONDER
    if _POINTS_HDR_RE.search(top_chunk):
        return {
            "section_role": SectionRole.POINTS_TO_PONDER.value,
            "classification_status": ClassificationStatus.VERIFIED.value,
            "classification_method": "SOURCE_HEADING",
            "classification_evidence": "Leading POINTS TO PONDER heading",
            "classification_stage": CLASSIFICATION_STAGE,
        }

    # 5. SUMMARY
    if _SUMMARY_HDR_RE.search(top_chunk):
        return {
            "section_role": SectionRole.SUMMARY.value,
            "classification_status": ClassificationStatus.VERIFIED.value,
            "classification_method": "SOURCE_HEADING",
            "classification_evidence": "Leading SUMMARY heading",
            "classification_stage": CLASSIFICATION_STAGE,
        }

    # 6. ANSWERS (check before EXERCISES because answer keys use N.M value format)
    ans_hits = len(_ANSWER_KEY_LINE_RE.findall(text))
    if (_ANSWERS_HDR_RE.search(top_chunk) and ans_hits >= 2) or ans_hits >= 4:
        return {
            "section_role": SectionRole.ANSWERS.value,
            "classification_status": ClassificationStatus.VERIFIED.value,
            "classification_method": "SOURCE_HEADING",
            "classification_evidence": f"Answer-key structure detected ({ans_hits} N.M answer entries)",
            "classification_stage": CLASSIFICATION_STAGE,
        }

    # 7. EXERCISES
    ex_prompt_hits = len(_EX_PROMPT_RE.findall(text))
    if _EXERCISES_HDR_RE.search(top_chunk) or ex_prompt_hits >= 2 or re.match(r"^\([a-d]\)\s+", text):
        return {
            "section_role": SectionRole.EXERCISES.value,
            "classification_status": ClassificationStatus.VERIFIED.value,
            "classification_method": "SOURCE_HEADING",
            "classification_evidence": f"Exercise heading or {ex_prompt_hits} numbered problem prompts",
            "classification_stage": CLASSIFICATION_STAGE,
        }

    # 8. INDEX (majority of non-empty lines match "Term <page_num>")
    if len(lines) >= 8:
        idx_hits = sum(1 for l in lines if _INDEX_LINE_RE.match(l))
        if idx_hits >= max(6, int(0.45 * len(lines))):
            return {
                "section_role": SectionRole.INDEX.value,
                "classification_status": ClassificationStatus.VERIFIED.value,
                "classification_method": "SOURCE_PATTERN",
                "classification_evidence": f"Index layout ({idx_hits}/{len(lines)} lines end with page reference)",
                "classification_stage": CLASSIFICATION_STAGE,
            }

    # 9. Substantive instructional body prose
    if len(text) >= 100:
        return {
            "section_role": SectionRole.BODY.value,
            "classification_status": ClassificationStatus.VERIFIED.value,
            "classification_method": "SOURCE_TEXT_EVIDENCE",
            "classification_evidence": f"Substantive instructional text ({len(text)} chars, no back-matter marker)",
            "classification_stage": CLASSIFICATION_STAGE,
        }

    # 10. Short or ambiguous fallback -> fail closed
    return {
        "section_role": SectionRole.UNKNOWN.value,
        "classification_status": ClassificationStatus.UNRESOLVED.value,
        "classification_method": "INSUFFICIENT_EVIDENCE",
        "classification_evidence": f"Short/ambiguous text ({len(text)} chars)",
        "classification_stage": CLASSIFICATION_STAGE,
    }


def _parse_metadata(raw_metadata: Any) -> Tuple[Optional[Dict[str, Any]], bool]:
    """Return (dict_or_none, was_malformed)."""
    if raw_metadata is None or raw_metadata == "":
        return {}, False
    if isinstance(raw_metadata, dict):
        return dict(raw_metadata), False
    if isinstance(raw_metadata, str):
        try:
            parsed = json.loads(raw_metadata)
        except (ValueError, TypeError):
            return None, True
        if isinstance(parsed, dict):
            return parsed, False
        return None, True
    return None, True


def merge_section_role_metadata(
    existing_metadata_raw: Any,
    classification: Mapping[str, str],
    *,
    force: bool = False,
) -> Tuple[str, bool]:
    """
    Merge classification keys into existing JSON metadata while:
    - preserving unrelated keys,
    - never silently overwriting an existing VERIFIED classification (unless force=True),
    - never silently discarding malformed JSON (returns original string, changed=False).

    Returns (new_json_str, changed).
    """
    existing, malformed = _parse_metadata(existing_metadata_raw)
    if malformed or existing is None:
        return str(existing_metadata_raw), False

    if (
        not force
        and existing.get("classification_status") == ClassificationStatus.VERIFIED.value
        and existing.get("section_role") in {r.value for r in SectionRole}
    ):
        return json.dumps(existing, ensure_ascii=False, sort_keys=True), False

    updated = dict(existing)
    for k in (
        "section_role",
        "classification_status",
        "classification_method",
        "classification_evidence",
        "classification_stage",
    ):
        if k in classification:
            updated[k] = classification[k]

    changed = updated != existing
    return json.dumps(updated, ensure_ascii=False, sort_keys=True), changed


def is_section_role_eligible_for_explanation(raw_metadata: Any) -> bool:
    """
    Strict fail-closed gate for ordinary instructional textbook explanation retrieval.
    Returns True ONLY when:
      classification_status == "VERIFIED" AND section_role == "BODY"
    """
    meta, malformed = _parse_metadata(raw_metadata)
    if malformed or not meta:
        return False
    return (
        meta.get("classification_status") == ClassificationStatus.VERIFIED.value
        and meta.get("section_role") == SectionRole.BODY.value
    )
