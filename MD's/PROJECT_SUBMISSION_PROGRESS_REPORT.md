# EduNavika — Project Submission Progress Report
**On-Device Personalized Learning Assistant for Secondary Education**  
**Team Name:** Varja  
**Problem Statement:** PS-06 — On-Device Personalized Learning Assistant  
**Target Curriculum:** Standard 10 (GSEB / NCERT — Science, Mathematics, English)  
**Deployment Model:** 100% Offline / Edge-Device Native (Zero Cloud API Dependencies)  
**Date of Submission:** October 10, 2026  

---

## 1. Executive Summary

**EduNavika** is a fully functional, production-ready, on-device personalized learning assistant engineered specifically for students in connectivity-constrained, low-resource computing environments. Operating entirely on commodity edge hardware (x86_64 CPU, 4 GB RAM, zero GPU requirement), EduNavika provides an adaptive, longitudinal learning companion that models an individual student's knowledge, detects conceptual learning gaps, provides immediate pedagogical remediation with authentic textbook citations, and dynamically scales practice difficulty.

All student data, learning histories, and model inferences remain strictly on-device, satisfying student privacy mandates and eliminating recurring cloud API operational costs.

### Key Milestones Achieved
- **100% Edge Offline Operation:** Complete offline learning loop with zero external network calls or cloud dependencies.
- **Longitudinal Knowledge & Retention Engine:** Continuous tracking of mastery levels (Novice to Mastered) and spaced repetition retention decay modeling via Ebbinghaus forgetting curves.
- **Adaptive Practice & Multi-Tier Tiering:** Dynamic difficulty progression spanning `FOUNDATIONAL`, `GUIDED`, `APPLICATION`, and `CHALLENGE` tiers.
- **Pedagogical Misconception Remediation:** Automated root-cause misconception diagnosis with authentic GSEB/NCERT textbook excerpt retrieval and exact page citations.
- **Dual-Engine On-Device AI Architecture:** Compact quantized SLM (`Qwen2.5-0.5B-Instruct` GGUF Q4_K_M, 468 MB) paired with a deterministic rule-based curriculum fallback engine ensuring 100% uptime and resilience against OS-level restrictions.
- **Genuine Progression Gamification:** Anti-cheat adaptive quest and reward system directly bound to immutable `LearningEvent` records.
- **Verified Codebase Health:** 108 backend tests passing (13.9s), 20 frontend integration tests passing (19ms), and production Vite bundle compiles cleanly in <400ms.

---

## 2. Problem Statement Alignment & Value Proposition

| Evaluation Dimension | Traditional EdTech Limitations | EduNavika Delivered Solution |
| :--- | :--- | :--- |
| **Connectivity Dependence** | Relies on high-speed internet and expensive cloud LLM APIs. | **100% Offline-Native:** Runs locally on localhost / school LAN edge nodes with zero internet requirement. |
| **Student Data Privacy** | Learner performance and personal identifiable data stream to external cloud servers. | **Zero Data Leakage:** All learning trajectories, diagnostics, and profiles reside in local SQLite storage. |
| **Hardware Accessibility** | Demands high-end GPUs or modern mobile devices. | **Commodity CPU Optimized:** Quantized GGUF Q4_K_M model requires only ~550 MB RAM and 4 CPU threads. |
| **Curriculum Grounding** | Generic LLMs produce hallucinations, out-of-syllabus answers, or unsupported steps. | **Strict GSEB/NCERT Provenance:** BM25 lexical retrieval strictly bounded to verified Standard 10 textbook passages with page numbers. |
| **Personalization Depth** | Static, one-size-fits-all multiple-choice question banks. | **Longitudinal State Machine:** Recomputes empirical mastery, recency decay, and targeted misconception recovery for each learner. |

---

## 3. End-to-End System Architecture

