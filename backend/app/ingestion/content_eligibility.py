"""
Centralized Purpose-Specific Content Eligibility Policy (Phase CE.3A).

Separates:
- INTERNAL_ACADEMIC_REVIEW (requires explicit reviewer/admin authorization)
- STUDENT_LEARNING_RETRIEVAL
- QUESTION_GENERATION_SOURCE
- FORMAL_RESEARCH_ASSESSMENT
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, Optional

from backend.app.models.textbook_models import RegionProcessingStatus, RegionType


class ContentUsagePurpose(str, Enum):
    INTERNAL_ACADEMIC_REVIEW = "INTERNAL_ACADEMIC_REVIEW"
    STUDENT_LEARNING_RETRIEVAL = "STUDENT_LEARNING_RETRIEVAL"
    QUESTION_GENERATION_SOURCE = "QUESTION_GENERATION_SOURCE"
    FORMAL_RESEARCH_ASSESSMENT = "FORMAL_RESEARCH_ASSESSMENT"


class TextbookLifecycleStage(str, Enum):
    DISCOVERED = "DISCOVERED"
    EXTRACTED = "EXTRACTED"
    STRUCTURE_RECONCILED = "STRUCTURE_RECONCILED"
    QUALITY_ASSESSED = "QUALITY_ASSESSED"
    STAGED_FOR_REVIEW = "STAGED_FOR_REVIEW"
    APPROVED_FOR_SPECIFIC_USE = "APPROVED_FOR_SPECIFIC_USE"
    PUBLISHED = "PUBLISHED"


class ContentEligibilityPolicy:
    """Explicit, centralized quality & safety gate for textbook regions and indexed chunks."""

    POLICY_VERSION = "ce3a-v1.0"

    _BLOCKED_PAGE_STATUSES = frozenset(
        {
            "NEEDS_OCR",
            "NEEDS_MATH_REVIEW",
            "QUARANTINED_MATH_REGIONS",
            "BLANK",
            "BLANK_OR_NON_SUBSTANTIVE",
            "OCR_RECOVERED_UNVERIFIED",
            "MATH_RECOVERED_UNVERIFIED",
        }
    )

    @classmethod
    def check_region_eligibility(
        cls,
        *,
        region_type: str,
        processing_status: str,
        purpose: ContentUsagePurpose,
        reviewer_authorized: bool = False,
        textbook_stage: Optional[str] = None,
        is_blank: bool = False,
    ) -> bool:
        if purpose == ContentUsagePurpose.INTERNAL_ACADEMIC_REVIEW:
            if not reviewer_authorized:
                raise PermissionError("INTERNAL_ACADEMIC_REVIEW requires explicit reviewer/admin authorization.")
            return True

        if is_blank or processing_status in (
            RegionProcessingStatus.QUARANTINED,
            RegionProcessingStatus.FAILED,
        ):
            return False

        if purpose == ContentUsagePurpose.STUDENT_LEARNING_RETRIEVAL:
            # Unverified scientific formulas/OCR cannot become authoritative student explanations
            if processing_status == RegionProcessingStatus.RECOVERED_UNVERIFIED:
                return False
            if region_type in (RegionType.DIAGRAM, RegionType.GRAPH):
                return processing_status == RegionProcessingStatus.HUMAN_REVIEWED
            return processing_status in (
                RegionProcessingStatus.AUTOMATICALLY_VALIDATED,
                RegionProcessingStatus.HUMAN_REVIEWED,
                RegionProcessingStatus.EXTRACTED,
            )

        if purpose == ContentUsagePurpose.QUESTION_GENERATION_SOURCE:
            if processing_status == RegionProcessingStatus.RECOVERED_UNVERIFIED:
                return False
            if region_type in (RegionType.DIAGRAM, RegionType.GRAPH, RegionType.MATHEMATICAL_EXPRESSION):
                return processing_status == RegionProcessingStatus.HUMAN_REVIEWED
            return processing_status in (
                RegionProcessingStatus.AUTOMATICALLY_VALIDATED,
                RegionProcessingStatus.HUMAN_REVIEWED,
            )

        if purpose == ContentUsagePurpose.FORMAL_RESEARCH_ASSESSMENT:
            if textbook_stage not in (
                TextbookLifecycleStage.APPROVED_FOR_SPECIFIC_USE.value,
                TextbookLifecycleStage.PUBLISHED.value,
            ):
                return False
            return processing_status == RegionProcessingStatus.HUMAN_REVIEWED

        return False

    @classmethod
    def is_metadata_eligible(
        cls,
        meta: Dict[str, Any],
        purpose: ContentUsagePurpose,
        *,
        reviewer_authorized: bool = False,
    ) -> bool:
        """
        Enforces eligibility on cached/indexed BM25 or FAISS metadata so stale
        indexes cannot bypass newer quality decisions.
        """
        page_status = meta.get("page_verification_status")
        if purpose != ContentUsagePurpose.INTERNAL_ACADEMIC_REVIEW and page_status in cls._BLOCKED_PAGE_STATUSES:
            return False

        r_type = meta.get("region_type", RegionType.TEXT)
        p_status = meta.get("processing_status")
        if not p_status:
            # Legacy unannotated chunk cannot bypass strict generation/research gates
            return purpose == ContentUsagePurpose.INTERNAL_ACADEMIC_REVIEW and reviewer_authorized

        return cls.check_region_eligibility(
            region_type=r_type,
            processing_status=p_status,
            purpose=purpose,
            reviewer_authorized=reviewer_authorized,
            textbook_stage=meta.get("textbook_stage"),
            is_blank=bool(meta.get("is_blank", False)),
        )

    @classmethod
    def is_textbook_explanation_eligible(cls, content_metadata: Any) -> bool:
        """
        Stage 1.7.6 fail-closed gate for ordinary textbook explanation retrieval.
        Requires classification_status == VERIFIED AND section_role == BODY.
        """
        from backend.app.ingestion.section_role_classifier import is_section_role_eligible_for_explanation

        return is_section_role_eligible_for_explanation(content_metadata)

    @classmethod
    def is_candidate_explanation_eligible(cls, meta: Dict[str, Any]) -> bool:
        """
        Stage 1.7.7 shared candidate filter for BM25, Dense, Hybrid, and final RAG context.
        - Non-textbook sources (explicit source_type outside TEXTBOOK/TEXTBOOK_PASSAGE) pass through.
        - Textbook candidates fail closed unless classification_status == VERIFIED AND section_role == BODY.
        """
        if not isinstance(meta, dict):
            return False
        src_type = meta.get("source_type")
        if src_type not in (None, "", "TEXTBOOK", "TEXTBOOK_PASSAGE"):
            return True
        if "content_metadata" in meta:
            return cls.is_textbook_explanation_eligible(meta.get("content_metadata"))
        return cls.is_textbook_explanation_eligible(meta)
