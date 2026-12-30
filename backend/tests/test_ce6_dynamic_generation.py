import json
import uuid
from pathlib import Path

import pytest

from backend.app.domain.enums import ContentType
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import LearningContent
from backend.app.services.question_generation_service import QuestionGenerationService

ROOT = Path(__file__).resolve().parents[2]


def test_ce6_pcmb_seeded_generation_and_negative_gates(
    db_session, active_science_curriculum_factory
):
    curr = active_science_curriculum_factory()
    topic = next(iter(curr["topics"].values()))
    lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        content_type=ContentType.EXPLANATION,
        title="CE6 Grounded Source",
        content_text="Uniform acceleration kinematics and molarity fundamentals.",
        source_reference="CE6-TEST",
    )
    db_session.add(lc)
    db_session.commit()

    svc = QuestionGenerationService(db_session)
    res = svc.generate_and_stage_drafts(
        template_id="PHYSICS_KINEMATICS_DISPLACEMENT",
        topic_id=topic.id,
        params_list=[{"u": 3, "a": 4, "t": 5}, {"u": 6, "a": 2, "t": 7}],
        source_content_id=lc.id,
        operational_practice=False,
    )
    assert res["created_count"] == 2
    assert res["rejected_count"] == 0
    assert res["status_enforced"] == "DRAFT"

    for qid in res["created_draft_ids"]:
        q = db_session.query(MCQQuestion).filter_by(id=qid).one()
        assert q.status.value == "DRAFT"
        assert q.formal_assessment_eligible is False

    # Duplicate stem rejected
    dup = svc.generate_and_stage_drafts(
        template_id="PHYSICS_KINEMATICS_DISPLACEMENT",
        topic_id=topic.id,
        params_list=[{"u": 3, "a": 4, "t": 5}],
        source_content_id=lc.id,
    )
    assert dup["created_count"] == 0
    assert dup["rejected_count"] == 1

    # Unapproved template blocked for operational_practice
    with pytest.raises(ValueError, match="academic approval"):
        svc.generate_and_stage_drafts(
            template_id="PHYSICS_KINEMATICS_DISPLACEMENT",
            topic_id=topic.id,
            params_list=[{"u": 10, "a": 2, "t": 3}],
            source_content_id=lc.id,
            operational_practice=True,
        )


@pytest.mark.local_corpus
def test_ce6_metrics_artifact():
    m = json.loads((ROOT / "data" / "processed" / "reports" / "ce6_generation_metrics.json").read_text(encoding="utf-8"))
    assert m["accepted_draft_count"] >= 10
    assert m["all_draft_and_ineligible"] is True
    assert m["unapproved_operational_practice_blocked"] is True
    assert m["unverified_pyq_link_blocked"] is True
