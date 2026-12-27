# Educational Content Quality Standard (ED-CONTENT-01)

Every candidate `LearningContent` is evaluated across **8 independent dimensions**:
1. `EXTRACTION_QUALITY` (text completeness, zero OCR replacement characters ``)
2. `SOURCE_PROVENANCE` (traceable to official textbook volume, SHA-256, and page)
3. `SCIENTIFIC_VALIDITY` (terminology, physical/chemical/biological accuracy)
4. `MATHEMATICAL_VALIDITY` (SymPy symbolic equivalence, formula/unit consistency)
5. `CURRICULUM_ALIGNMENT` (canonical Standard 11–12 `topic_id`, never Std 9–10)
6. `DIAGRAM_VALIDITY` (explicit figure dependency check; never invent missing diagrams)
7. `HUMAN_REVIEW_STATUS` (`REVIEW_PENDING`, `CHANGES_REQUESTED`, `SCIENTIFICALLY_APPROVED`, `REJECTED`)
8. `PUBLICATION_RIGHTS_STATUS` (`ORIGINAL_AUTHORED_DRAFT`, `RESTRICTED_INTERNAL_PROCESSING_ONLY`, `FORBIDDEN`, `PUBLICATION_ELIGIBLE`)

Automated checks (`scientific_validator.py`) NEVER substitute for human academic approval or rights clearance.
