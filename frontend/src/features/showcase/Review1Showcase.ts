// Dedicated Read-Only Review 1 Project Showcase (Non-PII, Academic Demonstration)
import { icon } from '../../utils/icons';
import { isAuthenticated, getRole } from '../../services/authService';
import { navigate } from '../../routes/router';

export function renderReview1Showcase(): string {
  const authed = isAuthenticated();
  const backLabel = authed ? 'Back to Workspace' : 'Back to Landing Page';

  return `
<div class="r1-wrap" id="review1Showcase">
  <div class="flex justify-between items-center mb-4 wrap gap-2">
    <div class="flex items-center gap-2">
      <span class="badge teal">Read-Only Academic Demonstration</span>
      <span class="badge grey">M.Sc. Data Science · IDP Review 1</span>
    </div>
    <div class="flex gap-2">
      <button type="button" class="btn btn-sm" id="btnR1Back">${icon('arrowLeft')} ${backLabel}</button>
      ${!authed ? `<button type="button" class="btn btn-sm btn-primary" id="btnR1Login">Sign In to Live Portal</button>` : ''}
    </div>
  </div>

  <div class="r1-banner">
    <h1>EduNavika — Review 1 Technical &amp; Research Showcase</h1>
    <p>
      Curriculum-grounded adaptive learning, server-authoritative Computer-Based Testing (CBT), and longitudinal
      knowledge-retention platform for Class 11–12 Science, JEE Main, JEE Advanced, and NEET UG.
    </p>
  </div>

  <!-- 1. Project Overview -->
  <section class="r1-sec">
    <h2>1. Project Overview</h2>
    <p class="body mb-3">
      <b>Problem Statement:</b> Static question banks and generic LMS tools measure one-time test scores without
      distinguishing short-term cramming from durable long-term retention across multi-week exam preparation.
    </p>
    <div class="grid g-3">
      <div class="landing-card">
        <h3>Product Vision</h3>
        <p>Unify textbook-grounded curriculum, immutable telemetry, CBT assessment, and spaced revision in an offline-capable platform.</p>
      </div>
      <div class="landing-card">
        <h3>Core Objectives</h3>
        <p>Track learning events longitudinally, detect post-delay accuracy drops (&ge; 7 days), and enforce strict exam &amp; security boundaries.</p>
      </div>
      <div class="landing-card">
        <h3>Examination Scope</h3>
        <p>Class 11–12 Science foundation aligned with JEE Main (PCM), JEE Advanced (PCM), and NEET UG (PCB) modules.</p>
      </div>
    </div>
  </section>

  <!-- 2. System Architecture -->
  <section class="r1-sec">
    <h2>2. System Architecture</h2>
    <p class="body mb-2">Layered request, domain-engine, security, and persistence flow:</p>
    <div class="r1-flow" aria-label="System Architecture Flow">
      <div class="r1-node">TypeScript + Vite SPA (Pure DOM)</div>
      <span class="r1-arrow">&rarr;</span>
      <div class="r1-node">FastAPI REST API (15 Routers)</div>
      <span class="r1-arrow">&rarr;</span>
      <div class="r1-node teal">Application Services &amp; Security Guards</div>
      <span class="r1-arrow">&rarr;</span>
      <div class="r1-node">SQLAlchemy 2.x ORM</div>
      <span class="r1-arrow">&rarr;</span>
      <div class="r1-node">SQLite (Dev) / PostgreSQL (Prod)</div>
    </div>
    <ul class="tiny mt-3" style="line-height:1.8;padding-left:18px;color:var(--text-2)">
      <li><b>Learning &amp; Adaptive Module:</b> <code>KnowledgeModelService</code>, <code>AdaptivePracticeService</code>, <code>RecommendationEngineService</code>, <code>LongitudinalDecayDetector</code>.</li>
      <li><b>Assessment Module:</b> Server-authoritative timed CBT sessions (<code>CompetitiveAssessmentService</code>) with exam-specific marking (+4/-1, +3/-1 partial credit).</li>
      <li><b>Security Module:</b> 15-min HS256 JWTs bound to <code>AuthSession</code> + <code>token_version</code>, HttpOnly refresh rotation, session-bound CSRF, horizontal IDOR checks, and RBAC.</li>
      <li><b>Retrieval &amp; Explanation Module:</b> Hybrid BM25 + FAISS + RRF retrieval and deterministic textbook-grounded explanations (local GGUF SLM inactive fallback).</li>
    </ul>
  </section>

  <!-- 3. Technology Stack -->
  <section class="r1-sec">
    <h2>3. Technology Stack</h2>
    <div class="r1-table-wrap">
      <table class="tbl">
        <thead><tr><th>Layer</th><th>Technology</th><th>Architectural Rationale</th></tr></thead>
        <tbody>
          <tr><td><b>Frontend</b></td><td>TypeScript 5.7, Vite 6, Pure DOM CSS</td><td>Zero framework overhead, fast offline-friendly bundle, deterministic DOM control.</td></tr>
          <tr><td><b>Backend API</b></td><td>Python 3.11, FastAPI, Pydantic v2</td><td>High-performance typed REST contracts with OpenAPI validation.</td></tr>
          <tr><td><b>Persistence</b></td><td>SQLAlchemy 2.x, Alembic, SQLite / PostgreSQL</td><td>Transactional integrity, reversible migrations (single head), portable local/prod DB.</td></tr>
          <tr><td><b>Security</b></td><td>Passlib bcrypt, python-jose HS256, CSRF</td><td>OWASP-aligned session binding, atomic refresh rotation, and role isolation.</td></tr>
          <tr><td><b>Math &amp; Retrieval</b></td><td>SymPy, ANTLR4, PyMuPDF, RapidOCR, BM25, FAISS</td><td>Symbolic math equivalence checks and hybrid textbook retrieval.</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <!-- 4. Data Pipeline -->
  <section class="r1-sec">
    <h2>4. Data &amp; Intelligence Pipeline</h2>
    <div class="r1-flow" aria-label="Data Pipeline Flow">
      <div class="r1-node">Student Activity</div>
      <span class="r1-arrow">&rarr;</span>
      <div class="r1-node">Immutable LearningEvents</div>
      <span class="r1-arrow">&rarr;</span>
      <div class="r1-node teal">PointInTimeFeatureExtractor (&le; cutoff)</div>
      <span class="r1-arrow">&rarr;</span>
      <div class="r1-node">Rule-Based Mastery &amp; Decay</div>
      <span class="r1-arrow">&rarr;</span>
      <div class="r1-node">Spaced Revision Queue</div>
    </div>
    <p class="tiny mt-3" style="color:var(--text-2);line-height:1.6">
      <b>Important Distinction:</b> Current mastery tiering (<code>UNASSESSED</code> to <code>MASTERED</code>), decay detection
      (<code>gap_days &ge; 7.0</code>, baseline &ge; 70%, post-delay &le; 60%, latency spike &ge; 2.0x), and 7-factor evidence strength
      (<code>WEAK</code>/<code>MODERATE</code>/<code>STRONG</code>) are <b>deterministic rule-based heuristics</b>. Supervised ML forgetting-probability
      models are planned once multi-week longitudinal cohort labels are collected.
    </p>
  </section>

  <!-- 5. Research Roadmap -->
  <section class="r1-sec">
    <h2>5. Research Roadmap — Proposed Five-Round Assessment Protocol</h2>
    <p class="tiny mb-3" style="color:var(--text-2)">
      Status: <b>Planned Research Architecture</b> (mapped to existing <code>EventType</code> telemetry primitives; dedicated 5-round controller not yet built).
    </p>
    <div class="r1-table-wrap">
      <table class="tbl">
        <thead><tr><th>Round</th><th>Stage</th><th>Target Telemetry</th><th>Pedagogical Purpose</th></tr></thead>
        <tbody>
          <tr><td><b>Round 1</b></td><td>Diagnostic Baseline</td><td><code>MCQ_ATTEMPT</code> (t0)</td><td>Establish prior topic familiarity before study.</td></tr>
          <tr><td><b>Round 2</b></td><td>Guided Practice</td><td><code>PRACTICE</code> (t0 + hours)</td><td>Capture formative accuracy, hint usage, and latency.</td></tr>
          <tr><td><b>Round 3</b></td><td>Immediate Assessment</td><td><code>PRACTICE / LEARN</code> (~1d)</td><td>Verify short-term acquisition post-study.</td></tr>
          <tr><td><b>Round 4</b></td><td>Delayed Recall</td><td><code>REVISION</code> (&Delta;t &ge; 7d)</td><td>Measure retention drop vs. fragile cramming.</td></tr>
          <tr><td><b>Round 5</b></td><td>Consolidation Assessment</td><td><code>REVIEW / REVISION</code> (&Delta;t &ge; 21d)</td><td>Confirm durable long-term mastery stability.</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <!-- 6. Implementation Progress -->
  <section class="r1-sec">
    <h2>6. Implementation Progress (Audit-Verified)</h2>
    <div class="r1-table-wrap">
      <table class="tbl">
        <thead><tr><th>Subsystem</th><th>Status</th><th>Evidence Summary</th></tr></thead>
        <tbody>
          <tr><td>Auth, JWT Session Binding, CSRF, IDOR &amp; Authoring RBAC</td><td><span class="badge green">Implemented</span></td><td>Hardened across Phases 1.1, 1.1R, 1.1S, 1.3K–1.3M; 54/54 core security tests pass.</td></tr>
          <tr><td>Curriculum Hierarchy, CBT Sessions &amp; PYQ Reviewer</td><td><span class="badge green">Implemented</span></td><td>Persistent CBT sessions, +4/-1 &amp; partial-credit scoring, Reviewer portal live.</td></tr>
          <tr><td>Rule-Based Decay Engine &amp; Point-in-Time Feature Extractor</td><td><span class="badge green">Implemented</span></td><td><code>LongitudinalDecayDetector</code>, <code>EvidenceStrengthEvaluator</code>, leakage-free extractor.</td></tr>
          <tr><td>Teacher Interventions &amp; Cohort Roster UI</td><td><span class="badge amber">Partially Implemented</span></td><td>Teacher cohort tables not yet modeled; <code>teacher_actions</code> ownership pending Phase B.</td></tr>
          <tr><td>Canonical DB Migration Alignment</td><td><span class="badge indigo">Under Verification</span></td><td>Codebase single head <code>a7b8c9d0e1f2</code> verified on disposable DBs; canonical DB pending backup + upgrade.</td></tr>
          <tr><td>ML Forgetting Model, Learning Pace &amp; 5-Round Controller</td><td><span class="badge grey">Planned</span></td><td><code>learning_pace</code> intentionally null; awaits multi-week cohort training data.</td></tr>
          <tr><td>On-Device GGUF SLM Inference</td><td><span class="badge coral">Blocked</span></td><td><code>llama_cpp</code> missing and placeholder GGUF incomplete; deterministic engine serves explanations.</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <!-- 7. Testing Evidence -->
  <section class="r1-sec">
    <h2>7. Dated Testing Evidence (Non-Inflated)</h2>
    <div class="r1-table-wrap">
      <table class="tbl">
        <thead><tr><th>Suite / Scope</th><th>Date</th><th>Exact Result</th><th>Notes</th></tr></thead>
        <tbody>
          <tr><td>Core Backend Security, Isolation, CSRF, Multi-Worker &amp; CBT Gate</td><td>2026-11-27</td><td><b>54 passed, 0 failed</b> (106.55s)</td><td>Reproduced across 2 fresh processes on disposable SQLite DBs.</td></tr>
          <tr><td>Broader Migration &amp; Legacy Endpoint Suites (Phase A.1 Audit)</td><td>2026-11-27</td><td>106 passed / 11 failed; 8 passed / 8 failed</td><td>Failures trace to outdated assertions (<code>f6a7b8c9d0e1</code>) and pre-auth legacy tests.</td></tr>
          <tr><td>Frontend TypeScript &amp; Vitest Suite</td><td>2026-11-28</td><td><code>tsc</code> 0 errors; <b>37 passed</b> (2 files)</td><td>Verified unit tests and production Vite bundle build.</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <!-- 8. Future Development & 9. Project Resources -->
  <section class="r1-sec">
    <h2>8. Future Development &amp; 9. Project Resources</h2>
    <div class="grid g-2">
      <div>
        <h4 class="mb-2">Future Enhancements</h4>
        <ul class="tiny" style="line-height:1.75;padding-left:18px;color:var(--text-2)">
          <li>Phase B security closure on teacher action ownership &amp; curriculum package export.</li>
          <li>Multi-week cohort data collection to train &amp; calibrate XGBoost / LightGBM / KT forgetting models.</li>
          <li>Teacher-cohort relational mapping, Admin approval portal, and 5-round longitudinal controller.</li>
        </ul>
      </div>
      <div>
        <h4 class="mb-2">Verified Project Resources</h4>
        <ul class="tiny" style="line-height:1.75;padding-left:18px;color:var(--text-2)">
          <li><b>GitHub Repository:</b> <a href="https://github.com/tkacha467/EduNavika" target="_blank" rel="noopener noreferrer" style="color:var(--indigo);text-decoration:underline">github.com/tkacha467/EduNavika</a></li>
          <li><b>Academic Documentation:</b> Audit, Phase A.1 Recovery, and Review 1 Transformation reports maintained in project repository <code>docs/</code>.</li>
          <li><b>Privacy Notice:</b> This showcase displays zero private student records, credentials, or internal filesystem paths.</li>
        </ul>
      </div>
    </div>
  </section>
</div>`;
}

export function bindReview1ShowcaseEvents(): void {
  document.getElementById('btnR1Back')?.addEventListener('click', () => {
    navigate(isAuthenticated() ? `${getRole()}/dashboard` : 'landing');
  });
  document.getElementById('btnR1Login')?.addEventListener('click', () => navigate('login'));
}
