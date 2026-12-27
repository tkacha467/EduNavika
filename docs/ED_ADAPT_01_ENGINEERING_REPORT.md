# ED-ADAPT-01 Adaptive Revision Decision Engine & Research Integration Report

**Project:** EduNavika (`D:\EduNavika`, branch `feat/longitudinal-assessment-engine`, commit `6d7915d`)  
**Environment:** Python `3.11.9` (`.venv`), `pip check` exit `0`, Node/Vitest/Vite

---

## 1. Architecture & Optional Dependency Boundary
- **Lazy PDF Boundary:** Created [optional_deps.py](file:///D:/EduNavika/backend/app/core/optional_deps.py) (`require_pymupdf()` raising `PdfDependencyUnavailableError`) and updated `pyq_processing_engine.py` and `competitive_paper_parser.py`. This restored `backend.app.main` import and `conftest.py`-based pytest collection cleanly without bypassing Windows Smart App Control.
- **Adaptive Decision Engine:** Implemented [adaptive_revision_engine.py](file:///D:/EduNavika/backend/app/domain/prediction/adaptive_revision_engine.py) with `HEURISTIC_ONLY` (production default), `RESEARCH_SHADOW`, `RESEARCH_SIMULATION`, and `MODEL_UNAVAILABLE` modes, consistent 7-horizon feature evolution, abstention guards, 4-policy comparison, and native TreeSHAP explanations (fixing XGBoost `get_booster().predict(..., pred_contribs=True)` in `research_inference_service.py`).
- **Gated API & Isolated Dashboard:** Added [research_adaptive.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/research_adaptive.py) (`ENABLE_RESEARCH_ADAPTIVE_API = False` by default, restricted to `ADMIN`/`REVIEWER`) and [ResearchAdaptiveDashboard.ts](file:///D:/EduNavika/frontend/src/features/research/ResearchAdaptiveDashboard.ts) on `teacher/research-adaptive` (isolated from active student routes).

---

## 2. Offline Policy Evaluation & Reproducibility Reconciliation
- **500-Replicate Bootstrap (Protocol B `n=63,656`):** `XGBoost - LightGBM` `ΔROC-AUC = +0.0005` (`95% CI [-0.0001, 0.0011]`); `XGBoost - LR` `ΔROC-AUC = +0.0088` (`95% CI [0.0070, 0.0106]`).
- **Offline Policy Eval (`n=1,000`, `threshold=0.35`):** `93.8%` applicability, `6.2%` abstention, `38.27%` threshold-crossing rate, `25.16%` already high risk (`observed incorrect = 0.4195` vs `0.2436` when not high), `1.649 ms/decision`.
- **Scientific Reconciliation:** Observational confounding analysis shows association rather than proof of causality; non-significant `XGBoost vs LightGBM` difference does not establish equivalence; marginal conformal coverage (`0.9047`) is a benchmark property, not an individual interval guarantee; offline curves are conditional risk estimates, not validated forgetting trajectories; deep learning comparison remains **deferred**.

---

## 3. Verification & Database Protection
- **Backend Targeted Suite:** `38 passed, 0 failed` (`23.61s`, full `conftest.py` enabled) across `test_ed_adapt_01_engine_and_api.py`, `test_ed_ml_03_scientific_validation.py`, `test_ed_ml_02_temporal_retention.py`, `test_ed_core_02_research_pipeline.py`, `test_learning_events.py`, `test_learning_event_telemetry.py`, and `test_pr03*`. Historical full-backend `731 passed, 95 failed, 20 skipped` backlog preserved.
- **Frontend:** `npx tsc --noEmit` (`0` errors), Vitest **`15` files / `84` tests passed**, `npm run build` (`vite build`) passed.
- **Protected DBs:** `edunavika.db` (`aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`) and `data/edunavika_runtime.db` (`ee75e6aa414411403ee0f8f199a2860d97c2df369acbab29bb33097fe083a12b`, `integrity_check = ok`, `0` FK violations, `106` chapters, `624` topics, `0` MCQs/LCs) untouched.
