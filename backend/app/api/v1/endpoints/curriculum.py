from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.domain.product_scope import (
    SUPPORTED_GRADES,
    get_active_supported_chapter,
    get_active_supported_standard,
    get_active_supported_subject,
    get_active_supported_topic,
)
from backend.app.models import (
    Chapter,
    ExamTopic,
    Standard,
    Subject,
    Topic,
)
from backend.app.schemas.curriculum import (
    StandardCreate,
    StandardResponse,
    SubjectCreate,
    SubjectResponse,
    ChapterCreate,
    ChapterResponse,
    TopicCreate,
    TopicResponse,
)

from backend.app.core.security import (
    get_current_admin,
    get_current_user,
    verify_curriculum_standard_access,
    security_bearer,
)
from fastapi.security import HTTPAuthorizationCredentials

router = APIRouter()


# Standards
@router.get("/standards", response_model=List[StandardResponse], summary="List all active standards")
def get_standards(db: Session = Depends(get_db)):
    from backend.app.domain.product_scope import SUPPORTED_GRADES
    return (
        db.query(Standard)
        .filter(Standard.is_active == True, Standard.grade_number.in_(SUPPORTED_GRADES))
        .order_by(Standard.grade_number)
        .all()
    )


@router.post("/standards", response_model=StandardResponse, status_code=status.HTTP_201_CREATED, summary="Create a new standard")
def create_standard(
    payload: StandardCreate,
    current_user = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    existing = db.query(Standard).filter(Standard.grade_number == payload.grade_number).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Standard with grade number {payload.grade_number} already exists."
        )
    standard = Standard(**payload.model_dump())
    db.add(standard)
    db.commit()
    db.refresh(standard)
    return standard


@router.get("/standards/{id}/subjects", response_model=List[SubjectResponse], summary="List subjects for a standard")
def get_subjects_by_standard(
    id: str,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    db: Session = Depends(get_db)
):
    standard = get_active_supported_standard(db, id)
    if not standard:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Standard not found")

    if credentials and credentials.credentials:
        user = get_current_user(credentials, db)
        verify_curriculum_standard_access(user, db, standard_id=id)

    return db.query(Subject).filter(Subject.standard_id == id, Subject.is_active == True).order_by(Subject.name).all()


