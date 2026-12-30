import pytest
import json
from pathlib import Path

from backend.app.services.pyq_concept_intelligence_service import (
    PYQConceptIntelligenceService,
    _tokenize,
)

ROOT = Path(__file__).resolve().parents[2]


def test_ce5r_hybrid_mapping_multi_skill_and_abstention(db_session):
    svc = PYQConceptIntelligenceService(db_session)
    corpus = [
        {
            "topic_id": "t_cap",
            "topic_title": "2.11 Capacitors and Capacitance",
            "chapter_id": "ch_elec",
            "chapter_title": "Electrostatic Potential and Capacitance",
            "tokens": _tokenize("capacitor dielectric farad electrostatic potential energy"),
        },
        {
            "topic_id": "t_dim",
            "topic_title": "1.4 Dimensions of Physical Quantities",
            "chapter_id": "ch_unit",
            "chapter_title": "Units and Measurements",
            "tokens": _tokenize("dimensions physical quantities dimensional formula"),
        },
        {
            "topic_id": "t_grav",
            "topic_title": "7.4 Gravitational Constant",
            "chapter_id": "ch_grav",
            "chapter_title": "Gravitation",
            "tokens": _tokenize("gravitational constant universal law mass radius"),
        },
        {
            "topic_id": "t_cell",
            "topic_title": "10.2 Mitosis and Meiosis",
            "chapter_id": "ch_cell",
            "chapter_title": "Cell Cycle and Cell Division",
            "tokens": _tokenize("mitosis meiosis prophase metaphase anaphase spindle"),
        },
    ]

    # 1. High-confidence match with synonym expansion
    r1 = svc.map_text_hybrid(
        question_text="A parallel plate capacitor with a dielectric slab stores electrostatic energy.",
        corpus_items=corpus,
    )
    assert r1["status"] == "MAPPED_CANDIDATE"
    assert r1["top_k"][0]["topic_id"] == "t_cap"
    assert r1["human_review_state"] == "REVIEW_PENDING"
    assert r1["verified_student_knowledge"] is False

    # 2. Out-of-domain text abstains cleanly
    r2 = svc.map_text_hybrid(
        question_text="Completely unrelated ancient history sculpture inscription.",
        corpus_items=corpus,
    )
    assert r2["status"] == "UNMAPPED_ABSTAINED"
    assert r2["verified_student_knowledge"] is False


@pytest.mark.local_corpus
def test_ce5r_comparison_and_jee_2026_audit_artifacts():
    rep = json.loads((ROOT / "data" / "processed" / "reports" / "ce5r_neet_mapping_comparison.json").read_text(encoding="utf-8"))
    comp = rep["neet_2021_comparison"]
    assert comp["eligible_evaluated"] == 187
    assert comp["quarantined_excluded"] == 13
    assert comp["hybrid_total_mapped"] > comp["baseline_ce5_mapped"]
    assert comp["accuracy_reported"] is None

    jee = rep["jee_adv_2026_audit"]
    assert jee["total_segments"] == 102
    assert jee["answer_key_aligned"] == 0
