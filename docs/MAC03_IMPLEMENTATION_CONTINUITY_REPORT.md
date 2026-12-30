# MAC03 — Implementation Continuity & Resume-Point Audit Report

**Date:** 2026-12-30  
**Project Root:** `/Volumes/D-Drive/Developer/EduNavika`  
**Reference Reports:** `docs/MAC01_MIGRATION_VERIFICATION_REPORT.md`, `docs/MAC02_CROSS_PLATFORM_HARDENING_REPORT.md`  
**Final Verdict:** **`WINDOWS SNAPSHOT RECONCILIATION REQUIRED`**

---

## 1. Current Git State

- **HEAD:** `main` @ `7d68281` (`chore: synchronize EduNavika development progress`), up to date with `origin/main`.
- **Branches:** Local `main`, `master`; remotes `origin/main`, `origin/master`, `origin/feat/longitudinal-assessment-engine`, `origin/principal-demo`.
- **Stashes:** None (`0`).
- **Substantive Tracked Changes (`30` files in `git diff --name-only`):**
  - `23` transferred Windows changes (`batch_staging_service.py`, `curriculum_retrieval.py`, `PROJECT_STATUS.md`, `ROADMAP.md`, `sprint1`/`sprint2` PYQ manifests, `ce3a`/`ed_exam_01` reports, `screenshots_ed_*`).
  - `7` `MAC-02` cross-platform hardening changes (`run_edunavika.command`, `stop_edunavika.command`, `backend/app/core/config.py`, `.env.example`, `backend/app/services/learning_copilot_service.py`, `backend/tests/test_ed_arch_01_security_hardening.py`, `frontend/package-lock.json`).
- **Untracked Files:** `PR-05.7`–`PR-05.9` modules & tests (`dataset_portability.py`, `exam_asset_registry.py`, `test_pr05_7_*`, `test_pr05_8_*`, `test_pr05_9_*`), `test_mac02_runtime_safety.py`, `scripts/sync_runtime_accounts_to_final_rc.py`, and `CE.4`–`CE.8` / `ED_*` / `K.1`–`K.3` / `L.1`–`L.1-D` / `UI_FIX_*` / `MAC01`–`MAC02` reports & JSON/screenshot artifacts.

---

## 2. Latest Verified Implementation by Workstream

| Workstream | Latest Completed Stage | Status in This Snapshot |
|---|---|---|
| **Curriculum ingestion** | `ED-CURRICULUM-02` / `ED-RC-01` / `PR-05.8` | `13/13` Std 11–12 NCERT PDFs (`1,749` sections, `1,297` manifest topics / `1,249` student-visible, `0` placeholders in v2 manifest) |
| **Textbook reconciliation** | `ED-CONTENT-02` / `PR-05.7` | `1,498` staged LCs & `3,286` regions in `ce3b_staging_work.db` / `ce3b_staging_reconstructed.db`; `0` promoted to runtime DB |
| **OCR & mathematical extraction** | `CE.2R` / `CE.3A` / `NL-03R` / `CE.5R` | `RapidOCR` + `RapidLaTeXOCR` + `pypdfium2` fallback verified on macOS (`pymupdf` also present without Windows AppControl blocks) |
| **RAG & grounded explanations** | `NL-FINALIZE` / `Sprint 6` / `PR-05.8` / `MAC-02` | `NumpyVectorStore` + `RAGEvidenceGate` + `CurriculumRetrievalService.search_grounded` + `LearningCopilotService` (Ollama `qwen2.5:0.5b` + honest abstention) |
| **Adaptive learning** | `ED-CORE-01` / `ED-ADAPT-01` / `CE.8` | `LearningNavigatorService` + `AdaptiveRevisionDecisionEngine` (`HEURISTIC_ONLY` active in prod) |
| **Knowledge decay prediction** | `ED-ML-02` / `ED-ML-03` / `CE.8` | `8` `.joblib` models (ASSISTments LightGBM/XGBoost) + gated `research_adaptive.py` (`ENABLE_RESEARCH_ADAPTIVE_API=False`); `0` domain learner rows |
| **Competitive examinations** | `CE.4R` / `CE.5R` / `PR-05.9` | `77` unique PDFs (`2007–2026`), `exam_asset_registry.py`, `map_text_hybrid` (`71.66%` NEET 2021 candidate mapping) |
| **CBT assessment engine** | `CE.7` / `ED-EXAM-01` | All `6` modes (`SINGLE_CHAPTER`, `COMBINED_CHAPTERS`, `FULL_SUBJECT`, `FULL_MOCK`, `WEAK_CONCEPT`, `PYQ`) + `+4/-1` & JEE Adv partial credit |
| **Student & teacher portals** | `ED-UI-01` / `UI_FIX_01–03` / `Sprint 7–9` | Vanilla TS + Vite 6 SPA (`84/84` Vitest, `0` TS errors), Student 5-destination shell, Teacher cohorts/interventions, Reviewer panel |
| **Application security** | `ED-ARCH-01` / `MAC-02` | Fail-closed prod CORS, `ALLOW_DEV_DEMO_FIXTURES` path/symlink/PureWindowsPath guard, JWT+CSRF+RBAC (`7/7` security tests pass) |
| **Database migration** | `Sprint 10B.2F` / `K.3` | Alembic head `n0c1d2e3f4a5` (`53` ORM tables in runtime/staging; `55` tables in RC DBs with `ed_curriculum_version_log`) |
| **Release readiness** | `K.3` / `L.1-D` / `FINAL-RC` / `PR-05.9` | Engineering `READY`; Academic, Rights, & Production Publication `GATED` (`0` human-approved/rights-cleared items) |

