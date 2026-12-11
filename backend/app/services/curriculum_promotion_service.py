"""
Controlled, Idempotent Curriculum Promotion Service (Sprint 1 — Batch 1).

Promotes validated Standard 11-12 curriculum structure metadata from an isolated
staging database into the active runtime database while keeping unverified
scientific content, quarantined regions, and student PII strictly isolated.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple
import uuid

from sqlalchemy.orm import Session

from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.models.textbook_models import CurriculumConcept, TextbookVolume


class CurriculumPromotionService:
    """Idempotent promotion from staging DB to runtime DB."""

    _SAFE_LEARNING_CONTENT_STATUSES = frozenset({"EXTRACTED_NO_CORRUPTION_DETECTED", "HUMAN_REVIEWED"})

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