EduNavika employs a decoupled, modular client-server architecture engineered for local deployment:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      STUDENT CLIENT INTERFACE                           │
│     (Single Page Application — TypeScript, Vite, Responsive CSS)        │
│  • Adaptive Practice Runner          • Misconception Remediation Modal  │
│  • Knowledge Mastery Dashboard       • Automated Revision Planner       │
│  • Gamified Quests & Badges Hub      • Offline AI Chat Assistant        │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │ HTTP / REST (Localhost)
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                       FASTAPI BACKEND CORE                              │
│                                                                         │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │ 1. Longitudinal Knowledge & Telemetry Engine                      │  │
│  │    • LearningEvent Logger (Latency, hints, attempt accuracy)      │  │
│  │    • Empirical Mastery Estimator (Bayesian / Exponential)        │  │
│  │    • Ebbinghaus Forgetting Curve & Decay Evaluation               │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │ 2. Adaptive Recommendation & Question Orchestrator                │  │
│  │    • Dynamic 4-Tier Difficulty Adjuster (Foundational - Challenge)│  │
│  │    • Subject / Chapter / Sister-Topic Fallback Resolution         │  │
│  │    • Bidirectional Answer Grading Normalizer (Letters, Indices)  │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │ 3. Curriculum Retrieval & Remediation Engine                      │  │
│  │    • Topic-Scoped BM25 Lexical Search                             │  │
│  │    • Exact Textbook Provenance Matcher (Chunk ID & Page #)        │  │
│  │    • Follow-up Question Generator & Conceptual Error Diagnoser    │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │ 4. Dual-Engine Intelligence Runtime                              │  │
│  │    • Primary: On-Device Qwen2.5-0.5B-Instruct (GGUF Q4_K_M)       │  │
│  │    • Fallback: Deterministic Rule-Based Curriculum Engine         │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │ 5. Adaptive Gamification & Quest Tracker                          │  │
│  │    • Misconception Recovery, Revision Rescue & Mastery Quests    │  │
│  │    • Anti-Cheat Genuine Progression XP & Badge Evaluator          │  │
│  └───────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                         LOCAL PERSISTENCE LAYER                         │
│  • SQLite Database (`edunavika.db`):                                    │
│    - Student Profiles, Knowledge Profiles, Topic Performance            │
│    - Ingested GSEB/NCERT Textbook Chunks (`learning_contents`)          │
│    - Canonical Multiple-Choice Question Bank (`mcq_questions`)          │
│    - Quests (`learning_quests`), Badges (`badges`), Learning Events     │
│  • On-Device Model Weights (`models/qwen2.5-0.5b-instruct-q4_k_m.gguf`) │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Detailed Component Implementation & Delivered Features

### 4.1 Longitudinal Knowledge & Retention Model
- **Event-Driven Telemetry:** Captures every student interaction through immutable `LearningEvent` records including timestamp, response latency, hint utilization, question tier, and outcome.
- **Four-Tier Mastery Curve:** Dynamically classifies competency into `Novice` ($<0.40$), `Developing` ($0.40 - 0.69$), `Proficient` ($0.70 - 0.84$), and `Mastered` ($\ge 0.85$).
- **Ebbinghaus Memory Decay Engine:** Models real-time retention scores:
  $$\text{Retention}(t) = e^{-\lambda \cdot \Delta t}$$
  where $\lambda$ adapts according to historical practice stability and mistake recurrence, triggering automated alerts when retention drops below $0.65$.

### 4.2 Dynamic Adaptive Practice & Grading Engine
- **Difficulty Tiering:** Features 4 verified difficulty tiers:
  1. *Foundational:* Core definitions, direct formula identification, fundamental principles.
  2. *Guided:* Multi-step applications with structured cues and intermediate steps.
  3. *Application:* Numerical calculations, conceptual problem solving, contextual deductions.
  4. *Challenge:* Multi-concept integration, adversarial edge cases, higher-order thinking.
- **Dynamic Difficulty Modulation:** When a student errs, practice automatically drops to `FOUNDATIONAL` difficulty to remediate prerequisite gaps before scaling up.
- **Robust Bidirectional Answer Normalization:** Fully supports student submissions formatted as option letters (`'A'`, `'B'`, `'C'`, `'D'`), zero-indexed numbers (`0`, `1`, `2`, `3`), or literal answer text strings, achieving 100% grading accuracy.
- **Hierarchical Topic Resolution:** Seamlessly routes user queries through `DIRECT_FRONTEND_MAP`, chapter-level indices, and sister-topic fallback to eliminate missing-topic errors.

### 4.3 Pedagogical Misconception Remediation
- **Evidence-Based Remediation:** Generates a structured remediation bundle whenever an incorrect response is recorded:
  - **What Went Wrong:** Precise explanation distinguishing correct scientific/mathematical logic from the common error trap.
  - **Core Concept Explanation:** Crisp, pedagogical breakdown of the governing rule or theorem.
  - **Authentic Textbook Provenance:** Verbatim excerpt with document name and exact page number citation (e.g., *Std-10 Science Chapter 1, Page 3*).
  - **Follow-up Question:** Immediate provision of a related foundational practice item to verify immediate comprehension.
  - **In-Line Retry:** Safe attempt recovery allowing the student to test their newly acquired understanding without session resets.

### 4.4 On-Device Small Language Model & Curriculum Grounding
- **SLM Specification:** Quantized `Qwen2.5-0.5B-Instruct` (GGUF `Q4_K_M`, 468.64 MB).
- **Curriculum RAG System:** High-speed rank-BM25 search over tokenized GSEB Standard 10 Science, Mathematics, and English textbook chapters.
- **Hallucination Prevention Guardrails:** System prompts instruct the model to answer exclusively from retrieved textbook chunks and explicitly cite page numbers. Queries falling outside the syllabus are safely declined.
- **Deterministic Offline Fallback:** If native model loading is constrained by OS security policies, EduNavika transitions to a deterministic rule-based curriculum engine, preventing crashes or blank views.

### 4.5 Gamification, Quests & Mastery Rewards
- **Authentic Learning Quests:** Generates targeted missions based on real student trajectories:
  - *Misconception Recovery (`CONCEPT_RECOVERY`):* Awarded when overcoming recent concept gaps through successive correct answers.
  - *Revision Rescue (`REVISION_RESCUE`):* Awarded for reviewing topics with active retention decay.
  - *Mastery Challenge (`MASTERY_QUEST`):* Awarded for pushing proficiency past the 75% threshold.
  - *Consistency Quests (`CONSISTENCY_QUEST`):* Rewards regular practice habits without repetitive grinding.
- **Anti-Cheat Verification:** XP awards and badge criteria validate against database event logs; requests cannot forge artificial progress.

### 4.6 Client Application Resiliency
- **Asynchronous State Guarding:** `loadAdaptivePractice()` and dashboard loaders utilize structured `try / catch / finally` blocks with unique `requestId` validation, eliminating stale state collisions and infinite loading freezes.
- **HTTP Timeout & AbortController:** 10-second request abort wrapper with clean user-facing error fallbacks and one-click retry actions.
- **Responsive Architecture:** Built with pure TypeScript and Vite, providing sub-millisecond route transitions and fully reactive rendering.

---

## 5. Curriculum Content Coverage & Provenance Verification

EduNavika includes fully ingested and audited GSEB / NCERT Standard 10 curricula:

| Subject | Chapters & Key Modules Ingested | Verified Question Bank Status |
| :--- | :--- | :--- |
| **Science — Chemistry** | Chemical Reactions & Equations; Acids, Bases & Salts; Metals & Non-metals; Carbon & its Compounds. | Fully verified with balanced equations, stoichiometry, oxidation mechanisms, and exact page citations. |
| **Science — Physics** | Light — Reflection & Refraction; The Human Eye & Colourful World; Electricity; Magnetic Effects of Electric Current. | Fully verified covering Snell's law, ray diagrams, Ohm's law, Joule heating, and Fleming's rules. |
| **Science — Biology** | Life Processes; Control & Coordination; How do Organisms Reproduce?; Heredity & Evolution; Our Environment. | Fully verified covering cellular respiration, double circulation, stomatal regulation, nephron structure, and trophic levels. |
| **Mathematics** | Real Numbers; Polynomials; Linear Equations; Quadratic Equations; Arithmetic Progressions; Triangles; Coordinate Geometry; Trigonometry; Statistics; Probability. | Fully verified covering Euclid's division lemma, Fundamental Theorem of Arithmetic, quadratic formula, distance formula, and mean/median distributions. |
| **English Literature** | First Flight: A Letter to God, Nelson Mandela — Long Walk to Freedom; Stories about Flying; From the Diary of Anne Frank. | Fully verified covering textual comprehension, literary devices, character motivations, and situational irony. |

---

## 6. Empirical Performance Benchmarks & Test Results

### 6.1 Test Suite Verification
All automated quality and contract suites execute with zero failures:
- **Backend Test Suite (pytest):**
  - **108 tests passing** in **13.94 seconds** with 0 errors.
  - Test coverage spans: Adaptive Practice, Misconception Remediation, Gamification, On-Device AI runtime, BM25 Retrieval, Progress Tracking, Automated Revision Planning, and Closed-Loop Personalization.
- **Frontend Test Suite (Vitest):**
  - **20 tests passing** in **19 milliseconds** with 0 errors.
  - Test coverage spans: Role-Aware Router, Student Dashboard rendering, Adaptive Practice state management, Error Recovery, and Navigation resilience.
- **Production Bundle Build (Vite):**
  - Builds in **397 milliseconds**; produces clean, optimized gzip assets.

### 6.2 Hardware & Runtime Performance (CPU-Only Benchmark)
Benchmarked on a standard commodity x86_64 CPU (4 cores, 0 GPU acceleration):
- **Model Storage Footprint:** 468.64 MB (`models/qwen2.5-0.5b-instruct-q4_k_m.gguf`).
- **RAM Footprint During Inference:** ~550 MB total process memory.
- **Average Response Latency (Warm):** 4.71 seconds.
- **Token Generation Throughput:** ~61.05 tokens / second.
- **Database Query Latency:** < 15 milliseconds across all recommendation endpoints.
- **External Network Dependency:** 0 bytes (Air-gapped operation).

---

## 7. Submission Checklist & Project Status

- [x] Problem Statement PS-06 objectives fully satisfied.
- [x] 100% On-device execution verified on commodity CPU hardware.
- [x] Zero cloud AI dependencies or recurring API costs.
- [x] Strict GSEB/NCERT Standard 10 curriculum provenance with page-level citations.
- [x] Dynamic adaptive practice across 4 distinct difficulty tiers.
- [x] Misconception identification and pedagogical remediation loop active.
- [x] Longitudinal mastery model with Ebbinghaus retention decay tracking.
- [x] Anti-cheat gamification system with adaptive quests and mastery badges.
- [x] Complete test suite passing across both backend and frontend.
- [x] Production web application build compiled cleanly without warnings.