---

## 3. Stage 1.7.x Continuity Matrix

| Check | Evidence Found in Snapshot | Present? |
|---|---|---|
| Stage 1.7.x reports (`docs/`) | `0` files matching `stage 1.7` / `1_7` | **No** |
| Stage 1.7.x scripts or tests (`scripts/`, `backend/tests/`) | `0` files | **No** |
| Chapter 13 `Oscillations` content recovery | `ce3b_staging_reconstructed.db` has `O/s.sc/c.sc/i.sc/l.sc/l.sc/a.sc/t.sc/i.sc/o.sc/n.sc/s.sc` (`topics=1, LCs=0`); `edunavika_final_rc.db` has `Oscillations` (`topics=8, LCs=0`) | **No** |
| Physics Ch 12 (`Kinetic Theory`) & Ch 14 (`Waves`) boundary corrections | `ce3b_staging_reconstructed.db` still contains `/i.sc` small-caps titles (`K/i.sc/n.sc/e.sc/t.sc/i.sc/c.sc T/h.sc/e.sc/o.sc/r.sc/y.sc`, `W /a.sc/v.sc/e.sc/s.sc`); no Stage 1.7.x boundary patch present | **No** |
| Subsequent Stage 1.7.x retrieval & content-quality evaluations | None present beyond `ED-CONTENT-04` / `CE.5R` / `PR-05.8` | **No** |
| Database promotion occurred on runtime DB? | `data/edunavika_runtime.db` has `624` topics, `0` LCs, `0` MCQs | **No** |

---

## 4. Database Provenance and Runtime Selection

| Category | Database Path | State / Provenance |
|---|---|---|
| **Configured Default Runtime DB** | `data/edunavika_runtime.db` (`.env` `DATABASE_URL`) | `n0c1d2e3f4a5`, `53` tables, `7` users, `624` topics, `0` LCs, `0` MCQs (`+32 KB` SHM, `0 B` WAL) |
| **Protected Historical Asset** | `edunavika.db` | `e025394444f5`, `21` tables, `1,034` users, `80` Std 10 MCQs (`+32 KB` SHM, `0 B` WAL) |
| **Protected Staging DBs** | `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`, `data/recovery/validated/nl_validate/ce3b_staging_work.db` | `n0c1d2e3f4a5`, `53` tables, `13` vols, `3,286` regions, `1,498` LCs (`0` users) |
| **MAC-02 Smoke Test DB (Disposable)** | `/tmp/.../edunavika_mac02_smoke.db` (cloned from `data/demo/edunavika_final_rc.db`) | Temporary copy deleted after test; originals untouched |
| **Release Candidate DB** | `data/demo/edunavika_final_rc.db` | `n0c1d2e3f4a5`, `55` tables, `7` users, `1,297` topics (`1,249` visible), `47` LCs, `137` DRAFT MCQs (`+32 KB` SHM, `181,312 B` WAL) |
| **Other Demo / Staging DBs** | `data/demo/*.db` (`15` files), `data/staging/*.db` (`4` files) | Isolated `ED-CONTENT`/`ED-CURRICULUM`/`CE.6–8`/`K.1`/`UI_FIX` runs |
| **Backup Artifacts (`backups/`)** | `edunavika_runtime_pre_nl02.db`, `edunavika_runtime_pre_nl03_20261224.db`, `edunavika_runtime_pre_seed.db`, `nl02_disposable_restoration.db`, `milestone_4_pre_migration/edunavika_pre_m4.db`, `mac02_pre_normalization.patch` | Preserved intact |

- **Safest Database Candidate for Subsequent Development:** Clone **`data/demo/edunavika_final_rc.db`** (via `sqlite3.Connection.backup()` or copying `.db` + `-wal` + `-shm` into a fresh disposable path under `data/demo/` or `/tmp`), keeping `edunavika.db`, `data/edunavika_runtime.db`, and both `ce3b_staging_*.db` files strictly read-only/protected.

---

## 5. Potentially Missing Windows Changes

Because this MacBook snapshot ends cleanly at **`PR-05.9` / `FINAL-RC` (`2026-12-29`)**, any Windows work performed **after** `PR-05.9` — specifically any **`Stage 1.7.x`** workstream (Chapter 13 Oscillations recovery, Physics Ch 12 & Ch 14 boundary corrections, and subsequent retrieval/content-quality evaluations) — is **not present** in this snapshot. It must be verified on the Windows machine (or another branch/folder) before proceeding so no prior work is lost or duplicated.

