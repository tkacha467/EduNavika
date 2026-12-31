"""
Stage 1.7.22: Deterministic PYQ Reconstruction, Lineage & Deduplication Engine.

- Preserves all original question records and IDs (zero hard deletions).
- Separates Paper 1 vs Paper 2 provenance using actual extracted PDF text probes.
- Distinguishes duplicate database records / extraction fragments from legitimate
  cross-year examination occurrences.
- Produces canonical PYQ intelligence counts without inflating metrics via duplicates.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import re
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple
import unicodedata


def normalize_question_text(text: str | None) -> str:
    """Aggressive search/retrieval normalization (NOT sole canonical identity)."""
    cleaned = re.sub(r"[^a-z0-9]+", " ", (text or "").strip().lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def normalize_math_preserving(text: str | None) -> str:
    """
    Conservative mathematics- and chemistry-preserving normalization (Stage 1.7.23).
    Uses Unicode NFC (NOT NFKC!) so superscripts/subscripts (`²`, `³`, `⁺`, `⁻`),
    operators (`+`, `-`, `−`, `×`, `÷`, `=`, `≠`, `<`, `>`, `≤`, `≥`), decimal points,
    Greek symbols, roots (`√`), integrals (`∫`), and units remain distinct.
    """
    nfc = unicodedata.normalize("NFC", (text or "").strip())
    # Collapse only horizontal/vertical whitespace runs; preserve every meaningful symbol & case
    return re.sub(r"\s+", " ", nfc).strip()


def math_text_digest(text: str | None) -> str:
    return hashlib.sha256(normalize_math_preserving(text).encode("utf-8")).hexdigest()[:16]


def detect_normalization_collisions(
    records: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """
    Compare aggressive search normalization vs math-preserving normalization
    within each paper to catch NORMALIZATION_COLLISION cases where distinct
    mathematical/chemical expressions would have been erroneously merged.
    """
    by_aggressive: Dict[Tuple[str, str], List[Mapping[str, Any]]] = defaultdict(list)
    for rec in records:
        pid = str(rec.get("paper_identifier") or "UNKNOWN_PAPER")
        agg = question_text_digest(rec.get("question_text"))
        by_aggressive[(pid, agg)].append(rec)

    confirmed_exact_excess = 0
    collision_groups = 0
    collision_rows = 0
    samples: List[Dict[str, Any]] = []

    for (pid, _agg), group in sorted(by_aggressive.items()):
        if len(group) <= 1:
            continue
        math_buckets: Dict[str, List[str]] = defaultdict(list)
        for rec in group:
            math_buckets[math_text_digest(rec.get("question_text"))].append(str(rec.get("id")))
        for ids in math_buckets.values():
            if len(ids) > 1:
                confirmed_exact_excess += len(ids) - 1
        if len(math_buckets) > 1:
            collision_groups += 1
            collision_rows += len(group)
            if len(samples) < 10:
                samples.append({
                    "paper_identifier": pid,
                    "group_size": len(group),
                    "distinct_math_digests": len(math_buckets),
                    "sample_texts": [str(r.get("question_text") or "")[:90] for r in group[:2]],
                })

    math_unique_total = len(
        {(str(r.get("paper_identifier") or "UNKNOWN_PAPER"), math_text_digest(r.get("question_text"))) for r in records}
    )
    return {
        "input_records": len(records),
        "math_preserving_unique_records": math_unique_total,
        "confirmed_exact_duplicate_excess": confirmed_exact_excess,
        "normalization_collision_groups": collision_groups,
        "normalization_collision_rows": collision_rows,
        "collision_samples": samples,
    }


def question_text_digest(text: str | None) -> str:
    return hashlib.sha256(normalize_question_text(text).encode("utf-8")).hexdigest()[:16]


def classify_text_against_papers(
    question_text: str | None,
    paper1_norm_text: str,
    paper2_norm_text: str,
    *,
    probe_len: int = 40,
) -> Tuple[str, Dict[str, Any]]:
    """
    Match a stored question against normalized Paper 1 and Paper 2 PDF text.
    Uses a non-trivial normalized substring probe (first `probe_len` chars).
    """
    q_norm = normalize_question_text(question_text)
    if len(q_norm) < 12:
        return "UNRESOLVED", {"in_paper_1": False, "in_paper_2": False, "reason": "TEXT_TOO_SHORT"}

    probe = q_norm[: min(probe_len, len(q_norm))]
    in_p1 = probe in paper1_norm_text
    in_p2 = probe in paper2_norm_text

    if in_p1 and not in_p2:
        return "MATCHED_TO_PAPER_1", {"in_paper_1": True, "in_paper_2": False, "probe": probe}
    if in_p2 and not in_p1:
        return "MATCHED_TO_PAPER_2", {"in_paper_1": False, "in_paper_2": True, "probe": probe}
    if in_p1 and in_p2:
        # Try a longer secondary probe from middle of question to break ties
        if len(q_norm) >= 80:
            probe2 = q_norm[25:80]
            p1_b = probe2 in paper1_norm_text
            p2_b = probe2 in paper2_norm_text
            if p1_b and not p2_b:
                return "MATCHED_TO_PAPER_1", {"in_paper_1": True, "in_paper_2": False, "probe": probe2, "tie_broken": True}
            if p2_b and not p1_b:
                return "MATCHED_TO_PAPER_2", {"in_paper_1": False, "in_paper_2": True, "probe": probe2, "tie_broken": True}
        return "CONFLICTING_CONTENT", {"in_paper_1": True, "in_paper_2": True, "probe": probe}
    return "UNRESOLVED", {"in_paper_1": False, "in_paper_2": False, "probe": probe}


def detect_within_paper_duplicates(
    records: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """
    Detect exact normalized-text duplicates WITHIN the same paper identifier.
    Never merges records across different exam years or papers.
    """
    buckets: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    for rec in records:
        pid = str(rec.get("paper_identifier") or "UNKNOWN_PAPER")
        digest = question_text_digest(rec.get("question_text"))
        qid = str(rec.get("id"))
        buckets[(pid, digest)].append(qid)

    dup_groups: List[Dict[str, Any]] = []
    excess_exact_dups = 0
    for (pid, digest), ids in sorted(buckets.items()):
        if len(ids) > 1:
            excess_exact_dups += len(ids) - 1
            dup_groups.append(
                {
                    "paper_identifier": pid,
                    "text_digest": digest,
                    "canonical_id": ids[0],
                    "duplicate_ids": ids[1:],
                    "count": len(ids),
                }
            )

    canonical_count = len(buckets)
    return {
        "input_records": len(records),
        "canonical_text_unique_records": canonical_count,
        "exact_duplicate_excess_rows": excess_exact_dups,
        "duplicate_group_count": len(dup_groups),
        "duplicate_groups": dup_groups,
    }


def build_pyq_intelligence_summary(
    records: Iterable[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Compute provisional research PYQ distributions without inflating via duplicate rows."""
    seen_keys: set[Tuple[str, str]] = set()
    by_paper = Counter()
    by_type = Counter()
    by_verification = Counter()
    by_year = Counter()
    raw_total = 0
    canonical_total = 0

    for rec in records:
        raw_total += 1
        pid = str(rec.get("paper_identifier") or "UNKNOWN")
        digest = question_text_digest(rec.get("question_text"))
        key = (pid, digest)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        canonical_total += 1
        by_paper[pid] += 1
        by_type[str(rec.get("question_type") or "UNKNOWN")] += 1
        by_verification[str(rec.get("answer_verification_status") or "UNVERIFIED")] += 1
        by_year[str(rec.get("exam_year") or "UNKNOWN")] += 1

    return {
        "status": "PROVISIONAL_RESEARCH_ONLY",
        "raw_records_seen": raw_total,
        "canonical_unique_occurrences": canonical_total,
        "duplicates_excluded_from_counts": raw_total - canonical_total,
        "by_paper": dict(by_paper),
        "by_year": dict(by_year),
        "by_question_type": dict(by_type),
        "by_answer_verification": dict(by_verification),
    }
