"""
EI-2 Focused Verification Tests:
- Structure-aware chunking & exact provenance citations (no fabricated fields)
- Strict metadata filtering & curriculum isolation
- Quarantine & glyph-corruption exclusion
- Dual policy (REVIEWER_DRAFTING vs STUDENT_LEARNING approval enforcement)
- INSUFFICIENT_EVIDENCE handling
- Grounded DRAFT MCQ generation with QuestionQualityValidator, duplicate screening & SymPy
"""

from __future__ import annotations

import json
import uuid

from backend.app.domain.enums import ContentType, OptionKey, QuestionDifficulty, QuestionStatus
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.services.textbook_rag_service import (
    TextbookRAGService,
    chunk_textbook_passage,
    generate_grounded_draft_mcq,
)


def _seed_ei2_curriculum(db_session):
    std11 = Standard(grade_number=11, name=f"Std 11 EI2 {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std11)
    db_session.flush()
    phy = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
    chem = Subject(standard_id=std11.id, name="Chemistry", code="CHE11", is_active=True)
    db_session.add_all([phy, chem])
    db_session.flush()
    ch_p = Chapter(subject_id=phy.id, chapter_number=2, title="Motion in a Straight Line", is_active=True)
    ch_c = Chapter(subject_id=chem.id, chapter_number=1, title="Some Basic Concepts", is_active=True)
    db_session.add_all([ch_p, ch_c])
    db_session.flush()
    t_p = Topic(chapter_id=ch_p.id, topic_order=1, title="Kinematic Equations", is_active=True)
    t_c = Topic(chapter_id=ch_c.id, topic_order=1, title="Mole Concept", is_active=True)
    db_session.add_all([t_p, t_c])
    db_session.flush()

    lc_approved = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=t_p.id,
        content_type=ContentType.TEXT,
        title="Velocity-Time Relation",
        content_text="For uniform acceleration a, final velocity v = u + a*t connects initial velocity u and time t.\n\nDisplacement is s = u*t + 0.5*a*t**2.",
        content_metadata={
            "academic_review": {"status": "HUMAN_APPROVED", "purpose_eligibility": {"student_learning": True}},
            "textbook_title": "Std 11 Physics (Part 1)",
            "edition": "GSEB/NCERT (2025)",
            "pdf_page_number": 42,
            "printed_page_number": "34",
            "has_math_regions": True,
            "language": "en",
        },
    )
    lc_clean_unapproved = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=t_p.id,
        content_type=ContentType.TEXT,
        title="Average Speed Note",
        content_text="Average speed equals total path length divided by total time interval taken.",
        content_metadata={
            "verification_status": "EXTRACTED_NO_CORRUPTION_DETECTED",
            "textbook_title": "Std 11 Physics (Part 1)",
            "edition": "GSEB/NCERT (2025)",
            "pdf_page_number": 40,
            "language": "en",
        },
    )
    lc_quarantined = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=t_p.id,
        content_type=ContentType.TEXT,
        title="Corrupted Math Page",
        content_text="Velocity formula \ufffd broken integral missing symbols.",
        content_metadata={
            "verification_status": "QUARANTINED_MATH_REGIONS",
            "textbook_title": "Std 11 Physics (Part 1)",
            "edition": "GSEB/NCERT (2025)",
            "pdf_page_number": 43,
            "language": "en",
        },
    )
    db_session.add_all([lc_approved, lc_clean_unapproved, lc_quarantined])
    db_session.commit()
    return phy, chem, ch_p, t_p, t_c, lc_approved, lc_clean_unapproved, lc_quarantined


def test_ei2_dual_policy_quarantine_isolation_and_citations(db_session):
    _, _, ch_p, t_p, t_c, lc_ok, lc_rev, lc_bad = _seed_ei2_curriculum(db_session)
    rag = TextbookRAGService.from_learning_contents(db_session)

    # STUDENT_LEARNING: returns ONLY HUMAN_APPROVED + student_learning=True, excludes quarantined & unapproved
    stu_res = rag.retrieve(
        query="velocity acceleration speed",
        policy="STUDENT_LEARNING",
        standard_grade=11,
        subject_code="PHY11",
        chapter_id=ch_p.id,
        topic_id=t_p.id,
        language="en",
        edition="GSEB/NCERT (2025)",
    )
    assert stu_res["status"] == "EVIDENCE_FOUND"
    assert len(stu_res["chunks"]) == 1
    cit = stu_res["citations"][0]
    assert cit["source_content_id"] == lc_ok.id
    assert cit["pdf_page_number"] == 42
    assert cit["printed_page_number"] == "34"
    assert cit["edition"] == "GSEB/NCERT (2025)"
    assert cit["source_fingerprint"]

    # REVIEWER_DRAFTING: allows clean unapproved passage, still blocks QUARANTINED_MATH_REGIONS
    rev_res = rag.retrieve(
        query="average speed path length",
        policy="REVIEWER_DRAFTING",
        standard_grade=11,
        subject_code="PHY11",
        chapter_id=ch_p.id,
    )
    assert rev_res["status"] == "EVIDENCE_FOUND"
    ids = {c["source_content_id"] for c in rev_res["citations"]}
    assert lc_rev.id in ids
    assert lc_bad.id not in ids

    # Strict metadata isolation: wrong subject/topic/edition -> INSUFFICIENT_EVIDENCE
    empty_res = rag.retrieve(
        query="velocity acceleration",
        policy="STUDENT_LEARNING",
        standard_grade=11,
        subject_code="CHE11",
        topic_id=t_c.id,
    )
    assert empty_res["status"] == "INSUFFICIENT_EVIDENCE"
    assert empty_res["chunks"] == []


