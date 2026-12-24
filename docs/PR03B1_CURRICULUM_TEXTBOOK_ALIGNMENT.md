# PR-03B.1 — Curriculum & Textbook Alignment Preflight

**Date:** 2026-12-23  
**Mode:** Strictly Read-Only Preflight (zero runtime promotion, auto-approval, bulk generation, OCR, migrations, downloads, or commits)  
**Verdict:** **`PREFLIGHT_COMPLETE / PILOT_CHAPTER_SELECTED / AWAITING_PROMOTION_AUTH`**

**Machine-Readable Artifacts:**
- Curriculum & Volume Reconciliation: [pr03b1_curriculum_mapping.json](file:///D:/EduNavika/data/processed/reports/pr03b1_curriculum_mapping.json)
- 1,715-Passage Content Readiness: [pr03b1_content_readiness.json](file:///D:/EduNavika/data/processed/reports/pr03b1_content_readiness.json)

---

## 1. Textbook & Hierarchy Reconciliation (`ce3b_staging.db` vs `edunavika_runtime.db`)

Canonical Hierarchy: **`Standard → Subject → Textbook/Part → Chapter → Topic → Concept`**

| Check | Result |
|---|---|
| Core Std 11–12 Science textbook volumes (`ce3b_staging.db` / `edunavika_runtime.db`) | **`13` / `13`** (exact parity) |
| Std 11–12 Chapters (`ce3b_staging.db` / `edunavika_runtime.db`) | **`99` / `99`** (`only_in_staging = 0`, `only_in_runtime = 0`) |
| Duplicate chapters in staging | **`0`** |
| Chapters without topics | **`0`** |
| Std 11–12 Topics / Concepts | **`464` / `464`** |
| `textbook_pages` / `textbook_regions` (staging vs runtime) | **`2,803` / `598`** in staging vs **`0` / `0`** in runtime |
| `learning_contents` (staging vs runtime Std 11–12) | **`1,715`** in staging vs **`0`** in runtime |

*(Board curriculum and JEE/NEET syllabus mappings remain separate and versioned; `exam_subjects` and `exam_topics` are currently `0` rows in runtime DB.)*

---

## 2. Audit of All `1,715` Staged Passages & `598` Regions

### Passage Classification (`data/ce3b_staging.db`)
| Classification | Count | Share |
|---|---:|---:|
| **`ELIGIBLE_FOR_REVIEW_RIGHTS_PENDING`** | **1,301** | **75.9%** |
| **`EXTRACTION_REPAIR_REQUIRED`** *(PUA/replacement, mojibake/ctrl, `<80` chars, or missing page)* | **341** | **19.9%** |
| **`QUARANTINED`** *(on pages with `QUARANTINED`/`FAILED` textbook regions)* | **73** | **4.3%** |
| **`MAPPING_REQUIRED`** *(missing `topic_id`/`chapter_id`)* | **0** | **0.0%** |
| Exact duplicate text rows (normalized SHA-256) | **5** | **0.3%** |
| **TOTAL** | **1,715** | **100%** |

### Textbook Regions Breakdown (`598` total)
- `RECOVERED_UNVERIFIED`: **`287`**
- `QUARANTINED`: **`239`**
- `FAILED`: **`55`**
- `AUTOMATICALLY_VALIDATED`: **`17`**

---

## 3. Safety Defects Found in Promotion & RAG Filters

1. **Fail-Open Rights Default in [curriculum_promotion_service.py](file:///D:/EduNavika/backend/app/services/curriculum_promotion_service.py#L224):**
   - `str(meta.get("rights_status", "AUTHORIZED_CURRICULUM"))` treats missing `rights_status` as authorized! Must be changed to fail closed (`"PENDING_LEGAL_REVIEW"`) before any promotion runs.
2. **Unbounded Grade Query in [textbook_rag_service.py](file:///D:/EduNavika/backend/app/services/textbook_rag_service.py#L400):**
   - Filters `Standard.grade_number == standard_grade` only when supplied. When `standard_grade` is `None`, it does not enforce `Standard.grade_number.in_((11, 12))` — must be locked to active scope so Standard 10 cannot leak if ever marked `HUMAN_APPROVED`.

---

## 4. Recommended Controlled Promotion Pilot Chapter

**Std 11 Physics, Chapter 6 — `SYSTEM OF PARTICLES AND ROTATIONAL MOTION`** (`PHY11`)

| Metric | Value |
|---|---:|
| Total staged passages | **35** |
| Eligible for internal academic review | **30** (**85.7%**) |
| Quarantined | **0** |
| Extraction repair required | **5** (`2` PUA/replacement, `3` mojibake/ctrl) |
| Missing `source_page` / `source_document` | **0** |
| Exact duplicate text rows | **0** |
| Short fragments (`<80` chars) | **0** |

*Why selected:* Highest clean eligible ratio (`30/35`), zero quarantined regions, zero missing provenance, zero duplicates, and high relevance to both Std 11 Board and JEE/NEET Physics.

---

## 5. Non-Destructive Pilot Promotion Plan (PR-03B.2 — Awaiting Authorization)

1. **Pre-promotion prerequisites:**
   - Patch `curriculum_promotion_service.py:224` (`rights_status` fail-closed to `"PENDING_LEGAL_REVIEW"`).
   - Patch `textbook_rag_service.py:400` (default filter `Standard.grade_number.in_((11, 12))`).
   - Create fresh SQLite backup of `data/edunavika_runtime.db` via backup API.
2. **Expected row additions (Chapter 6 pilot ONLY — `learning_contents`):**
   - Promote **`30` `ELIGIBLE_FOR_REVIEW_RIGHTS_PENDING`** passages into `data/edunavika_runtime.db` strictly as **`PENDING_ACADEMIC_REVIEW`** (`student_learning=False`, `rights_status="PENDING_LEGAL_REVIEW"` — **never auto-approved**).
   - Exclude the `5` `EXTRACTION_REPAIR_REQUIRED` passages (leave in staging).
3. **Validation & acceptance criteria:**
   - Exact count delta `+30` `learning_contents` (all `grade_number=11`, `PHY11`, Ch. 6).
   - `0` promoted passages visible to students until human reviewer approval + rights clearance.
   - `PRAGMA integrity_check = ok`, `0` FK errors, zero changes to existing Std 10/PYQ/user tables.
4. **Rollback strategy:** Restore the pre-PR-03B.2 SQLite backup copy (or delete only the `30` pilot-tagged `learning_contents` rows by promotion batch ID).

---

## 6. Database Checksums (Verified Read-Only)
- **Historical (`D:\EduNavika\edunavika.db`):** `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- **Runtime (`D:\EduNavika\data\edunavika_runtime.db`):** `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
- **Staging (`D:\EduNavika\data\ce3b_staging.db`):** `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`
