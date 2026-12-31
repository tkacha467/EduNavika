"""
Stage 1.7.21: Versioned Examination Syllabus Intelligence & Curriculum Mapping Engine.

Enforces:
  - Separate historical syllabus versions (never overwritten when newer versions arrive).
  - Strict examination subject boundaries:
      * JEE_MAIN (Paper 1): Physics, Chemistry, Mathematics (Biology rejected).
      * JEE_ADVANCED: Physics, Chemistry, Mathematics (Biology rejected).
      * NEET_UG: Physics, Chemistry, Biology (Mathematics rejected).
  - Deterministic exact-match and controlled-alias candidate mapping with explicit
    relationship types; uncertain/partial matches go to REVIEWER_PENDING and are
    NEVER auto-marked as human-reviewed.
  - Distinct syllabus_coverage vs curriculum_coverage metrics.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import hashlib
import re
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

MAPPING_ALGORITHM_VERSION = "stage1721-det-v1.0"

EXAM_ALLOWED_SUBJECT_PREFIXES: Dict[str, Set[str]] = {
    "JEE_MAIN": {"PHY", "CHE", "MAT"},
    "JEE_ADVANCED": {"PHY", "CHE", "MAT"},
    "NEET_UG": {"PHY", "CHE", "BIO"},
}


class MappingRelationship(str, Enum):
    EXACT_MATCH = "EXACT_MATCH"
    PARTIAL_MATCH = "PARTIAL_MATCH"
    BROADER_THAN_CURRICULUM_TOPIC = "BROADER_THAN_CURRICULUM_TOPIC"
    NARROWER_THAN_CURRICULUM_TOPIC = "NARROWER_THAN_CURRICULUM_TOPIC"
    PREREQUISITE = "PREREQUISITE"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    UNRESOLVED = "UNRESOLVED"


class InclusionStatus(str, Enum):
    ACTIVE = "ACTIVE"
    EXCLUDED = "EXCLUDED"
    PARTIAL = "PARTIAL"
    UNRESOLVED = "UNRESOLVED"


@dataclass(frozen=True)
class SyllabusVersion:
    exam_code: str
    effective_year: int
    version_label: str
    source_asset_id: str
    issuing_authority: str
    publication_date: Optional[str] = None
    verification_status: str = "UNVERIFIED"
    lifecycle_status: str = "ACTIVE"

    @property
    def version_id(self) -> str:
        raw = f"{self.exam_code.upper()}:{self.effective_year}:{self.version_label.strip().lower()}"
        return "sylver_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True)
class SyllabusUnit:
    version_id: str
    official_subject: str
    unit_title: str
    topic_title: str
    source_page: Optional[int] = None
    evidence_ref: Optional[str] = None
    parent_unit_id: Optional[str] = None

    @property
    def unit_id(self) -> str:
        raw = f"{self.version_id}:{self.official_subject.upper()}:{normalize_term(self.unit_title)}:{normalize_term(self.topic_title)}"
        return "sylunit_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    @property
    def normalized_topic(self) -> str:
        return normalize_term(self.topic_title)


@dataclass(frozen=True)
class CurriculumTopicRef:
    topic_id: str
    standard_grade: int
    subject_code: str
    chapter_title: str
    topic_title: str
    concept_id: Optional[str] = None


@dataclass(frozen=True)
class CurriculumMapping:
    syllabus_unit_id: str
    version_id: str
    exam_code: str
    curriculum_topic_id: Optional[str]
    concept_id: Optional[str]
    standard_grade: Optional[int]
    subject_code: Optional[str]
    relationship: MappingRelationship
    inclusion_status: InclusionStatus
    mapping_method: str
    verification_status: str
    reviewer_status: str
    evidence_ref: Optional[str]
    rationale: str
    algorithm_version: str = MAPPING_ALGORITHM_VERSION


@dataclass
class MappingRunResult:
    version_id: str
    exam_code: str
    accepted_mappings: List[CurriculumMapping] = field(default_factory=list)
    review_queue: List[CurriculumMapping] = field(default_factory=list)
    rejected_cross_subject: int = 0
    metrics: Dict[str, Any] = field(default_factory=dict)


def normalize_term(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()
    return re.sub(r"\s+", " ", cleaned)


def _subject_prefix(code_or_name: str) -> str:
    up = (code_or_name or "").strip().upper()
    if up.startswith(("PHY", "PHYSICS")):
        return "PHY"
    if up.startswith(("CHE", "CHEMISTRY")):
        return "CHE"
    if up.startswith(("MAT", "MATH")):
        return "MAT"
    if up.startswith(("BIO", "BIOLOGY", "BOTANY", "ZOOLOGY")):
        return "BIO"
    return up[:3]


def is_subject_eligible_for_exam(exam_code: str, subject_code_or_name: str) -> bool:
    allowed = EXAM_ALLOWED_SUBJECT_PREFIXES.get((exam_code or "").strip().upper())
    if not allowed:
        return False
    return _subject_prefix(subject_code_or_name) in allowed


def _token_set(text: str) -> Set[str]:
    return {t for t in normalize_term(text).split() if len(t) >= 3}


def map_syllabus_units_to_curriculum(
    version: SyllabusVersion,
    units: Sequence[SyllabusUnit],
    curriculum_topics: Sequence[CurriculumTopicRef],
    *,
    aliases: Optional[Mapping[str, str]] = None,
) -> MappingRunResult:
    """
    Deterministically map official syllabus units to Std 11-12 curriculum topics.
    - Enforces exam-specific subject boundaries (PCM vs PCB).
    - Keeps exact matches evidence-backed; sends partial/ambiguous matches to review queue.
    - Never fabricates human review approval (`reviewer_status='PENDING'`).
    """
    exam = version.exam_code.strip().upper()
    alias_map = {normalize_term(k): normalize_term(v) for k, v in (aliases or {}).items()}
    result = MappingRunResult(version_id=version.version_id, exam_code=exam)

    # Index eligible curriculum topics by subject prefix
    eligible_by_pfx: Dict[str, List[CurriculumTopicRef]] = {}
    for ct in curriculum_topics:
        if ct.standard_grade not in (11, 12):
            continue
        if not is_subject_eligible_for_exam(exam, ct.subject_code):
            continue
        eligible_by_pfx.setdefault(_subject_prefix(ct.subject_code), []).append(ct)

    mapped_unit_ids: Set[str] = set()
    mapped_topic_ids: Set[str] = set()
    exact_cnt = partial_cnt = unresolved_cnt = 0

    for unit in sorted(units, key=lambda u: u.unit_id):
        if unit.version_id != version.version_id:
            continue
        if not is_subject_eligible_for_exam(exam, unit.official_subject):
            result.rejected_cross_subject += 1
            continue

        pfx = _subject_prefix(unit.official_subject)
        candidates = eligible_by_pfx.get(pfx, [])
        u_norm = alias_map.get(unit.normalized_topic, unit.normalized_topic)
        u_toks = _token_set(u_norm)

        exact_hits = [
            ct for ct in candidates
            if alias_map.get(normalize_term(ct.topic_title), normalize_term(ct.topic_title)) == u_norm
        ]
        if exact_hits:
            for ct in exact_hits:
                m = CurriculumMapping(
                    syllabus_unit_id=unit.unit_id,
                    version_id=version.version_id,
                    exam_code=exam,
                    curriculum_topic_id=ct.topic_id,
                    concept_id=ct.concept_id,
                    standard_grade=ct.standard_grade,
                    subject_code=ct.subject_code,
                    relationship=MappingRelationship.EXACT_MATCH,
                    inclusion_status=InclusionStatus.ACTIVE,
                    mapping_method="DETERMINISTIC_EXACT_OR_ALIAS",
                    verification_status="MACHINE_MAPPED_UNREVIEWED",
                    reviewer_status="PENDING",
                    evidence_ref=unit.evidence_ref,
                    rationale=f"Exact normalized match between syllabus '{unit.topic_title}' and topic '{ct.topic_title}'.",
                )
                result.accepted_mappings.append(m)
                mapped_unit_ids.add(unit.unit_id)
                mapped_topic_ids.add(ct.topic_id)
                exact_cnt += 1
            continue

        # Partial lexical overlap -> NEVER auto-accepted; always sent to reviewer queue
        partial_hits: List[Tuple[float, CurriculumTopicRef]] = []
        for ct in candidates:
            c_toks = _token_set(ct.topic_title)
            if not u_toks or not c_toks:
                continue
            overlap = len(u_toks & c_toks)
            if overlap > 0:
                score = overlap / len(u_toks | c_toks)
                if score >= 0.4:
                    partial_hits.append((score, ct))

        if partial_hits:
            partial_hits.sort(key=lambda pair: (-pair[0], pair[1].topic_id))
            for score, ct in partial_hits[:3]:
                result.review_queue.append(
                    CurriculumMapping(
                        syllabus_unit_id=unit.unit_id,
                        version_id=version.version_id,
                        exam_code=exam,
                        curriculum_topic_id=ct.topic_id,
                        concept_id=ct.concept_id,
                        standard_grade=ct.standard_grade,
                        subject_code=ct.subject_code,
                        relationship=MappingRelationship.PARTIAL_MATCH,
                        inclusion_status=InclusionStatus.PARTIAL,
                        mapping_method="LEXICAL_CANDIDATE_ONLY",
                        verification_status="REVIEW_REQUIRED",
                        reviewer_status="PENDING",
                        evidence_ref=unit.evidence_ref,
                        rationale=f"Lexical overlap candidate (Jaccard={score:.2f}); requires human confirmation.",
                    )
                )
                partial_cnt += 1
        else:
            result.review_queue.append(
                CurriculumMapping(
                    syllabus_unit_id=unit.unit_id,
                    version_id=version.version_id,
                    exam_code=exam,
                    curriculum_topic_id=None,
                    concept_id=None,
                    standard_grade=None,
                    subject_code=None,
                    relationship=MappingRelationship.UNRESOLVED,
                    inclusion_status=InclusionStatus.UNRESOLVED,
                    mapping_method="NO_MATCH",
                    verification_status="UNRESOLVED",
                    reviewer_status="PENDING",
                    evidence_ref=unit.evidence_ref,
                    rationale=f"No curriculum topic matched syllabus unit '{unit.topic_title}'.",
                )
            )
            unresolved_cnt += 1

    eligible_unit_total = sum(
        1 for u in units if u.version_id == version.version_id and is_subject_eligible_for_exam(exam, u.official_subject)
    )
    eligible_topic_total = sum(len(v) for v in eligible_by_pfx.values())
    result.metrics = {
        "official_units_evaluated": eligible_unit_total,
        "curriculum_topics_evaluated": eligible_topic_total,
        "exact_mappings": exact_cnt,
        "partial_candidates_queued": partial_cnt,
        "unresolved_units": unresolved_cnt,
        "rejected_cross_subject": result.rejected_cross_subject,
        "syllabus_coverage": round(len(mapped_unit_ids) / eligible_unit_total, 4) if eligible_unit_total else 0.0,
        "curriculum_coverage": round(len(mapped_topic_ids) / eligible_topic_total, 4) if eligible_topic_total else 0.0,
        "precision": "NOT_EVALUATED",
        "recall": "NOT_EVALUATED",
        "f1": "NOT_EVALUATED",
    }
    return result


def filter_mappings_for_student(mappings: Iterable[CurriculumMapping]) -> List[CurriculumMapping]:
    """Only ACTIVE, exact-match mappings are eligible for student exam navigation."""
    return [
        m for m in mappings
        if m.inclusion_status == InclusionStatus.ACTIVE and m.relationship == MappingRelationship.EXACT_MATCH
    ]