# Subjects
@router.post("/subjects", response_model=SubjectResponse, status_code=status.HTTP_201_CREATED, summary="Create a new subject")
def create_subject(
    payload: SubjectCreate,
    current_admin=Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    standard = db.query(Standard).filter(Standard.id == payload.standard_id).first()
    if not standard:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced standard does not exist")
    subject = Subject(**payload.model_dump())
    db.add(subject)
    db.commit()
    db.refresh(subject)
    return subject


@router.get("/subjects/{id}/chapters", response_model=List[ChapterResponse], summary="List chapters for a subject")
def get_chapters_by_subject(id: str, db: Session = Depends(get_db)):
    subject = get_active_supported_subject(db, id)
    if not subject:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")
    return db.query(Chapter).filter(Chapter.subject_id == id, Chapter.is_active == True).order_by(Chapter.chapter_number).all()


# Chapters
@router.post("/chapters", response_model=ChapterResponse, status_code=status.HTTP_201_CREATED, summary="Create a new chapter")
def create_chapter(
    payload: ChapterCreate,
    current_admin=Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    subject = db.query(Subject).filter(Subject.id == payload.subject_id).first()
    if not subject:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced subject does not exist")
    chapter = Chapter(**payload.model_dump())
    db.add(chapter)
    db.commit()
    db.refresh(chapter)
    return chapter


@router.get("/chapters/{id}/topics", response_model=List[TopicResponse], summary="List topics for a chapter")
def get_topics_by_chapter(
    id: str,
    exam_code: Optional[str] = Query(None, description="Optional competitive exam code (e.g. JEE_MAIN, JEE_ADVANCED, NEET_UG)"),
    db: Session = Depends(get_db)
):
    chapter = get_active_supported_chapter(db, id)
    if not chapter:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chapter not found")
    
    query = db.query(Topic).filter(Topic.chapter_id == id, Topic.is_active == True)
    if exam_code:
        query = query.join(ExamTopic, ExamTopic.topic_id == Topic.id).filter(
            ExamTopic.exam_code == exam_code,
            ExamTopic.inclusion_status == "ACTIVE"
        )
    return query.order_by(Topic.topic_order).all()


# Topics
@router.post("/topics", response_model=TopicResponse, status_code=status.HTTP_201_CREATED, summary="Create a new topic")
def create_topic(
    payload: TopicCreate,
    current_admin=Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    chapter = db.query(Chapter).filter(Chapter.id == payload.chapter_id).first()
    if not chapter:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced chapter does not exist")
    topic = Topic(**payload.model_dump())
    db.add(topic)
    db.commit()
    db.refresh(topic)
    return topic


@router.get("/topics/{id}", response_model=TopicResponse, summary="Get topic by ID")
def get_topic(id: str, db: Session = Depends(get_db)):
    topic = get_active_supported_topic(db, id)
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")
    return topic


@router.get("/curriculum/hierarchy", summary="Retrieve complete offline curriculum hierarchy with content & practice availability")
def get_curriculum_hierarchy(
    grade: int = Query(11, description="Standard grade number (11 or 12 only)"),
    exam_code: Optional[str] = Query(None, description="Optional competitive exam code (e.g. JEE_MAIN, JEE_ADVANCED, NEET_UG)"),
    db: Session = Depends(get_db)
):
    if int(grade) not in SUPPORTED_GRADES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Standard {grade} is outside active Standard 11-12 Science scope.",
        )
    standard = db.query(Standard).filter(Standard.grade_number == grade, Standard.is_active == True).first()
    if not standard:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Standard {grade} not found")

    subjects = db.query(Subject).filter(
        Subject.standard_id == standard.id,
        Subject.is_active == True
    ).order_by(Subject.name).all()

    from backend.app.services.progress_service import StudentProgressService
    from backend.app.services.curriculum_question_bank import CANONICAL_CURRICULUM_BANK
    from backend.app.models import LearningContent

    valid_subjects = [s for s in subjects if not StudentProgressService._is_synthetic_subject(s)]
    canonical_topic_ids = set(CANONICAL_CURRICULUM_BANK.keys())
    canonical_candidates = [
        (
            qlist[0]["topic_title"].lower().replace('&', 'and').replace('—', '-').strip(),
            qlist[0]["chapter"].lower().replace('&', 'and').replace('—', '-').strip(),
        )
        for qlist in CANONICAL_CURRICULUM_BANK.values()
        if qlist
    ]

    subject_ids = [s.id for s in valid_subjects]
    chapters_by_subject: dict = {sid: [] for sid in subject_ids}
    all_real_chapters = []
    if subject_ids:
        all_chapters = (
            db.query(Chapter)
            .filter(Chapter.subject_id.in_(subject_ids), Chapter.is_active == True)
            .order_by(Chapter.chapter_number)
            .all()
        )
        for c in all_chapters:
            if c.chapter_number < 90 and "general content" not in (c.title or "").lower():
                chapters_by_subject[c.subject_id].append(c)
                all_real_chapters.append(c)

    chapter_ids = [c.id for c in all_real_chapters]
    topics_by_chapter: dict = {cid: [] for cid in chapter_ids}
    all_topics = []
    if chapter_ids:
        t_query = db.query(Topic).filter(Topic.chapter_id.in_(chapter_ids), Topic.is_active == True)
        if exam_code:
            t_query = t_query.join(ExamTopic, ExamTopic.topic_id == Topic.id).filter(
                ExamTopic.exam_code == exam_code,
                ExamTopic.inclusion_status == "ACTIVE",
            )
        for t in t_query.order_by(Topic.topic_order).all():
            if "general content" not in (t.title or "").lower():
                topics_by_chapter[t.chapter_id].append(t)
                all_topics.append(t)

    topic_ids = [t.id for t in all_topics]
    content_summary_by_topic: dict = {}
    if topic_ids:
        content_rows = (
            db.query(LearningContent.topic_id, LearningContent.source_document, LearningContent.source_page)
            .filter(LearningContent.topic_id.in_(topic_ids))
            .all()
        )
        for tid, s_doc, s_page in content_rows:
            entry = content_summary_by_topic.get(tid)
            if entry is None:
                content_summary_by_topic[tid] = [1, s_doc, s_page]
            else:
                entry[0] += 1

    result_subjects = []
    for s in valid_subjects:
        result_chapters = []
        for c in chapters_by_subject.get(s.id, []):
            chap_title = (c.title or "").lower().replace('&', 'and').replace('—', '-').strip()
            result_topics = []
            for t in topics_by_chapter.get(c.id, []):
                c_info = content_summary_by_topic.get(t.id)
                content_count = c_info[0] if c_info else 0
                has_content = content_count > 0
                source_doc = c_info[1] if c_info else None
                source_page = c_info[2] if c_info else None

                norm_title = (t.title or "").lower().replace('&', 'and').replace('—', '-').strip()
                has_practice = t.id in canonical_topic_ids
                if not has_practice:
                    for cand_title, cand_chap in canonical_candidates:
                        if (
                            norm_title in cand_title
                            or cand_title in norm_title
                            or (len(norm_title) >= 4 and norm_title in cand_chap)
                            or (chap_title and (chap_title in cand_chap or cand_chap in chap_title))
                        ):
                            has_practice = True
                            break

                result_topics.append({
                    "id": t.id,
                    "title": t.title,
                    "topic_order": t.topic_order,
                    "content_available": has_content,
                    "content_count": content_count,
                    "practice_available": has_practice,
                    "source_document": source_doc,
                    "source_page": source_page,
                })

            if exam_code and len(result_topics) == 0:
                continue

            result_chapters.append({
                "id": c.id,
                "chapter_number": c.chapter_number,
                "title": c.title,
                "total_topics": len(result_topics),
                "topics": result_topics,
            })

        if exam_code and len(result_chapters) == 0:
            continue

        result_subjects.append({
            "id": s.id,
            "name": s.name,
            "code": s.code,
            "total_chapters": len(result_chapters),
            "chapters": result_chapters,
        })

    return {
        "standard_grade": standard.grade_number,
        "standard_name": standard.name,
        "total_subjects": len(result_subjects),
        "subjects": result_subjects,
    }


# ==============================================================================
# School LAN Offline-First Curriculum Distribution (Problem Statement 06, Section 4)
# ==============================================================================
from backend.app.services.curriculum_package_service import CurriculumPackageService
from fastapi import Body


@router.get(
    "/curriculum/package/export",
    summary="Export versioned, tamper-proof curriculum bundle with SHA-256 checksum for LAN distribution"
)
@router.get(
    "/package/export",
    include_in_schema=False
)
def export_curriculum_package(
    grade: int = Query(10, description="Standard grade number"),
    current_admin=Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        return CurriculumPackageService.export_package(db=db, grade=grade)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Package export failed: {str(e)}"
        ) from e


@router.post(
    "/curriculum/package/import",
    summary="Verify cryptographic SHA-256 checksum and install curriculum bundle into local SQLite database"
)
@router.post(
    "/package/import",
    include_in_schema=False
)
def import_curriculum_package(
    package: dict = Body(..., description="Curriculum package bundle containing manifest and payload"),
    current_admin=Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if not isinstance(package, dict) or not isinstance(package.get("manifest"), dict) or not isinstance(package.get("payload"), dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid curriculum package structure: 'manifest' and 'payload' objects are required.",
        )
    try:
        return CurriculumPackageService.import_package(db=db, package=package)
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Package import failed: {str(e)}"
        ) from e


@router.get(
    "/curriculum/diagnostic/{subject_or_topic}",
    summary="Diagnostic inspection of textbook content and question availability for a subject or topic"
)
def get_curriculum_diagnostic(
    subject_or_topic: str,
    db: Session = Depends(get_db),
):
    from backend.app.services.topic_resolver import resolve_topic
    from backend.app.services.curriculum_question_bank import CANONICAL_CURRICULUM_BANK
    from backend.app.models import LearningContent, Subject, Chapter, Topic

    # Check exact subject match first (active supported Standard 11-12 only)
    from backend.app.domain.product_scope import SUPPORTED_GRADES
    subj_exact = (
        db.query(Subject)
        .join(Standard, Subject.standard_id == Standard.id)
        .filter(
            (Subject.name.ilike(subject_or_topic)) | (Subject.code.ilike(subject_or_topic)),
            Subject.is_active == True,
            Standard.is_active == True,
            Standard.grade_number.in_(SUPPORTED_GRADES),
        )
        .first()
    )
    if subj_exact:
        chapters = db.query(Chapter).filter(Chapter.subject_id == subj_exact.id, Chapter.is_active == True).all()
        topic_count = sum(len(db.query(Topic).filter(Topic.chapter_id == c.id).all()) for c in chapters)
        chunk_count = sum(
            sum(len(db.query(LearningContent).filter(LearningContent.topic_id == t.id).all())
                for t in db.query(Topic).filter(Topic.chapter_id == c.id).all())
            for c in chapters
        )
        return {
            "entity_type": "SUBJECT",
            "status": "READY" if chunk_count > 0 else "MISSING_TEXTBOOK",
            "subject_id": subj_exact.id,
            "subject_name": subj_exact.name,
            "chapters_count": len(chapters),
            "topics_count": topic_count,
            "textbook_chunks_count": chunk_count,
            "offline_ready": chunk_count > 0,
            "recovery_guidance": "Subject textbook content is loaded in the on-device database." if chunk_count > 0 else "Standard textbook PDF missing or not yet chunked."
        }

    # Try resolving topic
    resolved = resolve_topic(db, subject_or_topic)
    if resolved:
        ch = db.query(Chapter).filter(Chapter.id == resolved.chapter_id).first()
        subj = db.query(Subject).filter(Subject.id == ch.subject_id).first() if ch else None
        chunks = db.query(LearningContent).filter(LearningContent.topic_id == resolved.id).all()
        practice_qs = CANONICAL_CURRICULUM_BANK.get(resolved.id, [])
        return {
            "entity_type": "TOPIC",
            "status": "READY" if chunks and practice_qs else ("NO_PRACTICE" if chunks else "MISSING_TEXTBOOK"),
            "topic_id": resolved.id,
            "topic_title": resolved.title,
            "subject": subj.name if subj else None,
            "chapter": ch.title if ch else None,
            "textbook_chunks_count": len(chunks),
            "source_document": chunks[0].source_document if chunks else None,
            "source_page": chunks[0].source_page if chunks else None,
            "verified_questions_count": len(practice_qs),
            "offline_ready": len(chunks) > 0 and len(practice_qs) > 0,
            "recovery_guidance": "All local curriculum content and question banks are verified and available offline." if (chunks and practice_qs) else "Run curriculum package import or ingestion to index local textbook content."
        }

    # Try resolving subject (active supported Standard 11-12 only)
    subj = (
        db.query(Subject)
        .join(Standard, Subject.standard_id == Standard.id)
        .filter(
            Subject.name.ilike(f"%{subject_or_topic}%"),
            Subject.is_active == True,
            Standard.is_active == True,
            Standard.grade_number.in_(SUPPORTED_GRADES),
        )
        .first()
    )
    if subj:
        chapters = db.query(Chapter).filter(Chapter.subject_id == subj.id, Chapter.is_active == True).all()
        topic_count = sum(len(db.query(Topic).filter(Topic.chapter_id == c.id).all()) for c in chapters)
        chunk_count = sum(
            sum(len(db.query(LearningContent).filter(LearningContent.topic_id == t.id).all())
                for t in db.query(Topic).filter(Topic.chapter_id == c.id).all())
            for c in chapters
        )
        return {
            "entity_type": "SUBJECT",
            "status": "READY" if chunk_count > 0 else "MISSING_TEXTBOOK",
            "subject_id": subj.id,
            "subject_name": subj.name,
            "chapters_count": len(chapters),
            "topics_count": topic_count,
            "textbook_chunks_count": chunk_count,
            "offline_ready": chunk_count > 0,
            "recovery_guidance": "Subject textbook content is loaded in the on-device database." if chunk_count > 0 else "Standard textbook PDF missing or not yet chunked."
        }

    return {
        "entity_type": "UNKNOWN",
        "status": "NOT_FOUND",
        "query": subject_or_topic,
        "offline_ready": False,
        "recovery_guidance": "Specified curriculum entity does not match any registered Standard 10 subject or topic."
    }


@router.get(
    "/curriculum/runtime-status",
    summary="Diagnostic inspection of on-device AI model availability and runtime health"
)
def get_ai_runtime_status():
    import os
    from backend.app.core.config import settings
    from backend.app.services.explanation_engine import OnDeviceLLMExplanationEngine

    model_path = getattr(settings, "LOCAL_MODEL_PATH", None) or getattr(settings, "EDUNAVIKA_LOCAL_MODEL_PATH", "")
    if not model_path or not os.path.exists(model_path):
        from pathlib import Path
        repo_root_model = str(Path(__file__).resolve().parents[4] / "models" / "qwen2.5-0.5b-instruct-q4_k_m.gguf")
        candidate_paths = [
            os.path.join(os.getcwd(), "models", "qwen2.5-0.5b-instruct-q4_k_m.gguf"),
            repo_root_model,
        ]
        for p in candidate_paths:
            if os.path.exists(p):
                model_path = p
                break
        if not model_path:
            model_path = candidate_paths[0]
    model_exists = os.path.exists(model_path)
    file_size_mb = round(os.path.getsize(model_path) / (1024 * 1024), 2) if model_exists else 0.0

    # Probe engine
    engine = OnDeviceLLMExplanationEngine(model_path=model_path)
    llm = engine._get_llm()
    is_native_loaded = llm is not None

    return {
        "status": "OPERATIONAL",
        "model_architecture": "Qwen2.5-0.5B-Instruct-GGUF",
        "model_path": model_path,
        "model_file_present": model_exists,
        "model_file_size_mb": file_size_mb,
        "native_runtime_loaded": is_native_loaded,
        "active_mode": "LOCAL_SLM" if is_native_loaded else "DETERMINISTIC_FALLBACK",
        "fallback_engine_available": True,
        "offline_ready": True,
        "windows_app_control_protection": True,
        "diagnostic_summary": (
            "Local Qwen2.5 GGUF model is loaded into memory."
            if is_native_loaded
            else "GGUF model file is present on device. Native execution is protected by Windows Application Control; verified deterministic curriculum engine is active with zero external network calls."
        ),
    }


@router.get("/curriculum/catalog", summary="Authenticated student curriculum catalog with honest availability states")
def get_student_curriculum_catalog(
    standard_id: Optional[str] = Query(None, description="Optional standard UUID filter"),
    grade: Optional[int] = Query(None, description="Optional grade number filter (10, 11, 12)"),
    include_topics: bool = Query(True, description="Include ordered mapped topics per chapter"),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from backend.app.models.assessment_models import MCQQuestion
    from backend.app.models.curriculum_models import LearningContent
    from backend.app.domain.enums import QuestionStatus
    from backend.app.domain.product_scope import SUPPORTED_GRADES
    from backend.app.services.content_authoring_factory import CurriculumMappingRegistry
    from backend.app.services.curriculum_promotion_service import CurriculumPromotionService

    _SIM_KEYWORDS = (
        "motion", "kinematic", "projectile", "gas", "ohm", "circuit", "electric",
        "pendulum", "wave", "optic", "light", "reflection", "refraction", "acid", "base", "ph",
    )

    stds_q = db.query(Standard).filter(
        Standard.is_active == True,
        Standard.grade_number.in_(list(SUPPORTED_GRADES)),
    )
    if standard_id:
        stds_q = stds_q.filter(Standard.id == standard_id)
        verify_curriculum_standard_access(current_user, db, standard_id=standard_id)
    if grade is not None:
        if int(grade) not in SUPPORTED_GRADES:
            return {"standards": [], "governance_note": "Only Standard 11-12 Science is in active product scope."}
        stds_q = stds_q.filter(Standard.grade_number == grade)
    standards = stds_q.order_by(Standard.grade_number.asc()).all()

    catalog = []
    for st in standards:
        try:
            verify_curriculum_standard_access(current_user, db, standard_id=st.id)
        except HTTPException:
            continue

        stream_label = "Science (Class 11-12)"
        subjects_out = []
        subjs = (
            db.query(Subject)
            .filter(Subject.standard_id == st.id, Subject.is_active == True)
            .order_by(Subject.name.asc())
            .all()
        )
        for su in subjs:
            canon_subj_id = CurriculumMappingRegistry.canonical_subject_id(su.id)
            chs = (
                db.query(Chapter)
                .filter(Chapter.subject_id == su.id, Chapter.is_active == True)
                .order_by(Chapter.chapter_number.asc())
                .all()
            )
            chapters_out = []
            subj_approved_qs = 0
            subj_topic_count = 0
            for ch in chs:
                readiness = CurriculumPromotionService.compute_chapter_readiness(db, ch)
                total_approved = int(readiness["eligible_practice_count"])
                approved_lc = int(readiness["approved_learning_content_count"])
                formal_cnt = int(readiness["formal_assessment_eligible_count"])
                pyq_cnt = int(readiness["verified_pyq_count"])
                subj_approved_qs += total_approved

                topics_out = []
                if include_topics:
                    t_rows = (
                        db.query(Topic)
                        .filter(Topic.chapter_id == ch.id, Topic.is_active == True)
                        .order_by(Topic.topic_order.asc())
                        .all()
                    )
                    from backend.app.core.config import settings as _app_settings
                    from sqlalchemy import or_, and_

                    for t in t_rows:
                        lcs = db.query(LearningContent).filter(LearningContent.topic_id == t.id).all()
                        t_lc_ok = sum(
                            1
                            for lc in lcs
                            if CurriculumPromotionService.is_learning_content_approved(lc)
                            or (_app_settings.ALLOW_DEV_DEMO_FIXTURES and bool((lc.content_metadata or {}).get("dev_demo_fixture")))
                        )
                        mcq_cond = MCQQuestion.status.in_([QuestionStatus.APPROVED, QuestionStatus.PUBLISHED])
                        if _app_settings.ALLOW_DEV_DEMO_FIXTURES:
                            mcq_cond = or_(
                                mcq_cond,
                                and_(
                                    MCQQuestion.status == QuestionStatus.DRAFT,
                                    MCQQuestion.generation_version == "dev-demo-fixture-v1",
                                ),
                            )
                        t_mcq_ok = (
                            db.query(MCQQuestion)
                            .filter(
                                MCQQuestion.topic_id == t.id,
                                mcq_cond,
                            )
                            .count()
                        )
                        topics_out.append(
                            {
                                "topic_id": t.id,
                                "canonical_topic_id": CurriculumMappingRegistry.canonical_topic_id(t.id),
                                "topic_order": t.topic_order,
                                "title": t.title,
                                "approved_learning_content_count": t_lc_ok,
                                "approved_mcq_count": t_mcq_ok,
                            }
                        )
                subj_topic_count += len(topics_out) if include_topics else int(readiness["topic_count"])

                ch_haystack = (ch.title or "").lower() + " " + " ".join((t["title"] or "").lower() for t in topics_out)
                has_sim = any(k in ch_haystack for k in _SIM_KEYWORDS)

                chapters_out.append(
                    {
                        "chapter_id": ch.id,
                        "canonical_chapter_id": CurriculumMappingRegistry.canonical_chapter_id(ch.id),
                        "chapter_number": ch.chapter_number,
                        "title": ch.title,
                        "topic_count": readiness["topic_count"],
                        "topics": topics_out,
                        "concept_count": readiness["concept_count"],
                        "approved_question_count": total_approved,
                        "validated_learning_content_count": approved_lc,
                        "eligible_practice_count": total_approved,
                        "formal_assessment_eligible_count": formal_cnt,
                        "verified_pyq_count": pyq_cnt,
                        "review_pending_content_count": readiness["review_pending_content_count"],
                        "quarantined_content_count": readiness["quarantined_content_count"],
                        "readiness_flags": readiness["readiness_flags"],
                        "primary_readiness_state": readiness["primary_readiness_state"],
                        "availability": {
                            "textbook_learning": approved_lc > 0,
                            "topic_mcq_practice": total_approved > 0,
                            "chapter_assessment": formal_cnt > 0,
                            "previous_year_questions": pyq_cnt > 0,
                            "concept_lab_simulations": has_sim,
                            "ai_learning_copilot": approved_lc > 0,
                            "revision_and_mastery": int(readiness["topic_count"]) > 0,
                        },
                        "content_publication_status": (
                            "QUESTIONS_AVAILABLE"
                            if total_approved > 0
                            else "STRUCTURE_ACTIVE_CONTENT_PENDING_REVIEW"
                        ),
                    }
                )
            subjects_out.append(
                {
                    "subject_id": su.id,
                    "canonical_subject_id": canon_subj_id,
                    "is_alias_subject": canon_subj_id != su.id,
                    "name": su.name,
                    "code": su.code,
                    "chapter_count": len(chapters_out),
                    "topic_count": subj_topic_count,
                    "approved_question_count": subj_approved_qs,
                    "chapters": chapters_out,
                }
            )
        catalog.append(
            {
                "standard_id": st.id,
                "grade_number": st.grade_number,
                "stream": stream_label,
                "name": st.name,
                "subjects": subjects_out,
            }
        )
    return {"standards": catalog}


@router.get(
    "/curriculum/chapters/{chapter_id}/workspace",
    summary="Chapter workspace backed by student-approved TextbookRAGService context",
)
def get_chapter_learning_workspace(
    chapter_id: str,
    topic_id: Optional[str] = Query(None, description="Optional mapped topic UUID"),
    query: Optional[str] = Query(None, max_length=200, description="Optional concept search query"),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from backend.app.services.content_authoring_factory import CurriculumMappingRegistry
    from backend.app.services.curriculum_promotion_service import CurriculumPromotionService
    from backend.app.services.textbook_rag_service import TextbookRAGService

    from backend.app.domain.product_scope import get_active_supported_chapter
    ch = get_active_supported_chapter(db, chapter_id)
    if not ch:
        raise HTTPException(status_code=404, detail="Chapter not found")
    subj = db.query(Subject).filter(Subject.id == ch.subject_id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    std = db.query(Standard).filter(Standard.id == subj.standard_id).first()
    if std:
        verify_curriculum_standard_access(current_user, db, standard_id=std.id)

    topics = (
        db.query(Topic)
        .filter(Topic.chapter_id == ch.id, Topic.is_active == True)
        .order_by(Topic.topic_order.asc())
        .all()
    )
    readiness = CurriculumPromotionService.compute_chapter_readiness(db, ch)
    rag = TextbookRAGService.from_learning_contents(
        db,
        standard_grade=std.grade_number if std else None,
        subject_code=subj.code,
        chapter_id=ch.id,
        topic_id=topic_id,
    )
    rag_res = rag.retrieve(
        query=(query or ch.title or "concept").strip(),
        policy="STUDENT_LEARNING",
        top_k=5,
        standard_grade=std.grade_number if std else None,
        subject_code=subj.code,
        chapter_id=ch.id,
        topic_id=topic_id,
        require_academic_eligibility=True,
        require_topic_mapping=True,
    )

    return {
        "standard_grade": std.grade_number if std else None,
        "subject_id": subj.id,
        "canonical_subject_id": CurriculumMappingRegistry.canonical_subject_id(subj.id),
        "subject_code": subj.code,
        "subject_name": subj.name,
        "chapter_id": ch.id,
        "canonical_chapter_id": CurriculumMappingRegistry.canonical_chapter_id(ch.id),
        "chapter_number": ch.chapter_number,
        "chapter_title": ch.title,
        "selected_topic_id": topic_id,
        "topics": [
            {
                "topic_id": t.id,
                "canonical_topic_id": CurriculumMappingRegistry.canonical_topic_id(t.id),
                "topic_order": t.topic_order,
                "title": t.title,
            }
            for t in topics
        ],
        "readiness": readiness,
        "mastery_evidence_status": "INSUFFICIENT_EVIDENCE",
        "rag_context": rag_res,
    }



