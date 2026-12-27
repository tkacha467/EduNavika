from backend.app.domain.prediction.external_research_adapter import (
    ResearchInteraction,
    build_point_in_time_dataset,
    partition_learner_grouped,
)


def _sample_interactions():
    return [
        ResearchInteraction("u1", "ext::item::1", "ext::assistments2009::s1", 10, 1, 2500.0, True, 0, 1),
        ResearchInteraction("u1", "ext::item::2", "ext::assistments2009::s1", 20, 0, 4000.0, True, 1, 2),
        ResearchInteraction("u1", "ext::item::3", "ext::assistments2009::s1", 30, 1, 3000.0, True, 0, 1),
        ResearchInteraction("u2", "ext::item::1", "ext::assistments2009::s2", 15, 1, 1500.0, True, 0, 1),
    ]


def test_point_in_time_leakage_control_future_mutation_does_not_affect_past():
    base = _sample_interactions()
    recs_base = build_point_in_time_dataset(base)

    # Flip the future outcome at order_id=30 and add a future event at order_id=40
    mutated = _sample_interactions()
    mutated[2] = ResearchInteraction("u1", "ext::item::3", "ext::assistments2009::s1", 30, 0, 9999.0, True, 5, 3)
    mutated.append(ResearchInteraction("u1", "ext::item::4", "ext::assistments2009::s1", 40, 0, 5000.0, True, 2, 1))
    recs_mut = build_point_in_time_dataset(mutated)

    # First two rows for u1 must remain bit-for-bit identical in all predictor features
    u1_base = [r for r in recs_base if r["learner_research_id"] == "u1"]
    u1_mut = [r for r in recs_mut if r["learner_research_id"] == "u1"]
    for idx in (0, 1):
        assert u1_base[idx] == u1_mut[idx]

    # Cold start on first interaction
    assert u1_base[0]["prior_skill_attempts"] == 0
    assert u1_base[0]["prior_skill_accuracy_is_missing"] == 1
    assert u1_base[0]["prior_acquisition_eligible"] == 0
    assert u1_base[1]["prior_acquisition_eligible"] == 1


def test_learner_grouped_split_zero_overlap_and_namespace_isolation():
    recs = build_point_in_time_dataset(_sample_interactions())
    for r in recs:
        assert r["external_skill_id"].startswith("ext::assistments2009::")

    tr, va, te = partition_learner_grouped(recs)
    u_tr = {r["learner_research_id"] for r in tr}
    u_va = {r["learner_research_id"] for r in va}
    u_te = {r["learner_research_id"] for r in te}
    assert u_tr.isdisjoint(u_va)
    assert u_tr.isdisjoint(u_te)
    assert u_va.isdisjoint(u_te)
    assert len(tr) + len(va) + len(te) == len(recs)
