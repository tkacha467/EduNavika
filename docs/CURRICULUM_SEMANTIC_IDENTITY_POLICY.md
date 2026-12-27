# Curriculum Semantic Identity Policy (`ED-CURRICULUM-02`)

1. **Positional Correspondence Is Not Identity:** `0 < len(staging) <= len(canonical)` never proves semantic equivalence. Placeholder slots reassigned from textbook sections are explicitly labeled `PROPOSED_PLACEHOLDER_REASSIGNMENT`.
2. **UUID Stability Rules:**
   - `CANONICAL_IDENTITY_VERIFIED` (`11` manual overrides): Preserve existing UUID and title.
   - `PROPOSED_PLACEHOLDER_REASSIGNMENT` (`541` slots): Reassign existing unassigned placeholder UUID only when `learning_events = 0` and `topic_performances = 0`.
   - `UNMAPPED_PLACEHOLDER_RETAINED` (`72` slots): Retire from student-visible UI (`is_active = 0`, `student_visible = False`) rather than inventing titles.
   - `SOURCE_SECTION_VERIFIED_NEW_TOPIC` (`671` sections): Mint deterministic UUIDv5 (`uuid5(NAMESPACE_URL, "edunavika:v2:{chapter_id}:{section_number}:{order}")`) without forcing the `624` legacy count.
3. **Protected Learner History:** `plan_curriculum_migration()` blocks any rename or retirement where `learning_events > 0` or `topic_performances > 0`.