def test_ei2_chunking_does_not_fabricate_missing_metadata():
    chunks = chunk_textbook_passage(
        text="Paragraph one explains Ohm's law: V = I * R.\n\nParagraph two defines resistance.",
        verification_status="EXTRACTED_NO_CORRUPTION_DETECTED",
    )
    assert len(chunks) == 1
    cit = chunks[0].to_citation()
    assert cit["textbook_title"] is None
    assert cit["edition"] is None
    assert cit["pdf_page_number"] is None
    assert cit["printed_page_number"] is None
    assert cit["source_fingerprint"]


def test_ei2_grounded_draft_generation_validation_duplicate_and_sympy(db_session):
    _, _, ch_p, t_p, _, lc_ok, _, _ = _seed_ei2_curriculum(db_session)
    chunks = chunk_textbook_passage(
        text=lc_ok.content_text,
        standard_grade=11,
        subject_code="PHY11",
        chapter_id=ch_p.id,
        chapter_title=ch_p.title,
        topic_id=t_p.id,
        topic_title=t_p.title,
        textbook_title="Std 11 Physics (Part 1)",
        edition="GSEB/NCERT (2025)",
        pdf_page_number=42,
        printed_page_number="34",
        source_content_id=lc_ok.id,
        verification_status="HUMAN_APPROVED",
        student_approved=True,
    )
    chunk = chunks[0]

    # 1. Valid grounded DRAFT with SymPy pass
    good_json = json.dumps(
        {
            "question_text": "If u = 2 m/s, a = 3 m/s^2, and t = 4 s, what is final velocity v = u + a*t?",
            "option_a": "10 m/s",
            "option_b": "14 m/s",
            "option_c": "12 m/s",
            "option_d": "8 m/s",
            "correct_option": "B",
            "explanation": "Using v = u + a*t = 2 + 3*4 = 14 m/s.",
            "difficulty": "EASY",
            "concept_title": "Velocity-Time Relation",
            "math_check_expression": "2 + 3*4 == 14",
        }
    )
    ok_res = generate_grounded_draft_mcq(
        chunk=chunk,
        db=db_session,
        llm_runner=lambda s, u, m, e: good_json,
    )
    assert ok_res["status"] == "DRAFT_READY_FOR_HUMAN_REVIEW"
    assert ok_res["question_status"] == QuestionStatus.DRAFT.value
    assert ok_res["formal_assessment_eligible"] is False
    assert ok_res["sympy_check"]["valid"] is True
    assert ok_res["candidate"]["citation"]["pdf_page_number"] == 42

    # 2. Malformed LLM output rejected
    bad_json = generate_grounded_draft_mcq(
        chunk=chunk,
        db=db_session,
        llm_runner=lambda s, u, m, e: "not valid json at all",
    )
    assert bad_json["status"] == "REJECTED_MALFORMED_OUTPUT"

    # 3. Wrong SymPy equality rejected
    wrong_math = json.dumps(
        {
            "question_text": "What is 2 + 3*4 for v = u + a*t?",
            "option_a": "10",
            "option_b": "15",
            "option_c": "20",
            "option_d": "25",
            "correct_option": "B",
            "explanation": "Incorrect arithmetic.",
            "difficulty": "EASY",
            "math_check_expression": "2 + 3*4 == 15",
        }
    )
    sym_fail = generate_grounded_draft_mcq(
        chunk=chunk,
        db=db_session,
        llm_runner=lambda s, u, m, e: wrong_math,
    )
    assert sym_fail["status"] == "REJECTED_VALIDATION"
    assert any("SYMPY_VERIFICATION_FAILED" in err for err in sym_fail["errors"])

    # 4. Duplicate stem rejected
    db_session.add(
        MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=t_p.id,
            question_text="If u = 2 m/s, a = 3 m/s^2, and t = 4 s, what is final velocity v = u + a*t?",
            option_a="10 m/s",
            option_b="14 m/s",
            option_c="12 m/s",
            option_d="8 m/s",
            correct_option=OptionKey.B,
            explanation="v = u + a*t.",
            difficulty=QuestionDifficulty.EASY,
            status=QuestionStatus.DRAFT,
            language="en",
            formal_assessment_eligible=False,
        )
    )
    db_session.commit()
    dup_res = generate_grounded_draft_mcq(
        chunk=chunk,
        db=db_session,
        llm_runner=lambda s, u, m, e: good_json,
    )
    assert dup_res["status"] == "REJECTED_VALIDATION"
    assert "EXACT_DUPLICATE_QUESTION" in dup_res["errors"]