---

## 6. Remaining Technical Blockers

| Item | Classification | Notes |
|---|---|---|
| Missing `Stage 1.7.x` artifacts vs `PR-05.9` baseline | **Blocking current development** *(requires reconciliation)* | Confirm whether `Stage 1.7.x` exists on Windows before resuming |
| `6` dev-only `npm audit` advisories (`vitest <=4.1.10`, `tinypool`, `vite`, `@vitest/mocker`, `esbuild`, `vite-node`) | **Requires owner decision** | `0` prod exposure; fix requires breaking major upgrade to `vitest@4.1.12` |
| `0` human-reviewed / rights-cleared LCs & MCQs; historical exam keys & `pymupdf` AGPL check | **Blocking production release** | Academic/IP gate from `PR-05.9` / `L.1-D` |
| Educational AI model-quality validation (`qwen2.5:0.5b` / `gemma3:4b` / `ASSISTments` ML) | **Blocking production release** | Smoke connectivity verified; domain ML/LLM pedagogical validation remains `NOT_READY` |
| Windows `.bat` launcher (`stop_edunavika.bat` kills by port without PID command check; `run_edunavika.bat` line 111 DB mismatch) | **Non-blocking technical debt** | Affects Windows only; macOS `.command` scripts hardened in `MAC-02` |
| Optional `llama-cpp-python` (`llama_cpp`) for direct GGUF inference | **Non-blocking technical debt** | Ollama `qwen2.5:0.5b` is operational; install only if offline non-Ollama GGUF is needed |
| Uncommitted `PR-05.7`–`PR-05.9` + `MAC-02` working tree (`30` modified + untracked files) | **Requires owner decision** | Ready to be staged/committed cleanly with `.gitattributes` |

---

## 7. Existing Completed Functionalities

- Std 11–12 Science scope lock (`ProductScopePolicy`), JWT+CSRF+RBAC auth, Student/Teacher/Reviewer portals (`84/84` Vitest, `0` TS errors).
- `1,749`-section curriculum hierarchy (`1,249` student-visible topics, `0` placeholders in `FINAL-RC`), `47` LCs + `137` DRAFT MCQs in `edunavika_final_rc.db`.
- All `6` CBT exam modes (`+4/-1` & JEE Adv partial credit), Mistake Notebook, Study Planner, Learning Navigator, and grounded AI Copilot (`Ollama qwen2.5:0.5b` + `INSUFFICIENT_APPROVED_EVIDENCE` abstention).
- `77`-PDF competitive corpus registry (`2007–2026`), `RapidOCR` + `RapidLaTeXOCR`, `NumpyVectorStore` + `RAGEvidenceGate`, and `8` ASSISTments `.joblib` research models (gated behind `ENABLE_RESEARCH_ADAPTIVE_API=False`).

## 8. Pending Functionalities

- Reconcile or implement `Stage 1.7.x` (Physics Ch 12/13/14 small-caps/boundary/Oscillations recovery & retrieval/quality evaluation).
- Human academic review & rights clearance for the `47` LCs, `137` draft MCQs, and `120`-item research bank (`L1D_ACADEMIC_REVIEW_WORKBOOK.md`).
- Controlled promotion to runtime DB / PostgreSQL `17` (`K.3` production deployment) and domain longitudinal data collection (`ED-CORE-01`/`02`).

---

## 9. Recommended Next Implementation Stage

1. **Owner Check:** Confirm whether `Stage 1.7.x` exists in another Windows directory/branch. If yes, import/merge it first; if no, proceed cleanly from **`PR-05.9` / `FINAL-RC`**.
2. **Clean Git Checkpoint:** Commit the verified `PR-05.7`–`PR-05.9` and `MAC-02` changes (with `.gitattributes`) before starting new feature/ingestion work.
3. **Next Technical Stage:** Execute `Stage 1.7.x` (Oscillations & Physics Ch 12–14 staging/retrieval quality recovery on a disposable clone) or proceed to **Academic Review & Rights Clearance** (`L.1-D` / `PR-05.9`).

---

## 10. Exact Evidence Supporting the Resume Decision

- `git log -n 1`: `7d68281` (`main`, `2026-12-29` `PR-05.9` baseline).
- `grep -rniE "stage.?1\.7|1_7"` across `docs/`, `scripts/`, `backend/`: `0` Stage 1.7.x implementation/report matches.
- Disposable SQLite inspection:
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: Ch 12 `K/i.sc/n.sc/e.sc/t.sc/i.sc/c.sc T/h.sc/e.sc/o.sc/r.sc/y.sc`, Ch 13 `O/s.sc/c.sc/i.sc/l.sc/l.sc/a.sc/t.sc/i.sc/o.sc/n.sc/s.sc` (`topics=1, LCs=0`), Ch 14 `W /a.sc/v.sc/e.sc/s.sc`.
  - `data/demo/edunavika_final_rc.db`: Ch 13 `Oscillations` (`topics=8, LCs=0`).
  - `data/edunavika_runtime.db`: `624` topics, `0` LCs, `0` MCQs (`0` promotions executed).
