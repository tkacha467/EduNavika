import uuid
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.core.database import Base
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.textbook_models import CurriculumConcept, TextbookVolume


def test_curriculum_concept_dedup_in_non_autoflush_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    std = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11")
    subj = Subject(id=str(uuid.uuid4()), standard_id=std.id, name="Chemistry", code="CHE11", is_active=True)
    chap = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Hydrocarbons", is_active=True)
    tp = Topic(id=str(uuid.uuid4()), chapter_id=chap.id, topic_order=1, title="1.4 Alkanes", is_active=True)
    tp2 = Topic(id=str(uuid.uuid4()), chapter_id=chap.id, topic_order=2, title="1.5 Alkenes", is_active=True)
    tb = TextbookVolume(
        id=str(uuid.uuid4()),
        subject_id=subj.id,
        title="Chemistry Part 2 (Class 11)",
        edition="GSSTB-2025",
        document_sha256="a" * 64,
        local_file_path="STD-11th/SCIENCE/che2.pdf",
        page_count=110,
    )
    db.add_all([std, subj, chap, tp, tp2, tb])
    db.commit()

    # Simulate topic_by_key containing duplicate references to the same Topic in a non-autoflush session
    topic_by_key = {(1, "a"): tp, (1, "b"): tp, (1, "c"): tp2}
    seen_concept_keys = set()
    created = 0
    for (_, _), t in topic_by_key.items():
        ckey = (t.id, t.title)
        if ckey in seen_concept_keys:
            continue
        seen_concept_keys.add(ckey)
        existing = db.query(CurriculumConcept).filter(
            CurriculumConcept.topic_id == t.id, CurriculumConcept.title == t.title
        ).first()
        if not existing:
            db.add(
                CurriculumConcept(
                    id=str(uuid.uuid4()),
                    topic_id=t.id,
                    textbook_id=tb.id,
                    title=t.title,
                    verification_status="AUTOMATICALLY_VALIDATED",
                )
            )
            created += 1

    db.commit()
    assert created == 2
    assert db.query(CurriculumConcept).count() == 2
    db.close()
