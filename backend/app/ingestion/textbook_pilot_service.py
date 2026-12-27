"""
Resumable, Idempotent Textbook Ingestion Service (Phase CE.2).

Processes a textbook PDF page-by-page into an isolated SQLAlchemy session,
reconciling TOC chapters, section topics, page-level verification status,
and concept provenance without duplicating records on re-runs.
"""

from __future__ import annotations

from collections import Counter
import hashlib
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import uuid

from backend.app.core.optional_deps import require_pymupdf
import pypdfium2  # noqa: F401
from sqlalchemy.orm import Session

from backend.app.domain.enums import ContentType
from backend.app.ingestion.cleaner import DeterministicCleaner
from backend.app.ingestion.content_eligibility import TextbookLifecycleStage
from backend.app.ingestion.math.quality_gate import MathQualityGate
from backend.app.ingestion.pdf_extractor import PDFExtractor
from backend.app.ingestion.schemas import CleanedPage, PageQualityStatus
from backend.app.ingestion.structure import StructureParser
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.models.textbook_models import CurriculumConcept, TextbookPageRecord, TextbookVolume


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class TextbookPilotIngestor:
    """Idempotent page-level & concept-level textbook ingestor."""

    _FIG_RE = re.compile(r"\bFig\.?\s*\d+\.\d+", re.IGNORECASE)
    _TABLE_RE = re.compile(r"\bTable\s+\d+\.\d+", re.IGNORECASE)
    _EXAMPLE_RE = re.compile(r"\bExample\s+\d+\.\d+", re.IGNORECASE)
    _EXERCISE_ITEM_RE = re.compile(r"^\d+\.\d+\s+", re.MULTILINE)

    @classmethod
    def ingest_pdf(
        cls,
        db: Session,
        *,
        pdf_path: Path,
        standard_grade: int,
        subject_name: str,
        subject_code: str,
        title: str,
        edition: str,
        volume_part: str,
        language: str = "en",
        publisher: str = "NCERT/GSEB",
        publication_year: Optional[int] = None,
        source_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        doc_sha = _sha256_file(pdf_path)

        std = db.query(Standard).filter(Standard.grade_number == standard_grade).first()
        if not std:
            std = Standard(id=str(uuid.uuid4()), grade_number=standard_grade, name=f"Standard {standard_grade}")
            db.add(std)
            db.flush()

        subj = (
            db.query(Subject)
            .filter(Subject.standard_id == std.id, Subject.code == subject_code)
            .first()
        )
        if not subj:
            subj = Subject(
                id=str(uuid.uuid4()),
                standard_id=std.id,
                name=subject_name,
                code=subject_code,
            )
            db.add(subj)
            db.flush()

        pages = PDFExtractor.extract_pages(pdf_path, f"doc_{doc_sha[:12]}")
        cleaner = DeterministicCleaner()
        cleaned_pages: List[CleanedPage] = [cleaner.clean_page(p) for p in pages]
        chapters_cand = StructureParser().parse_structure(cleaned_pages)

        tb = db.query(TextbookVolume).filter(TextbookVolume.document_sha256 == doc_sha).first()
        if not tb:
            tb = TextbookVolume(
                id=str(uuid.uuid4()),
                subject_id=subj.id,
                title=title,
                edition=edition,
                volume_part=volume_part,
                language=language,
                publisher=publisher,
                publication_year=publication_year,
                source_url=source_url,
                local_file_path=str(pdf_path).replace("\\", "/"),
                document_sha256=doc_sha,
                page_count=len(pages),
            )
            db.add(tb)
            db.flush()

        # Reconcile Chapters & Topics idempotently
        chapter_by_num: Dict[int, Chapter] = {}
        topic_by_key: Dict[tuple[int, int], Topic] = {}
        page_to_chapter: Dict[int, Chapter] = {}
        page_to_topic: Dict[int, Topic] = {}

        for ch_cand in chapters_cand:
            target_ch_num = ch_cand.chapter_number
            ch = (
                db.query(Chapter)
                .filter(Chapter.subject_id == subj.id, Chapter.chapter_number == target_ch_num)
                .first()
            )
            if ch and ch.source_reference and title not in ch.source_reference:
                max_ch = (
                    db.query(Chapter.chapter_number)
                    .filter(Chapter.subject_id == subj.id)
                    .order_by(Chapter.chapter_number.desc())
                    .first()
                )
                target_ch_num = (max_ch[0] if max_ch else 0) + 1
                ch = None
            if not ch:
                ch = Chapter(
                    id=str(uuid.uuid4()),
                    subject_id=subj.id,
                    chapter_number=target_ch_num,
                    title=ch_cand.chapter_title,
                    source_reference=f"{title} | Ch {ch_cand.chapter_number}: {ch_cand.source_reference or ch_cand.chapter_title}",
                )
                db.add(ch)
                db.flush()
            chapter_by_num[ch_cand.chapter_number] = ch
            for pnum in range(ch_cand.start_pdf_page, ch_cand.end_pdf_page + 1):
                page_to_chapter[pnum] = ch

            for t_cand in ch_cand.topics:
                t = (
                    db.query(Topic)
                    .filter(Topic.chapter_id == ch.id, Topic.topic_order == t_cand.topic_order)
                    .first()
                )
                if not t:
                    t = Topic(
                        id=str(uuid.uuid4()),
                        chapter_id=ch.id,
                        topic_order=t_cand.topic_order,
                        title=t_cand.topic_title,
                        learning_objectives=f"Master {t_cand.topic_title} from {title} ({edition}).",
                    )
                    db.add(t)
                    db.flush()
                topic_by_key[(ch_cand.chapter_number, t_cand.topic_order)] = t
                for pnum in range(t_cand.start_pdf_page, t_cand.end_pdf_page + 1):
                    page_to_topic[pnum] = t

        gate = MathQualityGate()
        existing_pages = {
            r.pdf_page_number: r
            for r in db.query(TextbookPageRecord).filter(TextbookPageRecord.textbook_id == tb.id).all()
        }

        status_counts: Counter[str] = Counter()
        class_counts: Counter[str] = Counter()
        totals = Counter()
        topic_has_corrupted_math: Counter[str] = Counter()
        topic_pages: Dict[str, List[int]] = {}
        topic_figs: Dict[str, List[str]] = {}

        pymupdf = require_pymupdf()
        doc_fitz = pymupdf.open(str(pdf_path))
        for raw_p, clean_p in zip(pages, cleaned_pages, strict=True):
            pnum = raw_p.pdf_page_number
            ch = page_to_chapter.get(pnum)
            tp = page_to_topic.get(pnum)
            txt = clean_p.cleaned_text or ""

            math_res = gate.analyze(txt)
            figs = cls._FIG_RE.findall(txt)
            tables = cls._TABLE_RE.findall(txt)
            examples = cls._EXAMPLE_RE.findall(txt)
            in_ex = bool(re.search(r"\bEXERCISES\b", txt, re.IGNORECASE))
            ex_items = cls._EXERCISE_ITEM_RE.findall(txt) if in_ex else []

            if raw_p.quality_status == PageQualityStatus.NEEDS_OCR or len(txt.strip()) < 10:
                fitz_p = doc_fitz[pnum - 1]
                has_imgs = len(fitz_p.get_images(full=False)) > 0
                has_vector_content = has_imgs or len(fitz_p.get_drawings()) > 5
                if raw_p.quality_status == PageQualityStatus.NEEDS_OCR or has_vector_content:
                    p_class = "SCANNED_IMAGE"
                    v_status = "NEEDS_OCR"
                else:
                    p_class = "BLANK"
                    v_status = "BLANK"
            elif figs or tables:
                p_class = "MIXED_LAYOUT"
                v_status = "NEEDS_MATH_REVIEW" if math_res["has_corruption"] else "EXTRACTED_NO_CORRUPTION_DETECTED"
            else:
                p_class = "MACHINE_READABLE"
                v_status = "NEEDS_MATH_REVIEW" if math_res["has_corruption"] else "EXTRACTED_NO_CORRUPTION_DETECTED"

            status_counts[v_status] += 1
            class_counts[p_class] += 1
            totals["figures"] += len(figs)
            totals["tables"] += len(tables)
            totals["examples"] += len(examples)
            totals["exercises"] += len(ex_items)

            if tp:
                topic_pages.setdefault(tp.id, []).append(pnum)
                if figs:
                    topic_figs.setdefault(tp.id, []).extend(figs)
                if math_res["has_corruption"]:
                    topic_has_corrupted_math[tp.id] += 1

            c_sha = hashlib.sha256(txt.encode("utf-8")).hexdigest()
            if pnum not in existing_pages:
                rec = TextbookPageRecord(
                    id=str(uuid.uuid4()),
                    textbook_id=tb.id,
                    chapter_id=ch.id if ch else None,
                    topic_id=tp.id if tp else None,
                    pdf_page_number=pnum,
                    printed_page_number=clean_p.printed_page_number,
                    page_classification=p_class,
                    extraction_method="pypdf",
                    verification_status=v_status,
                    raw_text=raw_p.raw_text,
                    cleaned_text=txt,
                    has_math_regions=bool(math_res["is_math_heavy"]),
                    has_diagrams=bool(figs),
                    has_tables=bool(tables),
                    figure_count=len(figs),
                    table_count=len(tables),
                    example_count=len(examples),
                    exercise_count=len(ex_items),
                    content_sha256=c_sha,
                )
                db.add(rec)

                if tp and txt.strip() and v_status != "BLANK":
                    existing_lc = (
                        db.query(LearningContent)
                        .filter(
                            LearningContent.topic_id == tp.id,
                            LearningContent.source_page == pnum,
                        )
                        .first()
                    )
                    if not existing_lc:
                        db.add(
                            LearningContent(
                                id=str(uuid.uuid4()),
                                topic_id=tp.id,
                                title=f"{tp.title} (p. {pnum})",
                                content_type=ContentType.TEXT,
                                content_text=txt,
                                source_document=pdf_path.name,
                                source_page=pnum,
                                chunk_identifier=f"doc_{doc_sha[:12]}_p{pnum}",
                                content_metadata={
                                    "textbook_id": tb.id,
                                    "edition": edition,
                                    "verification_status": v_status,
                                    "has_math_regions": bool(math_res["is_math_heavy"]),
                                },
                            )
                        )

        doc_fitz.close()
        db.flush()
        tb.publication_stage = (
            TextbookLifecycleStage.QUALITY_ASSESSED.value
            if status_counts.get("NEEDS_MATH_REVIEW", 0) + status_counts.get("NEEDS_OCR", 0) > 0
            else TextbookLifecycleStage.STAGED_FOR_REVIEW.value
        )

        # Idempotent CurriculumConcept creation per Topic
        concepts_created = 0
        seen_concept_keys = set()
        for (_, _), tp in topic_by_key.items():
            ckey = (tp.id, tp.title)
            if ckey in seen_concept_keys:
                continue
            seen_concept_keys.add(ckey)
            existing_c = (
                db.query(CurriculumConcept)
                .filter(CurriculumConcept.topic_id == tp.id, CurriculumConcept.title == tp.title)
                .first()
            )
            if not existing_c:
                p_list = topic_pages.get(tp.id, [])
                p_ref = f"pdf p.{min(p_list)}-{max(p_list)}" if p_list else None
                c_status = "NEEDS_REVIEW" if topic_has_corrupted_math[tp.id] > 0 else "AUTOMATICALLY_VALIDATED"
                db.add(
                    CurriculumConcept(
                        id=str(uuid.uuid4()),
                        topic_id=tp.id,
                        textbook_id=tb.id,
                        concept_code=tp.title.split()[0] if tp.title else None,
                        title=tp.title,
                        learning_objective=tp.learning_objectives,
                        page_reference=p_ref,
                        diagram_references_json=sorted(set(topic_figs.get(tp.id, []))),
                        verification_status=c_status,
                        source_provenance_json={"textbook_sha256": doc_sha, "edition": edition},
                    )
                )
                concepts_created += 1

        db.commit()
        return {
            "textbook_id": tb.id,
            "publication_stage": tb.publication_stage,
            "document_sha256": doc_sha,
            "total_pages_processed": len(pages),
            "chapters_reconciled": len(chapter_by_num),
            "topics_reconciled": len(topic_by_key),
            "concepts_created": concepts_created,
            "verification_status_counts": dict(status_counts),
            "page_classification_counts": dict(class_counts),
            "element_counts": dict(totals),
            "chapters": [
                {
                    "chapter_number": c.chapter_number,
                    "title": c.chapter_title,
                    "start_pdf_page": c.start_pdf_page,
                    "end_pdf_page": c.end_pdf_page,
                    "topic_count": len(c.topics),
                }
                for c in chapters_cand
            ],
        }