def test_ei2r_front_matter_unmapped_difficulty_and_answer_guards():
    from backend.app.services.textbook_rag_service import is_academically_eligible_chunk

    # 1. Front matter & unmapped chapter/topic must fail closed
    pledge = chunk_textbook_passage(
        text="India is my country. All Indians are my brothers and sisters. I love my country and I am proud of its rich and varied heritage.",
        chapter_id="ch-1",
        topic_id="t-1",
        verification_status="EXTRACTED_NO_CORRUPTION_DETECTED",
    )[0]
    ok, reason = is_academically_eligible_chunk(pledge)
    assert ok is False and "NATIONAL_PLEDGE" in reason

    copyright_pg = chunk_textbook_passage(
        text="All rights reserved. No part of this publication may be reproduced. ISBN 978-81-7450-123-4. Published by NCERT.",
        chapter_id="ch-1",
        topic_id="t-1",
        verification_status="EXTRACTED_NO_CORRUPTION_DETECTED",
    )[0]
    ok, reason = is_academically_eligible_chunk(copyright_pg)
    assert ok is False and "COPYRIGHT_OR_ISBN" in reason

    unmapped = chunk_textbook_passage(
        text="Ohm's law states that current through a conductor between two points is directly proportional to voltage.",
        chapter_id=None,
        topic_id=None,
        verification_status="EXTRACTED_NO_CORRUPTION_DETECTED",
    )[0]
    ok, reason = is_academically_eligible_chunk(unmapped)
    assert ok is False and reason == "UNMAPPED_CHAPTER"

    no_topic = chunk_textbook_passage(
        text="Ohm's law states that current through a conductor between two points is directly proportional to voltage.",
        chapter_id="ch-1",
        topic_id=None,
        verification_status="EXTRACTED_NO_CORRUPTION_DETECTED",
    )[0]
    ok, reason = is_academically_eligible_chunk(no_topic)
    assert ok is False and reason == "UNMAPPED_TOPIC"

    # 2. Eligible academic chunk
    bio = chunk_textbook_passage(
        text="Mitochondria are double-membrane organelles that generate most of the cell's supply of ATP through cellular respiration.",
        standard_grade=11,
        subject_code="BIO11",
        chapter_id="ch-bio-1",
        chapter_title="Cell: The Unit of Life",
        topic_id="t-bio-1",
        topic_title="Mitochondria",
        verification_status="EXTRACTED_NO_CORRUPTION_DETECTED",
    )[0]
    assert is_academically_eligible_chunk(bio) == (True, "OK")

    # 3. Invalid difficulty rejected
    bad_diff = generate_grounded_draft_mcq(
        chunk=bio,
        intended_difficulty="IMPOSSIBLE_LEVEL",
        llm_runner=lambda s, u, m, e: "{}",
    )
    assert bad_diff["status"] == "REJECTED_INVALID_DIFFICULTY"

    # 4. Ambiguous option, unsupported answer, and unsafe SymPy expression rejected
    bad_payload = json.dumps(
        {
            "question_text": "What do mitochondria generate during cellular respiration?",
            "option_a": "Mitochondria generate ATP molecules",
            "option_b": "All of the above",
            "option_c": "Cellulose fibers",
            "option_d": "Photosynthetic chlorophyll",
            "correct_option": "D",
            "explanation": "Mitochondria generate ATP during cellular respiration.",
            "math_check_expression": "__import__('os').system('echo bad') == 0",
        }
    )
    rej = generate_grounded_draft_mcq(
        chunk=bio,
        intended_difficulty="FOUNDATION",
        llm_runner=lambda s, u, m, e: bad_payload,
    )
    assert rej["status"] == "REJECTED_VALIDATION"
    assert "AMBIGUOUS_OPTION" in rej["errors"]
    assert "UNSUPPORTED_CORRECT_ANSWER" in rej["errors"]
    assert any("UNSAFE_EXPRESSION_BLOCKED" in err for err in rej["errors"])

    # 5. Valid FOUNDATION draft carries uncalibrated difficulty metadata
    good_bio = json.dumps(
        {
            "question_text": "Which energy molecule is generated by mitochondria during cellular respiration?",
            "option_a": "ATP",
            "option_b": "Starch",
            "option_c": "Cellulose",
            "option_d": "Keratin",
            "correct_option": "A",
            "explanation": "Mitochondria generate most of the cell's supply of ATP through cellular respiration.",
            "concept_title": "Mitochondria",
            "math_check_expression": None,
        }
    )
    ok_bio = generate_grounded_draft_mcq(
        chunk=bio,
        intended_difficulty="FOUNDATION",
        llm_runner=lambda s, u, m, e: good_bio,
    )
    assert ok_bio["status"] == "DRAFT_READY_FOR_HUMAN_REVIEW"
    assert ok_bio["candidate"]["intended_difficulty"] == "FOUNDATION"
    assert ok_bio["candidate"]["difficulty_is_empirically_calibrated"] is False


