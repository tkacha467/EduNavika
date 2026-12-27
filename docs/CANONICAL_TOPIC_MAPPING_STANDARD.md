# Canonical Topic Mapping Standard (`ED-CURRICULUM-01`)

## 1. Mapping Classification Rules
1. **`SOURCE_POSITION_VERIFIED_MAPPING`:** Applied only when `0 < len(staging_topics) <= len(canonical_topics)` for a matched chapter, the target canonical topic is a `<Chapter> - Topic <N>` placeholder, and positional subsection alignment (`1.1`, `1.2`, ...) is unambiguous.
2. **`EXISTING_MEANINGFUL_PRESERVED`:** Any canonical topic already carrying a manual `TOPIC_OVERRIDES` title is never overwritten.
3. **`AMBIGUOUS_MAPPING`:** Assigned when staging subsection count exceeds canonical topic count or chapter-level alignment is non-unique (`137` staging topics).
4. **`UNMAPPED`:** Assigned when no canonical chapter/topic match exists (`57` staging topics).

## 2. Safety & Editorial Rules
- Never invent syllabus titles without textbook or official syllabus provenance.
- Never alter canonical `topics.id` UUIDs.
- Never map or reactivate Standard 9 or Standard 10 content.
- Live runtime migration requires explicit project-owner approval and academic review.
