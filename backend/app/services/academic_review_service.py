"""
Academic Review & Content Activation Service (Sprint 2 — Batch 4).

Provides:
- Filterable review queue over staged LearningContent + TextbookPageRecord + TextbookRegionRecord
- Trusted reviewer-only Approve / Reject / Request Correction workflow with history & versioning
- Separate purpose-specific eligibility (student_learning, operational_practice, question_generation, formal_research)
- Idempotent promotion of ONLY human-approved LearningContent into the active runtime DB
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy.orm import Session

from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.models.textbook_models import (
    RegionProcessingStatus,
    TextbookPageRecord,
    TextbookRegionRecord,
    TextbookVolume,
)


VALID_DECISIONS = {"APPROVE", "REJECT", "REQUEST_CORRECTION"}


def _get_review_meta(lc: LearningContent) -> Dict[str, Any]:
    meta = dict(lc.content_metadata or {})
    return dict(meta.get("academic_review") or {})


class AcademicReviewService:
    """Manages academic review of staged textbook LearningContent and idempotent promotion."""

    def __init__(self, db: Session):
        self.db = db

    def list_review_queue(
        self,
        *,
        standard_id: Optional[str] = None,
        subject_id: Optional[str] = None,
        chapter_id: Optional[str] = None,
        topic_id: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        issue_type: Optional[str] = None,
        prioritize_complete_chapters: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        q = (
            self.db.query(LearningContent, Topic, Chapter, Subject, Standard)
            .join(Topic, Topic.id == LearningContent.topic_id)
            .join(Chapter, Chapter.id == Topic.chapter_id)
            .join(Subject, Subject.id == Chapter.subject_id)
            .join(Standard, Standard.id == Subject.standard_id)
        )
        if standard_id:
            q = q.filter(Standard.id == standard_id)
        if subject_id:
            q = q.filter(Subject.id == subject_id)
        if chapter_id:
            q = q.filter(Chapter.id == chapter_id)
        if topic_id:
            q = q.filter(Topic.id == topic_id)

        rows = q.order_by(Standard.grade_number.asc(), Chapter.chapter_number.asc(), LearningContent.source_page.asc()).all()

        items: List[Dict[str, Any]] = []
        for lc, topic, ch, subj, std in rows:
            rev = _get_review_meta(lc)
            rev_status = rev.get("status", "PENDING_ACADEMIC_REVIEW")
            if status and rev_status != status:
                continue
            if search:
                needle = search.strip().lower()
                haystack = f"{lc.title} {lc.content_text} {ch.title} {topic.title}".lower()
                if needle not in haystack:
                    continue

            # Lookup matching page & regions if staged
            regions_out: List[Dict[str, Any]] = []
            if lc.source_page is not None:
                tb_pages = (
                    self.db.query(TextbookPageRecord)
                    .join(TextbookVolume, TextbookVolume.id == TextbookPageRecord.textbook_id)
                    .filter(
                        TextbookVolume.subject_id == subj.id,
                        TextbookPageRecord.pdf_page_number == lc.source_page,
                    )
                    .all()
                )
                page_ids = [p.id for p in tb_pages]
                if page_ids:
                    regs = (
                        self.db.query(TextbookRegionRecord)
                        .filter(TextbookRegionRecord.textbook_page_id.in_(page_ids))
                        .order_by(TextbookRegionRecord.region_index.asc())
                        .all()
                    )
                    for r in regs:
                        regions_out.append(
                            {
                                "region_id": r.id,
                                "region_type": r.region_type,
                                "processing_status": r.processing_status,
                                "original_representation": r.original_representation,
                                "recovered_representation": r.recovered_representation,
                                "error_reason": r.error_reason,
                                "bbox": r.bbox_json,
                            }
                        )

            has_quarantined = any(
                r["processing_status"] == RegionProcessingStatus.QUARANTINED for r in regions_out
            )
            if issue_type == "QUARANTINED_REGIONS" and not has_quarantined:
                continue

            missing_prov = (not lc.source_document) or (lc.source_page is None)
            sci_issues = sum(
                1
                for r in regions_out
                if r["processing_status"]
                in (
                    RegionProcessingStatus.QUARANTINED,
                    RegionProcessingStatus.FAILED,
                    RegionProcessingStatus.RECOVERED_UNVERIFIED,
                )
            )
            items.append(
                {
                    "content_id": lc.id,
                    "chapter_id": ch.id,
                    "topic_id": topic.id,
                    "title": lc.title,
                    "content_text": lc.content_text,
                    "source_document": lc.source_document,
                    "source_page": lc.source_page,
                    "source_reference": lc.source_reference,
                    "missing_provenance": missing_prov,
                    "scientific_issue_count": sci_issues,
                    "standard_name": std.name,
                    "grade_number": std.grade_number,
                    "subject_name": subj.name,
                    "chapter_number": ch.chapter_number,
                    "chapter_title": ch.title,
                    "topic_title": topic.title,
                    "verification_status": rev_status,
                    "content_version": int(rev.get("content_version", 1)),
                    "reviewer_id": rev.get("reviewer_id"),
                    "reviewed_at": rev.get("reviewed_at"),
                    "purpose_eligibility": rev.get(
                        "purpose_eligibility",
                        {
                            "student_learning": False,
                            "operational_practice": False,
                            "question_generation": False,
                            "formal_research": False,
                        },
                    ),
                    "history": rev.get("history", []),
                    "regions": regions_out,
                    "has_quarantined_regions": any(
                        r["processing_status"] == RegionProcessingStatus.QUARANTINED for r in regions_out
                    ),
                }
            )

        # Compute chapter-wise review progress and prioritize near-complete pending chapters
        ch_totals: Dict[str, Dict[str, int]] = {}
        for it in items:
            cid = it["chapter_id"]
            if cid not in ch_totals:
                ch_totals[cid] = {"total": 0, "approved": 0, "pending": 0}
            ch_totals[cid]["total"] += 1
            if it["verification_status"] == "HUMAN_APPROVED":
                ch_totals[cid]["approved"] += 1
            elif it["verification_status"] == "PENDING_ACADEMIC_REVIEW":
                ch_totals[cid]["pending"] += 1

        for it in items:
            prog = ch_totals[it["chapter_id"]]
            it["chapter_review_progress"] = prog

        if prioritize_complete_chapters:
            items.sort(
                key=lambda it: (
                    0 if it["verification_status"] == "PENDING_ACADEMIC_REVIEW" else 1,
                    it["scientific_issue_count"],
                    it["chapter_review_progress"]["pending"],
                    it["grade_number"],
                    it["chapter_number"],
                )
            )

        total = len(items)
        backlog_stats = {
            "total": total,
            "pending": sum(1 for i in items if i["verification_status"] == "PENDING_ACADEMIC_REVIEW"),
            "approved": sum(1 for i in items if i["verification_status"] == "HUMAN_APPROVED"),
            "rejected": sum(1 for i in items if i["verification_status"] == "REJECTED"),
            "correction_requested": sum(1 for i in items if i["verification_status"] == "CORRECTION_REQUESTED"),
            "missing_provenance": sum(1 for i in items if i["missing_provenance"]),
        }
        return {
            "total": total,
            "backlog_stats": backlog_stats,
            "items": items[offset : offset + limit],
        }

    def submit_review_decision(
        self,
        *,
        content_id: str,
        reviewer_id: str,
        decision: str,
        notes: str = "",
        corrected_text: Optional[str] = None,
        expected_version: Optional[int] = None,
        student_learning: bool = False,
        operational_practice: bool = False,
        question_generation: bool = False,
        formal_research: bool = False,
    ) -> Dict[str, Any]:
        dec_upper = decision.strip().upper()
        if dec_upper not in VALID_DECISIONS:
            raise ValueError(f"Unsupported decision '{decision}'. Must be one of {sorted(VALID_DECISIONS)}.")

        lc = self.db.query(LearningContent).filter(LearningContent.id == content_id).first()
        if not lc:
            raise ValueError("LearningContent record not found.")

        now_iso = datetime.now(timezone.utc).isoformat()
        meta = dict(lc.content_metadata or {})
        prev_rev = dict(meta.get("academic_review") or {})
        prev_status = prev_rev.get("status", "PENDING_ACADEMIC_REVIEW")
        prev_version = int(prev_rev.get("content_version", 1))
        if expected_version is not None and prev_version != expected_version:
            raise RuntimeError(
                f"Stale content version: expected {expected_version}, current {prev_version}."
            )

        if dec_upper == "APPROVE" and lc.source_page is not None and not (corrected_text and corrected_text.strip()):
            # Prevent approving unresolved quarantined scientific regions without explicit correction
            topic = self.db.query(Topic).filter(Topic.id == lc.topic_id).first()
            ch = self.db.query(Chapter).filter(Chapter.id == topic.chapter_id).first() if topic else None
            if ch:
                q_regs = (
                    self.db.query(TextbookRegionRecord)
                    .join(TextbookPageRecord, TextbookPageRecord.id == TextbookRegionRecord.textbook_page_id)
                    .join(TextbookVolume, TextbookVolume.id == TextbookPageRecord.textbook_id)
                    .filter(
                        TextbookVolume.subject_id == ch.subject_id,
                        TextbookPageRecord.pdf_page_number == lc.source_page,
                        TextbookRegionRecord.processing_status == RegionProcessingStatus.QUARANTINED,
                    )
                    .count()
                )
                if q_regs > 0:
                    raise ValueError(
                        "Cannot approve content with unresolved QUARANTINED scientific regions without providing corrected_text."
                    )
        history = list(prev_rev.get("history") or [])

        if dec_upper == "APPROVE":
            new_status = "HUMAN_APPROVED"
            elig = {
                "student_learning": bool(student_learning),
                "operational_practice": bool(operational_practice),
                "question_generation": bool(question_generation),
                "formal_research": bool(formal_research),
            }
        elif dec_upper == "REJECT":
            new_status = "REJECTED"
            elig = {
                "student_learning": False,
                "operational_practice": False,
                "question_generation": False,
                "formal_research": False,
            }
        else:
            new_status = "CORRECTION_REQUESTED"
            elig = {
                "student_learning": False,
                "operational_practice": False,
                "question_generation": False,
                "formal_research": False,
            }

        history.append(
            {
                "timestamp": now_iso,
                "reviewer_id": reviewer_id,
                "previous_status": prev_status,
                "new_status": new_status,
                "notes": notes,
                "previous_text_snapshot": lc.content_text if corrected_text is not None else None,
            }
        )

        if corrected_text is not None and corrected_text.strip():
            lc.content_text = corrected_text.strip()

        new_version = prev_version + 1
        meta["academic_review"] = {
            "status": new_status,
            "reviewer_id": reviewer_id,
            "reviewed_at": now_iso,
            "content_version": new_version,
            "notes": notes,
            "purpose_eligibility": elig,
            "history": history,
        }
        lc.content_metadata = meta
        self.db.commit()
        self.db.refresh(lc)

        return {
            "content_id": lc.id,
            "verification_status": new_status,
            "content_version": new_version,
            "reviewer_id": reviewer_id,
            "reviewed_at": now_iso,
            "purpose_eligibility": elig,
            "history_count": len(history),
        }

    def list_pyq_review_queue(
        self,
        *,
        paper_identifier: Optional[str] = None,
        quarantine_status: Optional[str] = None,
        has_diagram: Optional[bool] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """List quarantined or diagram-bearing PYQ questions for academic review."""
        from backend.app.models.competitive_models import ExamPaper, Question

        q = self.db.query(Question, ExamPaper).join(ExamPaper, Question.exam_paper_id == ExamPaper.id)
        if paper_identifier:
            q = q.filter(ExamPaper.paper_identifier == paper_identifier)
        if quarantine_status:
            q = q.filter(Question.quarantine_status == quarantine_status.upper())
        else:
            q = q.filter(
                (Question.quarantine_status != "CLEAN") | (Question.diagram_asset_url.isnot(None))
            )
        if has_diagram is True:
            q = q.filter(Question.diagram_asset_url.isnot(None))
        elif has_diagram is False:
            q = q.filter(Question.diagram_asset_url.is_(None))

        rows = q.order_by(ExamPaper.exam_year.desc(), Question.paper_question_number.asc()).all()
        items = []
        for question, paper in rows:
            items.append(
                {
                    "question_id": question.id,
                    "paper_identifier": paper.paper_identifier,
                    "exam_code": paper.exam_code,
                    "exam_year": paper.exam_year,
                    "paper_question_number": question.paper_question_number,
                    "question_type": question.question_type,
                    "question_text": question.question_text,
                    "diagram_asset_url": question.diagram_asset_url,
                    "source_document_name": Path(paper.source_pdf_path).name if paper.source_pdf_path else paper.paper_identifier,
                    "source_reference": f"{paper.paper_identifier} Q{question.paper_question_number}",
                    "source_evidence": question.official_status_evidence,
                    "quarantine_status": question.quarantine_status,
                    "verification_status": question.verification_status,
                    "answer_verification_status": question.answer_verification_status,
                    "eligibility_for_scoring": question.eligibility_for_scoring,
                    "publish_permission": question.publish_permission,
                    "correct_answer_raw": question.correct_answer_raw,
                    "options": [
                        {
                            "option_key": op.option_key,
                            "option_text": op.option_text,
                            "diagram_asset_url": op.diagram_asset_url,
                            "is_correct": bool(op.is_correct),
                        }
                        for op in sorted(question.options, key=lambda o: o.sort_order)
                    ],
                }
            )

        total = len(items)
        return {
            "total": total,
            "quarantined_count": sum(1 for i in items if i["quarantine_status"] != "CLEAN"),
            "with_diagram_count": sum(1 for i in items if i["diagram_asset_url"]),
            "items": items[offset : offset + limit],
        }

    def submit_pyq_review_decision(
        self,
        *,
        question_id: str,
        reviewer_id: str,
        decision: str,
        notes: str = "",
        corrected_text: Optional[str] = None,
        official_answer: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Approve, reject, or request correction on a multimodal/quarantined PYQ question."""
        from backend.app.models.competitive_models import Question, QuestionVerificationLog

        dec_upper = decision.strip().upper()
        if dec_upper not in VALID_DECISIONS:
            raise ValueError(f"Unsupported decision '{decision}'. Must be one of {sorted(VALID_DECISIONS)}.")

        q = self.db.query(Question).filter(Question.id == question_id).first()
        if not q:
            raise ValueError("PYQ Question record not found.")

        prev_status = q.verification_status
        if corrected_text and corrected_text.strip():
            q.question_text = corrected_text.strip()

        if dec_upper == "APPROVE":
            if len((q.question_text or "").strip()) < 10:
                raise ValueError("Cannot approve PYQ question with incomplete stem text.")
            if len((notes or "").strip()) < 5:
                raise ValueError("Cannot approve PYQ question without substantive academic review notes.")
            low_stem = (q.question_text or "").lower()
            if (
                q.eligibility_for_scoring == "INELIGIBLE_REQUIRES_ASSET"
                or any(p in low_stem for p in ("shown in the figure", "shown in figure", "adjacent figure"))
            ) and not q.diagram_asset_url:
                raise ValueError("Diagram-dependent PYQ question cannot be approved without an attached visual asset.")
            ans_to_use = (official_answer or q.correct_answer_raw or "").strip()
            if not ans_to_use and q.official_status not in ("DROPPED", "BONUS"):
                raise ValueError(
                    "Cannot approve PYQ question for scoring without an official verified answer."
                )
            if q.question_type in ("SCQ", "MCQ_MULTIPLE") and q.official_status not in ("DROPPED", "BONUS"):
                if len(q.options) < 2:
                    raise ValueError("Objective PYQ question cannot be approved without complete options.")
                opt_keys = {op.option_key.upper() for op in q.options}
                ans_keys = {k.strip().upper() for k in ans_to_use.split(",") if k.strip()}
                if not ans_keys or not ans_keys.issubset(opt_keys):
                    raise ValueError(
                        f"Official answer '{ans_to_use}' does not match available option keys {sorted(opt_keys)}."
                    )
                for op in q.options:
                    op.is_correct = op.option_key.upper() in ans_keys
            if official_answer and official_answer.strip():
                q.correct_answer_raw = official_answer.strip()
            q.answer_verification_status = "VERIFIED"
            q.quarantine_status = "CLEAN"
            q.verification_status = "VERIFIED"
            q.eligibility_for_scoring = "ELIGIBLE_FOR_SCORING"
            q.publish_permission = "APPROVED"
        elif dec_upper == "REJECT":
            q.quarantine_status = "REJECTED"
            q.verification_status = "REJECTED"
            q.eligibility_for_scoring = "INELIGIBLE_REJECTED"
            q.publish_permission = "FORBIDDEN"
        else:
            q.quarantine_status = "REVIEW_REQUIRED"
            q.verification_status = "REVIEW_PENDING"
            q.publish_permission = "FORBIDDEN"

        self.db.add(
            QuestionVerificationLog(
                id=str(uuid.uuid4()),
                question_id=q.id,
                verified_by=reviewer_id,
                previous_status=prev_status,
                new_status=q.verification_status,
                action_type=f"ACADEMIC_PYQ_{dec_upper}",
                review_notes=notes or f"Academic reviewer decision: {dec_upper}",
            )
        )
        self.db.commit()
        self.db.refresh(q)
        return {
            "question_id": q.id,
            "quarantine_status": q.quarantine_status,
            "verification_status": q.verification_status,
            "eligibility_for_scoring": q.eligibility_for_scoring,
            "publish_permission": q.publish_permission,
            "diagram_asset_url": q.diagram_asset_url,
        }

    @staticmethod
    def mcq_content_fingerprint(q: Any) -> str:
        corr = q.correct_option.value if hasattr(q.correct_option, "value") else str(q.correct_option)
        payload = f"{q.question_text}|{q.option_a}|{q.option_b}|{q.option_c}|{q.option_d}|{corr}|{q.language or ''}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def list_mcq_review_queue(
        self,
        *,
        topic_id: Optional[str] = None,
        subject_id: Optional[str] = None,
        chapter_id: Optional[str] = None,
        difficulty: Optional[str] = None,
        validation_outcome: Optional[str] = None,
        batch_id: Optional[str] = None,
        round_slot: Optional[str] = None,
        status_filter: Optional[str] = "DRAFT",
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        from backend.app.domain.enums import QuestionDifficulty, QuestionStatus
        from backend.app.models.assessment_models import MCQQuestion, QuestionHistory
        from backend.app.models.curriculum_models import Chapter, Subject
        from backend.app.services.question_quality_service import QuestionQualityValidator
        from backend.app.services.research_pilot_readiness_service import ResearchPilotReadinessService

        qry = (
            self.db.query(MCQQuestion)
            .join(Topic, Topic.id == MCQQuestion.topic_id)
            .join(Chapter, Chapter.id == Topic.chapter_id)
            .join(Subject, Subject.id == Chapter.subject_id)
        )
        if topic_id:
            qry = qry.filter(MCQQuestion.topic_id == topic_id)
        if chapter_id:
            qry = qry.filter(Chapter.id == chapter_id)
        if subject_id:
            qry = qry.filter((Subject.id == subject_id) | (Subject.code == subject_id))
        if round_slot:
            qry = qry.filter(MCQQuestion.generation_version.like(f"%:{round_slot}:%"))
        if status_filter:
            qry = qry.filter(MCQQuestion.status == QuestionStatus(status_filter.upper()))
        if difficulty:
            diff_u = difficulty.strip().upper()
            try:
                qry = qry.filter(MCQQuestion.difficulty == QuestionDifficulty(diff_u))
            except ValueError:
                pass

        rows = qry.order_by(MCQQuestion.created_at.asc(), MCQQuestion.id.asc()).all()
        outcome_filter = validation_outcome.strip().upper() if validation_outcome else None
        diff_filter = difficulty.strip().upper() if difficulty else None
        batch_filter = batch_id.strip() if batch_id else None

        enriched_rows = []
        for q in rows:
            hist = self.db.query(QuestionHistory).filter(QuestionHistory.question_id == q.id).first()
            meta = dict(hist.generation_metadata or {}) if hist and isinstance(hist.generation_metadata, dict) else {}
            topic = self.db.query(Topic).filter(Topic.id == q.topic_id).first()
            ch = self.db.query(Chapter).filter(Chapter.id == topic.chapter_id).first() if topic else None
            subj = self.db.query(Subject).filter(Subject.id == ch.subject_id).first() if ch else None

            corr = q.correct_option.value if hasattr(q.correct_option, "value") else str(q.correct_option)
            diff = q.difficulty.value if hasattr(q.difficulty, "value") else str(q.difficulty)
            intended_diff = meta.get("intended_difficulty")

            if diff_filter and diff.upper() != diff_filter and (intended_diff or "").upper() != diff_filter:
                continue
            if batch_filter and meta.get("generation_batch_id") != batch_filter:
                continue

            src_text = None
            if q.source_content_id:
                lc = self.db.query(LearningContent).filter(LearningContent.id == q.source_content_id).first()
                src_text = lc.content_text if lc else None

            stored_outcome = meta.get("validation_outcome")
            if stored_outcome:
                sci_outcome = stored_outcome
                sci_warnings = list(meta.get("validation_warnings") or [])
                sci_errors = list(meta.get("validation_errors") or [])
                sci_checks = dict(meta.get("validation_checks") or {})
            else:
                sci_res = QuestionQualityValidator.validate_scientific_quality(
                    question_text=q.question_text,
                    option_a=q.option_a,
                    option_b=q.option_b,
                    option_c=q.option_c,
                    option_d=q.option_d,
                    correct_option=corr,
                    explanation=q.explanation or "",
                    subject_code=subj.code if subj else None,
                    source_text=src_text,
                    math_check_expression=meta.get("math_check_expression"),
                )
                sci_outcome = sci_res.outcome
                sci_warnings = list(sci_res.warnings)
                sci_errors = list(sci_res.errors)
                sci_checks = dict(sci_res.checks)

            if outcome_filter and sci_outcome.upper() != outcome_filter:
                continue

            enriched_rows.append((q, topic, ch, subj, corr, diff, meta, sci_outcome, sci_warnings, sci_errors, sci_checks))

        filtered_qs = [r[0] for r in enriched_rows]
        dist = ResearchPilotReadinessService._answer_distribution(filtered_qs)
        bias = ResearchPilotReadinessService._has_answer_key_bias(filtered_qs)

        items = []
        for q, topic, ch, subj, corr, diff, meta, sci_outcome, sci_warnings, sci_errors, sci_checks in enriched_rows[offset : offset + limit]:
            val = QuestionQualityValidator.validate_candidate(
                self.db,
                topic_id=q.topic_id,
                question_text=q.question_text,
                option_a=q.option_a,
                option_b=q.option_b,
                option_c=q.option_c,
                option_d=q.option_d,
                correct_option=corr,
                explanation=q.explanation or "",
                source_content_id=q.source_content_id,
                language=q.language,
                generation_version=q.generation_version,
                exclude_question_id=q.id,
            )
            gv = q.generation_version or ""
            slot = gv.split(":")[1] if gv.count(":") >= 2 else None
            items.append(
                {
                    "id": q.id,
                    "topic_id": q.topic_id,
                    "topic_title": topic.title if topic else None,
                    "chapter_id": ch.id if ch else None,
                    "chapter_title": ch.title if ch else None,
                    "subject_id": subj.id if subj else None,
                    "subject_code": subj.code if subj else None,
                    "subject_name": subj.name if subj else None,
                    "source_content_id": q.source_content_id,
                    "question_text": q.question_text,
                    "options": {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d},
                    "correct_option": corr,
                    "explanation": q.explanation,
                    "difficulty": diff,
                    "intended_difficulty": meta.get("intended_difficulty"),
                    "status": q.status.value if hasattr(q.status, "value") else str(q.status),
                    "language": q.language,
                    "generation_model": meta.get("generation_model") or q.generation_model,
                    "generation_version": q.generation_version,
                    "generation_batch_id": meta.get("generation_batch_id"),
                    "citation": meta.get("citation"),
                    "source_fingerprint": meta.get("source_fingerprint"),
                    "round_slot": slot,
                    "formal_assessment_eligible": bool(q.formal_assessment_eligible),
                    "reviewer_id": q.reviewer_id,
                    "reviewed_at": q.reviewed_at.isoformat() if q.reviewed_at else None,
                    "content_fingerprint": self.mcq_content_fingerprint(q),
                    "quality_flags": list(val.errors),
                    "is_structurally_valid": val.is_structurally_valid,
                    "validation_outcome": sci_outcome,
                    "validation_warnings": sci_warnings,
                    "validation_errors": sci_errors,
                    "validation_checks": sci_checks,
                    "review_history": list(meta.get("review_history") or []),
                    "round_eligible_if_approved": bool(
                        val.is_structurally_valid
                        and sci_outcome != "VALIDATION_FAILED"
                        and q.language
                        and str(q.language).strip()
                    ),
                }
            )

        return {
            "total": len(enriched_rows),
            "answer_position_distribution": dist,
            "answer_key_bias_detected": bias,
            "items": items,
        }

    def revalidate_mcq_question(
        self,
        *,
        question_id: str,
        reviewer_id: str,
        question_text: Optional[str] = None,
        option_a: Optional[str] = None,
        option_b: Optional[str] = None,
        option_c: Optional[str] = None,
        option_d: Optional[str] = None,
        correct_option: Optional[str] = None,
        explanation: Optional[str] = None,
        math_check_expression: Optional[str] = None,
        notes: str = "",
    ) -> Dict[str, Any]:
        """Apply optional corrections, re-run EI-4A validation, keep DRAFT, and append audit history."""
        import hashlib
        from backend.app.domain.enums import OptionKey, QuestionStatus
        from backend.app.models.assessment_models import MCQQuestion, QuestionHistory
        from backend.app.models.curriculum_models import Chapter, Subject
        from backend.app.services.question_quality_service import QuestionQualityValidator

        q = self.db.query(MCQQuestion).filter(MCQQuestion.id == question_id).first()
        if not q:
            raise ValueError(f"MCQQuestion '{question_id}' not found.")

        if question_text is not None:
            q.question_text = question_text.strip()
        if option_a is not None:
            q.option_a = option_a.strip()
        if option_b is not None:
            q.option_b = option_b.strip()
        if option_c is not None:
            q.option_c = option_c.strip()
        if option_d is not None:
            q.option_d = option_d.strip()
        if correct_option is not None:
            ck = correct_option.strip().upper()
            if ck not in ("A", "B", "C", "D"):
                raise ValueError(f"Invalid correct_option '{correct_option}'.")
            q.correct_option = OptionKey[ck]
        if explanation is not None:
            q.explanation = explanation.strip()

        # Any correction resets status to DRAFT and removes formal eligibility until human re-approval
        q.status = QuestionStatus.DRAFT
        q.formal_assessment_eligible = False

        topic = self.db.query(Topic).filter(Topic.id == q.topic_id).first()
        ch = self.db.query(Chapter).filter(Chapter.id == topic.chapter_id).first() if topic else None
        subj = self.db.query(Subject).filter(Subject.id == ch.subject_id).first() if ch else None
        src_text = None
        if q.source_content_id:
            lc = self.db.query(LearningContent).filter(LearningContent.id == q.source_content_id).first()
            src_text = lc.content_text if lc else None

        hist = self.db.query(QuestionHistory).filter(QuestionHistory.question_id == q.id).first()
        meta = dict(hist.generation_metadata or {}) if hist and isinstance(hist.generation_metadata, dict) else {}
        math_expr = math_check_expression if math_check_expression is not None else meta.get("math_check_expression")

        corr = q.correct_option.value if hasattr(q.correct_option, "value") else str(q.correct_option)
        sci_res = QuestionQualityValidator.validate_scientific_quality(
            question_text=q.question_text,
            option_a=q.option_a,
            option_b=q.option_b,
            option_c=q.option_c,
            option_d=q.option_d,
            correct_option=corr,
            explanation=q.explanation or "",
            subject_code=subj.code if subj else None,
            source_text=src_text,
            math_check_expression=math_expr,
        )

        now_iso = datetime.now(timezone.utc).isoformat()
        review_hist = list(meta.get("review_history") or [])
        review_hist.append(
            {
                "action": "REVALIDATED",
                "reviewer_id": reviewer_id,
                "timestamp": now_iso,
                "validation_outcome": sci_res.outcome,
                "notes": notes,
            }
        )
        meta.update(
            {
                "math_check_expression": math_expr,
                "validation_outcome": sci_res.outcome,
                "validation_warnings": list(sci_res.warnings),
                "validation_errors": list(sci_res.errors),
                "validation_checks": dict(sci_res.checks),
                "review_history": review_hist,
            }
        )
        norm_text = " ".join((q.question_text or "").strip().lower().split())
        if hist:
            hist.normalized_question_text = norm_text
            hist.text_hash = hashlib.sha256(norm_text.encode("utf-8")).hexdigest()
            hist.generation_metadata = meta
        else:
            self.db.add(
                QuestionHistory(
                    id=str(uuid.uuid4()),
                    question_id=q.id,
                    normalized_question_text=norm_text,
                    text_hash=hashlib.sha256(norm_text.encode("utf-8")).hexdigest(),
                    generation_metadata=meta,
                )
            )

        self.db.commit()
        self.db.refresh(q)
        return {
            "id": q.id,
            "status": q.status.value if hasattr(q.status, "value") else str(q.status),
            "formal_assessment_eligible": False,
            "content_fingerprint": self.mcq_content_fingerprint(q),
            "validation_outcome": sci_res.outcome,
            "validation_warnings": list(sci_res.warnings),
            "validation_errors": list(sci_res.errors),
            "validation_checks": dict(sci_res.checks),
            "review_history": review_hist,
        }

    def submit_mcq_review_decision(
        self,
        *,
        question_id: str,
        reviewer_id: str,
        decision: str,
        expected_content_fingerprint: str,
        formal_assessment_eligible: bool = False,
        notes: str = "",
    ) -> Dict[str, Any]:
        from backend.app.domain.enums import QuestionStatus
        from backend.app.models.assessment_models import MCQQuestion, QuestionHistory
        from backend.app.models.curriculum_models import Chapter, Subject
        from backend.app.services.question_quality_service import QuestionQualityValidator

        dec_upper = decision.strip().upper()
        if dec_upper not in VALID_DECISIONS:
            raise ValueError(f"Unsupported decision '{decision}'.")

        q = self.db.query(MCQQuestion).filter(MCQQuestion.id == question_id).first()
        if not q:
            raise ValueError(f"MCQQuestion '{question_id}' not found.")

        actual_fp = self.mcq_content_fingerprint(q)
        if expected_content_fingerprint != actual_fp:
            raise RuntimeError(
                f"Content fingerprint mismatch (expected {expected_content_fingerprint}, actual {actual_fp}). "
                "Reload the item before submitting a review decision."
            )

        hist = self.db.query(QuestionHistory).filter(QuestionHistory.question_id == q.id).first()
        meta = dict(hist.generation_metadata or {}) if hist and isinstance(hist.generation_metadata, dict) else {}
        prev_status = q.status.value if hasattr(q.status, "value") else str(q.status)

        if dec_upper == "APPROVE":
            corr = q.correct_option.value if hasattr(q.correct_option, "value") else str(q.correct_option)
            val = QuestionQualityValidator.validate_candidate(
                self.db,
                topic_id=q.topic_id,
                question_text=q.question_text,
                option_a=q.option_a,
                option_b=q.option_b,
                option_c=q.option_c,
                option_d=q.option_d,
                correct_option=corr,
                explanation=q.explanation or "",
                source_content_id=q.source_content_id,
                language=q.language,
                generation_version=q.generation_version,
                exclude_question_id=q.id,
            )
            topic = self.db.query(Topic).filter(Topic.id == q.topic_id).first()
            ch = self.db.query(Chapter).filter(Chapter.id == topic.chapter_id).first() if topic else None
            subj = self.db.query(Subject).filter(Subject.id == ch.subject_id).first() if ch else None
            src_text = None
            if q.source_content_id:
                lc = self.db.query(LearningContent).filter(LearningContent.id == q.source_content_id).first()
                src_text = lc.content_text if lc else None

            sci_res = QuestionQualityValidator.validate_scientific_quality(
                question_text=q.question_text,
                option_a=q.option_a,
                option_b=q.option_b,
                option_c=q.option_c,
                option_d=q.option_d,
                correct_option=corr,
                explanation=q.explanation or "",
                subject_code=subj.code if subj else None,
                source_text=src_text,
                math_check_expression=meta.get("math_check_expression"),
            )
            if sci_res.outcome == "VALIDATION_FAILED":
                raise ValueError(
                    f"Cannot approve VALIDATION_FAILED question without correction and revalidation: {sci_res.errors}"
                )
            if formal_assessment_eligible and (not val.is_structurally_valid or not (q.language and q.language.strip())):
                raise ValueError(f"Item fails formal research eligibility checks: {val.errors}")
            q.status = QuestionStatus.APPROVED
            q.formal_assessment_eligible = bool(formal_assessment_eligible)
        elif dec_upper == "REJECT":
            q.status = QuestionStatus.REJECTED
            q.formal_assessment_eligible = False
        else:
            q.status = QuestionStatus.DRAFT
            q.formal_assessment_eligible = False

        now_dt = datetime.now(timezone.utc)
        q.reviewer_id = reviewer_id
        q.reviewed_at = now_dt

        new_status = q.status.value if hasattr(q.status, "value") else str(q.status)
        review_hist = list(meta.get("review_history") or [])
        review_hist.append(
            {
                "action": dec_upper,
                "previous_status": prev_status,
                "new_status": new_status,
                "reviewer_id": reviewer_id,
                "timestamp": now_dt.isoformat(),
                "content_fingerprint": actual_fp,
                "formal_assessment_eligible": bool(q.formal_assessment_eligible),
                "notes": notes,
            }
        )
        meta["review_history"] = review_hist
        if hist:
            hist.generation_metadata = meta
        else:
            norm_text = " ".join((q.question_text or "").strip().lower().split())
            self.db.add(
                QuestionHistory(
                    id=str(uuid.uuid4()),
                    question_id=q.id,
                    normalized_question_text=norm_text,
                    text_hash=hashlib.sha256(norm_text.encode("utf-8")).hexdigest(),
                    generation_metadata=meta,
                )
            )

        self.db.commit()
        self.db.refresh(q)
        return {
            "id": q.id,
            "status": new_status,
            "formal_assessment_eligible": bool(q.formal_assessment_eligible),
            "reviewer_id": q.reviewer_id,
            "reviewed_at": q.reviewed_at.isoformat() if q.reviewed_at else None,
            "content_fingerprint": actual_fp,
            "notes": notes,
            "review_history": review_hist,
        }

    @staticmethod
    def learning_content_fingerprint(lc: LearningContent) -> str:
        payload = f"{lc.id}|{lc.topic_id}|{lc.title or ''}|{lc.content_text or ''}|{lc.source_document or ''}|{lc.source_page or ''}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _staging_item_payload(staging_db: Session, lc: LearningContent) -> Dict[str, Any]:
        from backend.app.models.curriculum_models import Chapter, Standard, Subject
        from backend.app.models.textbook_models import TextbookPageRecord, TextbookRegionRecord, TextbookVolume

        topic = staging_db.query(Topic).filter(Topic.id == lc.topic_id).first()
        chapter = staging_db.query(Chapter).filter(Chapter.id == topic.chapter_id).first() if topic else None
        subject = staging_db.query(Subject).filter(Subject.id == chapter.subject_id).first() if chapter else None
        standard = staging_db.query(Standard).filter(Standard.id == subject.standard_id).first() if subject else None

        meta = lc.content_metadata if isinstance(lc.content_metadata, dict) else {}
        rev_meta = _get_review_meta(lc)
        pages = staging_db.query(TextbookPageRecord).filter(TextbookPageRecord.topic_id == lc.topic_id).all() if lc.topic_id else []
        tb_vol = None
        if pages:
            tb_vol = staging_db.query(TextbookVolume).filter(TextbookVolume.id == pages[0].textbook_id).first()
        page_ids = [p.id for p in pages]
        regions = (
            staging_db.query(TextbookRegionRecord)
            .filter(TextbookRegionRecord.textbook_page_id.in_(page_ids))
            .all()
            if page_ids
            else []
        )
        quarantined_regions = [r for r in regions if r.processing_status in ("QUARANTINED", "FAILED")]
        quarantine_status = "QUARANTINED" if quarantined_regions else "CLEAN"
        extraction_quality = pages[0].verification_status if pages else str(meta.get("verification_status", "UNVERIFIED"))
        usage_rights = str(meta.get("usage_rights", "PENDING_LEGAL_REVIEW"))

        return {
            "id": lc.id,
            "title": lc.title,
            "content_type": lc.content_type.value if hasattr(lc.content_type, "value") else str(lc.content_type),
            "content_text": lc.content_text,
            "textbook_provenance": {
                "volume_title": tb_vol.title if tb_vol else lc.source_document,
                "edition": tb_vol.edition if tb_vol else None,
                "publisher": tb_vol.publisher if tb_vol else None,
                "document_sha256": tb_vol.document_sha256 if tb_vol else None,
                "source_page": lc.source_page,
                "source_reference": lc.source_reference,
            },
            "chapter_topic_mapping": {
                "grade_number": standard.grade_number if standard else None,
                "subject_name": subject.name if subject else None,
                "chapter_number": chapter.chapter_number if chapter else None,
                "chapter_title": chapter.title if chapter else None,
                "topic_id": lc.topic_id,
                "topic_title": topic.title if topic else None,
            },
            "equations_count": sum(1 for p in pages if p.has_math_regions) + sum(1 for r in regions if r.region_type == "MATH"),
            "diagrams_count": sum(p.figure_count or 0 for p in pages),
            "extraction_quality": extraction_quality,
            "usage_rights": usage_rights,
            "quarantine_status": quarantine_status,
            "review_status": rev_meta.get("status", "PENDING_REVIEW"),
            "content_fingerprint": AcademicReviewService.learning_content_fingerprint(lc),
        }

    def list_staging_review_queue(
        self,
        *,
        staging_db: Session,
        subject_filter: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        from backend.app.models.curriculum_models import Chapter, Subject

        qry = staging_db.query(LearningContent)
        if subject_filter:
            qry = (
                qry.join(Topic, Topic.id == LearningContent.topic_id)
                .join(Chapter, Chapter.id == Topic.chapter_id)
                .join(Subject, Subject.id == Chapter.subject_id)
                .filter(Subject.name.ilike(f"%{subject_filter.strip()}%"))
            )
        total = qry.count()
        rows = qry.order_by(LearningContent.id.asc()).offset(offset).limit(limit).all()
        return {
            "total": total,
            "offset": offset,
            "limit": limit,
            "items": [self._staging_item_payload(staging_db, r) for r in rows],
        }

    def promote_staged_learning_content(
        self,
        *,
        staging_db: Session,
        learning_content_id: str,
        reviewer_id: str,
        expected_content_fingerprint: str,
        usage_rights_cleared: bool = False,
        notes: str = "",
    ) -> Dict[str, Any]:
        """Promote a single, human-approved, non-quarantined, rights-cleared staged record idempotently."""
        lc = staging_db.query(LearningContent).filter(LearningContent.id == learning_content_id).first()
        if not lc:
            raise ValueError(f"Staged LearningContent '{learning_content_id}' not found.")

        actual_fp = self.learning_content_fingerprint(lc)
        if expected_content_fingerprint != actual_fp:
            raise RuntimeError(
                f"Content fingerprint mismatch (expected {expected_content_fingerprint}, actual {actual_fp})."
            )

        payload = self._staging_item_payload(staging_db, lc)
        if payload["quarantine_status"] != "CLEAN":
            raise ValueError(f"Cannot promote quarantined/failed content ({payload['quarantine_status']}).")
        if payload["extraction_quality"] in ("NEEDS_OCR", "QUARANTINED_MATH_REGIONS", "NEEDS_MATH_REVIEW", "FAILED", "UNVERIFIED"):
            raise ValueError(f"Cannot promote unverified extraction quality ({payload['extraction_quality']}).")
        if not usage_rights_cleared and payload["usage_rights"] != "CLEARED":
            raise ValueError("Usage rights clearance is required before promoting staged content.")

        rt_topic = self.db.query(Topic).filter(Topic.id == lc.topic_id).first()
        if not rt_topic:
            raise ValueError(f"Target runtime Topic '{lc.topic_id}' not found for staged promotion.")

        new_meta = dict(lc.content_metadata) if isinstance(lc.content_metadata, dict) else {}
        new_meta["academic_review"] = {
            "status": "HUMAN_APPROVED",
            "reviewer_id": reviewer_id,
            "reviewed_at": datetime.now(timezone.utc).isoformat(),
            "notes": notes,
            "source_fingerprint": actual_fp,
            "usage_rights": "CLEARED",
            "purpose_eligibility": {
                "student_learning": True,
                "practice_generation": True,
                "rag_grounding": True,
            },
        }
        existing = self.db.query(LearningContent).filter(LearningContent.id == lc.id).first()
        action = "REUSED_OR_UPDATED" if existing else "PROMOTED"
        if existing:
            existing.content_text = lc.content_text
            existing.content_metadata = new_meta
        else:
            self.db.add(
                LearningContent(
                    id=lc.id,
                    topic_id=lc.topic_id,
                    content_type=lc.content_type,
                    title=lc.title,
                    content_text=lc.content_text,
                    source_document=lc.source_document,
                    source_page=lc.source_page,
                    source_reference=lc.source_reference,
                    chunk_identifier=lc.chunk_identifier,
                    content_metadata=new_meta,
                )
            )
        self.db.commit()
        return {
            "id": lc.id,
            "action": action,
            "status": "HUMAN_APPROVED",
            "reviewer_id": reviewer_id,
            "content_fingerprint": actual_fp,
        }


def promote_approved_learning_content(
    *,
    staging_db: Session,
    runtime_db: Session,
) -> Dict[str, int]:
    """
    Idempotently promote ONLY HUMAN_APPROVED LearningContent (with student_learning=True)
    from staging into the active runtime database. Never promotes unreviewed or rejected rows.
    """
    staged_rows = staging_db.query(LearningContent).all()
    stats = {"promoted": 0, "updated": 0, "skipped_unapproved": 0, "skipped_missing_topic": 0}

    for row in staged_rows:
        rev = _get_review_meta(row)
        elig = rev.get("purpose_eligibility") or {}
        if rev.get("status") != "HUMAN_APPROVED" or not elig.get("student_learning"):
            stats["skipped_unapproved"] += 1
            continue

        rt_topic = runtime_db.query(Topic).filter(Topic.id == row.topic_id).first()
        if not rt_topic:
            stats["skipped_missing_topic"] += 1
            continue

        existing = runtime_db.query(LearningContent).filter(LearningContent.id == row.id).first()
        if existing:
            existing.content_text = row.content_text
            existing.content_metadata = row.content_metadata
            stats["updated"] += 1
        else:
            runtime_db.add(
                LearningContent(
                    id=row.id or str(uuid.uuid4()),
                    topic_id=row.topic_id,
                    content_type=row.content_type,
                    title=row.title,
                    content_text=row.content_text,
                    source_document=row.source_document,
                    source_page=row.source_page,
                    source_reference=row.source_reference,
                    chunk_identifier=row.chunk_identifier,
                    content_metadata=row.content_metadata,
                )
            )
            stats["promoted"] += 1

    runtime_db.commit()
    return stats