def test_ei2g_offline_config_bounded_retry_and_truncation_rejection():
    import pytest
    from backend.app.services.learning_copilot_service import LearningCopilotService
    from backend.app.services.textbook_rag_service import (
        OFFLINE_MCQ_DEFAULT_NUM_CTX,
        OFFLINE_MCQ_DEFAULT_NUM_PREDICT,
        OFFLINE_MCQ_MAX_RETRIES,
        build_offline_mcq_ollama_runner,
    )

    # Offline MCQ config is decoupled from interactive Learning Copilot limits
    assert OFFLINE_MCQ_DEFAULT_NUM_PREDICT == 512
    assert OFFLINE_MCQ_DEFAULT_NUM_CTX == 2048
    assert OFFLINE_MCQ_MAX_RETRIES == 1
    assert LearningCopilotService.MAX_GENERATION_TOKENS < OFFLINE_MCQ_DEFAULT_NUM_PREDICT

    # Non-loopback URL blocked
    with pytest.raises(ValueError, match="NON_LOCAL_OLLAMA_URL_BLOCKED"):
        build_offline_mcq_ollama_runner(ollama_url="https://example.com:11434")

    chunk = chunk_textbook_passage(
        text="Velocity is the rate of change of displacement with respect to time. For uniform acceleration, v = u + a*t.",
        standard_grade=11,
        subject_code="PHY11",
        chapter_id="ch-p",
        chapter_title="Motion in a Straight Line",
        topic_id="t-p",
        topic_title="Kinematics",
        verification_status="EXTRACTED_NO_CORRUPTION_DETECTED",
    )[0]

    # 1. Retry once on truncation and succeed on attempt 2
    calls = {"n": 0}
    valid_json = json.dumps(
        {
            "question_text": "If u = 4 m/s, a = 2 m/s^2, t = 3 s, find final velocity v.",
            "option_a": "8 m/s",
            "option_b": "10 m/s",
            "option_c": "12 m/s",
            "option_d": "6 m/s",
            "correct_option": "B",
            "explanation": "v = u + a*t = 4 + 2*3 = 10 m/s.",
            "concept_title": "Kinematics",
            "math_check_expression": "4 + 2*3 == 10",
        }
    )

    def _flaky_runner(_s, _u, _m, _e):
        calls["n"] += 1
        if calls["n"] == 1:
            raise ValueError("INCOMPLETE_GENERATION_TRUNCATED_AT_TOKEN_LIMIT")
        return valid_json

    res_ok = generate_grounded_draft_mcq(chunk=chunk, intended_difficulty="PROFICIENT", llm_runner=_flaky_runner)
    assert res_ok["status"] == "DRAFT_READY_FOR_HUMAN_REVIEW"
    assert res_ok["generation_config"]["attempts"] == 2
    assert res_ok["generation_config"]["num_predict"] == 512
    assert res_ok["sympy_check"]["valid"] is True

    # 2. Always-truncated stops after at most 1 retry (2 total calls)
    calls2 = {"n": 0}

    def _always_truncated(_s, _u, _m, _e):
        calls2["n"] += 1
        raise ValueError("INCOMPLETE_GENERATION_TRUNCATED_AT_TOKEN_LIMIT")

    res_fail = generate_grounded_draft_mcq(chunk=chunk, intended_difficulty="PROFICIENT", llm_runner=_always_truncated)
    assert res_fail["status"] == "MODEL_ERROR"
    assert calls2["n"] == 2
    assert res_fail["generation_config"]["attempts"] == 2
