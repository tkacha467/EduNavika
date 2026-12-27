# EduNavika Production Release Gates

| Gate | Current Status | Blocking Requirement |
|---|---|---|
| Software Integration & Browser E2E | **PASS (RC)** | Isolated RC verified (`42/42` `ED-*` backend, `84/84` Vitest, live `msedge` E2E `0` errors) |
| Curriculum Semantic Completeness | **PARTIAL** | `1,249` student-visible semantic topics, `0` placeholders; `48` unmapped legacy slots retired |
| Human Academic Approval | **BLOCKED** | `0` human-approved LCs/MCQs; requires subject-matter expert review in Reviewer Workspace |
| Publication Rights Clearance | **BLOCKED** | GSSTB textbooks `RESTRICTED_INTERNAL_PROCESSING_ONLY`; NEET 2021 `publish_permission=FORBIDDEN` |
| Live Curriculum Migration | **BLOCKED** | Requires explicit project-owner approval after academic sign-off |
| Production ML Activation | **BLOCKED** | Remains `HEURISTIC_ONLY`; requires prospective Std 11–12 learner validation |
| Backend Full-Suite Debt | **PARTIAL** | `96` historical failures + `8` Windows AppControl PyMuPDF files remain |
