"""
Controlled, Idempotent Curriculum Promotion Service (Sprint 1 — Batch 1).

Promotes validated Standard 11-12 curriculum structure metadata from an isolated
staging database into the active runtime database while keeping unverified
scientific content, quarantined regions, and student PII strictly isolated.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple
import hashlib
import uuid

from sqlalchemy.orm import Session

from backend.app.core.db_guard import validate_writable_database_target
from backend.app.domain.enums import QuestionStatus
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.competitive_models import Question
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.models.textbook_models import (
    CurriculumConcept,
    RegionProcessingStatus,
    TextbookPageRecord,
    TextbookRegionRecord,
    TextbookVolume,
)


class CurriculumPromotionService:
    """Idempotent promotion from staging DB to runtime DB."""

    _SAFE_LEARNING_CONTENT_STATUSES = frozenset({"EXTRACTED_NO_CORRUPTION_DETECTED", "HUMAN_REVIEWED"})

    @staticmethod
    def is_learning_content_approved(lc: LearningContent) -> bool:
        meta = dict(lc.content_metadata or {})
        rev = meta.get("academic_review")
        if isinstance(rev, dict):
            elig = dict(rev.get("purpose_eligibility") or {})
            return str(rev.get("status", "")).upper() == "HUMAN_APPROVED" and bool(elig.get("student_learning", False))
        v_status = str(meta.get("verification_status", "")).upper()
        return v_status == "HUMAN_REVIEWED"

    @classmethod
    def compute_chapter_readiness(
        cls,
        db: Session,
        chapter: Chapter,
        *,
        staged_content_count: int = 0,
    ) -> Dict[str, Any]:
        """Compute independent content-readiness flags and counts for a chapter."""
        t_ids = [t.id for t in db.query(Topic.id).filter(Topic.chapter_id == chapter.id).all()]
        concept_cnt = (
            db.query(CurriculumConcept).filter(CurriculumConcept.topic_id.in_(t_ids)).count()
            if t_ids
            else 0
        )

        lcs = db.query(LearningContent).filter(LearningContent.topic_id.in_(t_ids)).all() if t_ids else []
        approved_lc = 0
        review_pending_lc = 0
        restricted_lc = 0
        for lc in lcs:
            meta = dict(lc.content_metadata or {})
            rev = meta.get("academic_review")
            if cls.is_learning_content_approved(lc):
                approved_lc += 1
            elif isinstance(rev, dict) and str(rev.get("status", "")).upper() in ("REJECTED", "CORRECTION_REQUESTED"):
                restricted_lc += 1
            else:
                review_pending_lc += 1

        # Count quarantined/restricted textbook regions for this chapter's subject/pages if present
        quarantined_regions = 0
        if lcs:
            pages = [lc.source_page for lc in lcs if lc.source_page is not None]
            if pages:
                quarantined_regions = (
                    db.query(TextbookRegionRecord)
                    .join(TextbookPageRecord, TextbookPageRecord.id == TextbookRegionRecord.textbook_page_id)
                    .join(TextbookVolume, TextbookVolume.id == TextbookPageRecord.textbook_id)
                    .filter(
                        TextbookVolume.subject_id == chapter.subject_id,
                        TextbookPageRecord.pdf_page_number.in_(pages),
                        TextbookRegionRecord.processing_status.in_(
                            [RegionProcessingStatus.QUARANTINED, RegionProcessingStatus.FAILED]
                        ),
                    )
                    .count()
                )

        approved_mcq_cnt = (
            db.query(MCQQuestion)
            .filter(
                MCQQuestion.topic_id.in_(t_ids),
                MCQQuestion.status.in_([QuestionStatus.APPROVED, QuestionStatus.PUBLISHED]),
            )
            .count()
            if t_ids
            else 0
        )
        formal_mcq_cnt = (
            db.query(MCQQuestion)
            .filter(
                MCQQuestion.topic_id.in_(t_ids),
                MCQQuestion.status.in_([QuestionStatus.APPROVED, QuestionStatus.PUBLISHED]),
                MCQQuestion.formal_assessment_eligible == True,
                MCQQuestion.reviewer_id.isnot(None),
                MCQQuestion.language.isnot(None),
                MCQQuestion.language != "",
            )
            .count()
            if t_ids
            else 0
        )
        verified_pyq_cnt = (
            db.query(Question)
            .filter(
                Question.topic_id.in_(t_ids),
                Question.quarantine_status == "CLEAN",
                Question.eligibility_for_scoring == "ELIGIBLE_FOR_SCORING",
            )
            .count()
            if t_ids
            else 0
        )

        practice_total = approved_mcq_cnt + verified_pyq_cnt
        flags: List[str] = []
        if approved_lc > 0:
            flags.append("LEARNING_AVAILABLE")
        if practice_total > 0:
            flags.append("PRACTICE_AVAILABLE")
        if formal_mcq_cnt > 0:
            flags.append("ASSESSMENT_AVAILABLE")
        if staged_content_count > 0 and approved_lc == 0:
            flags.append("CONTENT_STAGED")
        if review_pending_lc > 0 or (staged_content_count > 0 and approved_lc == 0):
            flags.append("REVIEW_REQUIRED")
        if restricted_lc > 0 or quarantined_regions > 0:
            flags.append("PUBLICATION_RESTRICTED")
        if not flags:
            flags.append("STRUCTURE_ONLY")

        if "ASSESSMENT_AVAILABLE" in flags:
            primary_state = "ASSESSMENT_AVAILABLE"
        elif "PRACTICE_AVAILABLE" in flags and "LEARNING_AVAILABLE" in flags:
            primary_state = "LEARNING_AND_PRACTICE_AVAILABLE"
        elif "PRACTICE_AVAILABLE" in flags:
            primary_state = "PRACTICE_AVAILABLE"
        elif "LEARNING_AVAILABLE" in flags:
            primary_state = "LEARNING_AVAILABLE"
        elif "REVIEW_REQUIRED" in flags:
            primary_state = "REVIEW_REQUIRED"
        elif "CONTENT_STAGED" in flags:
            primary_state = "CONTENT_STAGED"
        else:
            primary_state = "STRUCTURE_ONLY"

        return {
            "topic_count": len(t_ids),
            "concept_count": concept_cnt,
            "approved_learning_content_count": approved_lc,
            "review_pending_content_count": review_pending_lc,
            "quarantined_content_count": quarantined_regions,
            "publication_restricted_count": restricted_lc,
            "staged_content_count": staged_content_count,
            "eligible_practice_count": practice_total,
            "formal_assessment_eligible_count": formal_mcq_cnt,
            "verified_pyq_count": verified_pyq_cnt,
            "readiness_flags": flags,
            "primary_readiness_state": primary_state,
        }

    @classmethod
    def activate_approved_content(
        cls,
        *,
        staging_db: Session,
        runtime_db: Session,
        runtime_db_url: str,
    ) -> Dict[str, Any]:
        """
        Idempotently activate ONLY genuinely HUMAN_APPROVED LearningContent (student_learning=True)
        from staging into runtime_db after verifying reviewer attribution, version/fingerprint,
        source provenance, scientific completeness, quarantine clearance, and content-use rights.
        Never promotes unapproved, quarantined, or student PII data.
        """
        validate_writable_database_target(runtime_db_url)
        stats = {
            "activated": 0,
            "already_present": 0,
            "skipped_unapproved": 0,
            "skipped_stale_fingerprint": 0,
            "skipped_missing_provenance": 0,
            "skipped_quarantined": 0,
            "skipped_restricted_rights": 0,
            "skipped_missing_topic": 0,
        }
        for st_lc in staging_db.query(LearningContent).all():
            if not cls.is_learning_content_approved(st_lc):
                stats["skipped_unapproved"] += 1
                continue

            meta = dict(st_lc.content_metadata or {})
            rev = dict(meta.get("academic_review") or {})
            if not rev.get("reviewer_id") or not rev.get("reviewed_at"):
                stats["skipped_unapproved"] += 1
                continue

            fp = hashlib.sha256((st_lc.content_text or "").encode("utf-8")).hexdigest()
            expected_fp = rev.get("content_fingerprint") or meta.get("content_fingerprint")
            if expected_fp and expected_fp != fp:
                stats["skipped_stale_fingerprint"] += 1
                continue

            if not (st_lc.source_document and st_lc.source_page is not None and len((st_lc.content_text or "").strip()) >= 20):
                stats["skipped_missing_provenance"] += 1
                continue

            from backend.app.domain.pyq_identity import is_rights_cleared

            # Fail closed: missing rights_status defaults to PENDING_LEGAL_REVIEW and never authorizes publication
            rights_status = str(meta.get("rights_status") or "PENDING_LEGAL_REVIEW").strip().upper()
            if not is_rights_cleared(rights_status):
                stats["skipped_restricted_rights"] += 1
                continue

            rt_topic = runtime_db.query(Topic).filter(Topic.id == st_lc.topic_id).first()
            if not rt_topic:
                stats["skipped_missing_topic"] += 1
                continue

            # Check quarantine clearance on staging textbook regions for this topic's subject/page
            ch = staging_db.query(Chapter).filter(Chapter.id == rt_topic.chapter_id).first()
            if ch and st_lc.source_page is not None:
                q_regs = (
                    staging_db.query(TextbookRegionRecord)
                    .join(TextbookPageRecord, TextbookPageRecord.id == TextbookRegionRecord.textbook_page_id)
                    .join(TextbookVolume, TextbookVolume.id == TextbookPageRecord.textbook_id)
                    .filter(
                        TextbookVolume.subject_id == ch.subject_id,
                        TextbookPageRecord.pdf_page_number == st_lc.source_page,
                        TextbookRegionRecord.processing_status.in_(
                            [RegionProcessingStatus.QUARANTINED, RegionProcessingStatus.FAILED]
                        ),
                    )
                    .count()
                )
                if q_regs > 0:
                    stats["skipped_quarantined"] += 1
                    continue

            existing = runtime_db.query(LearningContent).filter(LearningContent.id == st_lc.id).first()
            if existing:
                stats["already_present"] += 1
                continue

            meta["content_fingerprint"] = fp
            runtime_db.add(
                LearningContent(
                    id=st_lc.id,
                    topic_id=st_lc.topic_id,
                    content_type=st_lc.content_type,
                    title=st_lc.title,
                    content_text=st_lc.content_text,
                    source_document=st_lc.source_document,
                    source_page=st_lc.source_page,
                    source_reference=st_lc.source_reference,
                    chunk_identifier=st_lc.chunk_identifier,
                    content_metadata=meta,
                )
            )
            stats["activated"] += 1
        runtime_db.commit()
        return stats

    _CANONICAL_G10_SUBJECT_CODES = frozenset(
        {
            "10_black-buck_supplementry_reader",
            "commerce_and_economics",
            "computer_studies",
            "english_literature_and_language",
            "mathematics",
            "sanskrit",
            "science_and_technology",
            "SCI-10",
            "shrimad_bhagwat_gita",
        }
    )

    @classmethod
    def import_grade10_reference_from_historical(
        cls,
        *,
        historical_db_path: str,
        runtime_db: Session,
        runtime_db_url: str,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """
        Idempotently import ONLY canonical Grade 10 educational reference structures and
        review-pending candidates from a strictly read-only SQLite connection into runtime_db.
        Never reads or transfers users, students, credentials, events, or research records.
        """
        import sqlite3
        from pathlib import Path
        from backend.app.domain.enums import ContentType, OptionKey, QuestionDifficulty

        validate_writable_database_target(runtime_db_url)
        hist_file = Path(historical_db_path).resolve()
        if not hist_file.is_file():
            raise FileNotFoundError(f"Historical DB not found: {hist_file}")

        conn = sqlite3.connect(f"file:{hist_file.as_posix()}?mode=ro&uri=true", uri=True)
        counts = {
            "dry_run": dry_run,
            "standards_created": 0,
            "subjects_created": 0,
            "subjects_excluded_synthetic": 0,
            "chapters_created": 0,
            "topics_created": 0,
            "learning_contents_imported_pending": 0,
            "learning_contents_skipped_existing": 0,
            "mcq_candidates_imported_draft": 0,
            "mcq_candidates_skipped_existing": 0,
            "personal_records_transferred": 0,
        }
        try:
            std_row = conn.execute(
                "SELECT id, grade_number, name, description FROM standards WHERE grade_number=10 LIMIT 1"
            ).fetchone()
            if not std_row:
                return counts

            rt_std = runtime_db.query(Standard).filter(Standard.grade_number == 10).first()
            if not rt_std:
                rt_std = Standard(
                    id=std_row[0],
                    grade_number=10,
                    name=std_row[2],
                    description=std_row[3],
                    is_active=True,
                )
                runtime_db.add(rt_std)
                runtime_db.flush()
                counts["standards_created"] += 1

            subj_rows = conn.execute(
                "SELECT id, name, code, description FROM subjects WHERE standard_id=? ORDER BY name",
                (std_row[0],),
            ).fetchall()

            for s_id, s_name, s_code, s_desc in subj_rows:
                if s_code not in cls._CANONICAL_G10_SUBJECT_CODES:
                    counts["subjects_excluded_synthetic"] += 1
                    continue

                rt_subj = (
                    runtime_db.query(Subject)
                    .filter(Subject.standard_id == rt_std.id, Subject.code == s_code)
                    .first()
                )
                if not rt_subj:
                    rt_subj = Subject(
                        id=s_id,
                        standard_id=rt_std.id,
                        name=s_name,
                        code=s_code,
                        description=s_desc,
                        is_active=True,
                    )
                    runtime_db.add(rt_subj)
                    runtime_db.flush()
                    counts["subjects_created"] += 1

                ch_rows = conn.execute(
                    "SELECT id, chapter_number, title, description, source_reference FROM chapters WHERE subject_id=? ORDER BY chapter_number",
                    (s_id,),
                ).fetchall()
                for c_id, c_num, c_title, c_desc, c_src in ch_rows:
                    rt_ch = (
                        runtime_db.query(Chapter)
                        .filter(Chapter.subject_id == rt_subj.id, Chapter.chapter_number == c_num, Chapter.title == c_title)
                        .first()
                    )
                    if not rt_ch:
                        rt_ch = Chapter(
                            id=c_id,
                            subject_id=rt_subj.id,
                            chapter_number=c_num,
                            title=c_title,
                            description=c_desc,
                            source_reference=c_src,
                            is_active=True,
                        )
                        runtime_db.add(rt_ch)
                        runtime_db.flush()
                        counts["chapters_created"] += 1

                    top_rows = conn.execute(
                        "SELECT id, topic_order, title, learning_objectives FROM topics WHERE chapter_id=? ORDER BY topic_order",
                        (c_id,),
                    ).fetchall()
                    for t_id, t_order, t_title, t_obj in top_rows:
                        rt_top = (
                            runtime_db.query(Topic)
                            .filter(Topic.chapter_id == rt_ch.id, Topic.title == t_title)
                            .first()
                        )
                        if not rt_top:
                            rt_top = Topic(
                                id=t_id,
                                chapter_id=rt_ch.id,
                                topic_order=t_order,
                                title=t_title,
                                learning_objectives=t_obj,
                                is_active=True,
                            )
                            runtime_db.add(rt_top)
                            runtime_db.flush()
                            counts["topics_created"] += 1

                        lc_rows = conn.execute(
                            "SELECT id, content_type, title, content_text, source_document, source_page, source_reference, chunk_identifier FROM learning_contents WHERE topic_id=?",
                            (t_id,),
                        ).fetchall()
                        for _lc_id, lc_type, lc_title, lc_text, lc_doc, lc_page, lc_ref, lc_chunk in lc_rows:
                            fp = hashlib.sha256((lc_text or "").encode("utf-8")).hexdigest()
                            exists_lc = (
                                runtime_db.query(LearningContent)
                                .filter(
                                    LearningContent.topic_id == rt_top.id,
                                    LearningContent.title == lc_title,
                                )
                                .first()
                            )
                            if exists_lc:
                                counts["learning_contents_skipped_existing"] += 1
                                continue
                            ct_enum = ContentType(lc_type) if lc_type in {e.value for e in ContentType} else list(ContentType)[0]
                            runtime_db.add(
                                LearningContent(
                                    id=str(uuid.uuid4()),
                                    topic_id=rt_top.id,
                                    content_type=ct_enum,
                                    title=lc_title,
                                    content_text=lc_text,
                                    source_document=lc_doc,
                                    source_page=lc_page,
                                    source_reference=lc_ref,
                                    chunk_identifier=lc_chunk,
                                    content_metadata={
                                        "imported_from": "historical_g10_reference",
                                        "content_fingerprint": fp,
                                        "academic_review": {
                                            "status": "PENDING_ACADEMIC_REVIEW",
                                            "content_version": 1,
                                            "purpose_eligibility": {
                                                "student_learning": False,
                                                "operational_practice": False,
                                                "question_generation": False,
                                                "formal_research": False,
                                            },
                                        },
                                    },
                                )
                            )
                            counts["learning_contents_imported_pending"] += 1

                        mcq_rows = conn.execute(
                            "SELECT id, question_text, option_a, option_b, option_c, option_d, correct_option, explanation, difficulty, status FROM mcq_questions WHERE topic_id=?",
                            (t_id,),
                        ).fetchall()
                        for _m_id, q_txt, oa, ob, oc, od, corr, expl, diff, legacy_st in mcq_rows:
                            exists_m = (
                                runtime_db.query(MCQQuestion)
                                .filter(MCQQuestion.topic_id == rt_top.id, MCQQuestion.question_text == q_txt)
                                .first()
                            )
                            if exists_m:
                                counts["mcq_candidates_skipped_existing"] += 1
                                continue
                            runtime_db.add(
                                MCQQuestion(
                                    id=str(uuid.uuid4()),
                                    topic_id=rt_top.id,
                                    question_text=q_txt,
                                    option_a=oa,
                                    option_b=ob,
                                    option_c=oc,
                                    option_d=od,
                                    correct_option=OptionKey(corr) if corr in ("A", "B", "C", "D") else OptionKey.A,
                                    explanation=expl,
                                    difficulty=QuestionDifficulty(diff) if diff in {d.value for d in QuestionDifficulty} else QuestionDifficulty.MEDIUM,
                                    status=QuestionStatus.DRAFT,
                                    language=None,
                                    generation_version=f"g10-ref-import:legacy-{legacy_st}",
                                    formal_assessment_eligible=False,
                                    reviewer_id=None,
                                )
                            )
                            counts["mcq_candidates_imported_draft"] += 1

            if dry_run:
                runtime_db.rollback()
            else:
                runtime_db.commit()
            return counts
        except Exception:
            runtime_db.rollback()
            raise
        finally:
            conn.close()

    @classmethod
    def promote_from_staging(
        cls,
        staging_db: Session,
        runtime_db: Session,
        *,
        standard_grades: Tuple[int, ...] = (11, 12),
        promote_validated_learning_content: bool = False,
    ) -> Dict[str, Any]:
        counts = {
            "standards_created": 0,
            "subjects_created": 0,
            "textbooks_created": 0,
            "chapters_created": 0,
            "topics_created": 0,
            "concepts_created": 0,
            "learning_contents_created": 0,
            "unverified_learning_contents_skipped": 0,
        }

        st_stds = (
            staging_db.query(Standard)
            .filter(Standard.grade_number.in_(list(standard_grades)))
            .order_by(Standard.grade_number.asc())
            .all()
        )

        tb_id_map: Dict[str, str] = {}

        for st_std in st_stds:
            rt_std = runtime_db.query(Standard).filter(Standard.grade_number == st_std.grade_number).first()
            if not rt_std:
                rt_std = Standard(
                    id=st_std.id,
                    grade_number=st_std.grade_number,
                    name=st_std.name,
                    description=st_std.description,
                    is_active=True,
                )
                runtime_db.add(rt_std)
                runtime_db.flush()
                counts["standards_created"] += 1

            st_subjs = staging_db.query(Subject).filter(Subject.standard_id == st_std.id).all()
            for st_subj in st_subjs:
                rt_subj = (
                    runtime_db.query(Subject)
                    .filter(Subject.standard_id == rt_std.id, Subject.code == st_subj.code)
                    .first()
                )
                if not rt_subj:
                    rt_subj = Subject(
                        id=st_subj.id,
                        standard_id=rt_std.id,
                        name=st_subj.name,
                        code=st_subj.code,
                        description=st_subj.description,
                        is_active=True,
                    )
                    runtime_db.add(rt_subj)
                    runtime_db.flush()
                    counts["subjects_created"] += 1

                # Promote TextbookVolume metadata (never auto-marking PUBLISHED)
                st_tbs = staging_db.query(TextbookVolume).filter(TextbookVolume.subject_id == st_subj.id).all()
                for st_tb in st_tbs:
                    rt_tb = (
                        runtime_db.query(TextbookVolume)
                        .filter(TextbookVolume.document_sha256 == st_tb.document_sha256)
                        .first()
                    )
                    if not rt_tb:
                        rt_tb = TextbookVolume(
                            id=st_tb.id,
                            subject_id=rt_subj.id,
                            title=st_tb.title,
                            edition=st_tb.edition,
                            volume_part=st_tb.volume_part,
                            language=st_tb.language,
                            publisher=st_tb.publisher,
                            publication_year=st_tb.publication_year,
                            source_url=st_tb.source_url,
                            local_file_path=st_tb.local_file_path,
                            document_sha256=st_tb.document_sha256,
                            page_count=st_tb.page_count,
                            publication_stage=st_tb.publication_stage if st_tb.publication_stage != "PUBLISHED" else "STAGED_FOR_REVIEW",
                            is_active=True,
                        )
                        runtime_db.add(rt_tb)
                        runtime_db.flush()
                        counts["textbooks_created"] += 1
                    tb_id_map[st_tb.id] = rt_tb.id

                # Promote Chapters, Topics & Concept navigation metadata
                st_chs = (
                    staging_db.query(Chapter)
                    .filter(Chapter.subject_id == st_subj.id)
                    .order_by(Chapter.chapter_number.asc())
                    .all()
                )
                for st_ch in st_chs:
                    rt_ch = (
                        runtime_db.query(Chapter)
                        .filter(Chapter.subject_id == rt_subj.id, Chapter.chapter_number == st_ch.chapter_number)
                        .first()
                    )
                    if not rt_ch:
                        rt_ch = Chapter(
                            id=st_ch.id,
                            subject_id=rt_subj.id,
                            chapter_number=st_ch.chapter_number,
                            title=st_ch.title,
                            description=st_ch.description,
                            source_reference=st_ch.source_reference,
                            is_active=True,
                        )
                        runtime_db.add(rt_ch)
                        runtime_db.flush()
                        counts["chapters_created"] += 1

                    st_tops = (
                        staging_db.query(Topic)
                        .filter(Topic.chapter_id == st_ch.id)
                        .order_by(Topic.topic_order.asc())
                        .all()
                    )
                    for st_top in st_tops:
                        rt_top = (
                            runtime_db.query(Topic)
                            .filter(Topic.chapter_id == rt_ch.id, Topic.topic_order == st_top.topic_order)
                            .first()
                        )
                        if not rt_top:
                            rt_top = Topic(
                                id=st_top.id,
                                chapter_id=rt_ch.id,
                                topic_order=st_top.topic_order,
                                title=st_top.title,
                                description=st_top.description,
                                learning_objectives=st_top.learning_objectives,
                                is_active=True,
                            )
                            runtime_db.add(rt_top)
                            runtime_db.flush()
                            counts["topics_created"] += 1

                        st_concepts = (
                            staging_db.query(CurriculumConcept)
                            .filter(CurriculumConcept.topic_id == st_top.id)
                            .all()
                        )
                        for st_c in st_concepts:
                            rt_c = (
                                runtime_db.query(CurriculumConcept)
                                .filter(CurriculumConcept.topic_id == rt_top.id, CurriculumConcept.title == st_c.title)
                                .first()
                            )
                            if not rt_c:
                                runtime_db.add(
                                    CurriculumConcept(
                                        id=st_c.id,
                                        topic_id=rt_top.id,
                                        textbook_id=tb_id_map.get(st_c.textbook_id) if st_c.textbook_id else None,
                                        concept_code=st_c.concept_code,
                                        title=st_c.title,
                                        learning_objective=st_c.learning_objective,
                                        page_reference=st_c.page_reference,
                                        verification_status="STRUCTURE_ONLY_UNREVIEWED",
                                        source_provenance_json=st_c.source_provenance_json,
                                    )
                                )
                                counts["concepts_created"] += 1

                        # Strictly gate scientific learning content
                        st_lcs = staging_db.query(LearningContent).filter(LearningContent.topic_id == st_top.id).all()
                        for st_lc in st_lcs:
                            v_status = (st_lc.content_metadata or {}).get("verification_status", "")
                            if not promote_validated_learning_content or v_status not in cls._SAFE_LEARNING_CONTENT_STATUSES:
                                counts["unverified_learning_contents_skipped"] += 1
                                continue
                            exists_lc = (
                                runtime_db.query(LearningContent)
                                .filter(
                                    LearningContent.topic_id == rt_top.id,
                                    LearningContent.source_page == st_lc.source_page,
                                )
                                .first()
                            )
                            if not exists_lc:
                                runtime_db.add(
                                    LearningContent(
                                        id=str(uuid.uuid4()),
                                        topic_id=rt_top.id,
                                        content_type=st_lc.content_type,
                                        title=st_lc.title,
                                        content_text=st_lc.content_text,
                                        source_document=st_lc.source_document,
                                        source_page=st_lc.source_page,
                                        source_reference=st_lc.source_reference,
                                        chunk_identifier=st_lc.chunk_identifier,
                                        content_metadata=st_lc.content_metadata,
                                    )
                                )
                                counts["learning_contents_created"] += 1

        runtime_db.commit()
        return counts
