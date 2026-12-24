// Public Landing Page for EduNavika
import { icon } from '../../utils/icons';
import { navigate } from '../../routes/router';

export function renderLanding(): string {
  return `
<div class="landing" id="landingPage">
  <header class="landing-nav">
    <div class="landing-nav-in">
      <div class="landing-brand">
        <div class="side-mark">E</div>
        <div>
          <b>EduNavika</b>
          <span>Adaptive Learning &amp; Exam Preparation</span>
        </div>
      </div>
      <nav class="landing-actions" aria-label="Landing navigation">
        <button type="button" class="btn btn-sm" id="btnLandingShowcase">${icon('sparkles')} Review 1 Showcase</button>
        <button type="button" class="btn btn-sm" id="btnLandingLogin">Sign In</button>
        <button type="button" class="btn btn-sm btn-primary" id="btnLandingRegister">Student Registration</button>
      </nav>
    </div>
  </header>

  <section class="landing-hero">
    <div class="landing-hero-in">
      <div>
        <div class="landing-kicker">Class 11–12 Science · JEE Main · JEE Advanced · NEET UG</div>
        <h1>Learn Smarter. Remember Longer. Perform Better.</h1>
        <p>
          EduNavika is a curriculum-grounded adaptive learning and Computer-Based Testing (CBT) platform.
          It tracks topic-level study and practice telemetry, detects post-delay knowledge decay using auditable
          rules, and schedules spaced revision so students retain concepts across school boards and entrance exams.
        </p>
        <div class="landing-cta">
          <button type="button" class="btn btn-teal" id="btnHeroRegister">Get Started as Student</button>
          <button type="button" class="btn" style="background:rgba(255,255,255,.14);color:#fff;border:1px solid rgba(255,255,255,.28)" id="btnHeroLogin">Sign In to Portal</button>
          <button type="button" class="btn" style="background:transparent;color:#93e5e5;border:1px solid rgba(147,229,229,.45)" id="btnHeroShowcase">View Review 1 Showcase →</button>
        </div>
      </div>

      <aside class="landing-panel" aria-label="How EduNavika works">
        <h3>End-to-End Learning Workflow</h3>
        <div class="landing-step">
          <div class="landing-step-num">1</div>
          <div><b>Enroll &amp; Scope Curriculum</b><div style="font-size:12.5px;color:rgba(255,255,255,.78)">Select Standard 11 or Standard 12 Science and your target competitive exam (JEE Main, JEE Advanced, or NEET UG).</div></div>
        </div>
        <div class="landing-step">
          <div class="landing-step-num">2</div>
          <div><b>Study &amp; Adaptive Practice</b><div style="font-size:12.5px;color:rgba(255,255,255,.78)">Record topic study sessions, solve curriculum-grounded MCQs, and receive step-by-step explanations.</div></div>
        </div>
        <div class="landing-step">
          <div class="landing-step-num">3</div>
          <div><b>Server-Authoritative CBT</b><div style="font-size:12.5px;color:rgba(255,255,255,.78)">Take timed PYQ and mock tests with +4/-1 and JEE Advanced partial-credit scoring persisted on the server.</div></div>
        </div>
        <div class="landing-step">
          <div class="landing-step-num">4</div>
          <div><b>Decay Detection &amp; Spaced Revision</b><div style="font-size:12.5px;color:rgba(255,255,255,.78)">Rule-based forgetting signals flag post-delay accuracy drops (&ge; 7 days) and prioritize revision queues.</div></div>
        </div>
      </aside>
    </div>
  </section>

  <section class="landing-sec">
    <div class="landing-sec-head">
      <h2>Supported Examinations &amp; Curriculum Boundaries</h2>
      <p>EduNavika exclusively serves Standard 11–12 Science students preparing for JEE Main (PCM), JEE Advanced (PCM), and NEET UG (PCB).</p>
    </div>
    <div class="landing-grid-4">
      <div class="landing-card">
        <span class="badge teal mb-2">Core Foundation</span>
        <h3>Class 11–12 Science</h3>
        <p>Physics, Chemistry, Mathematics, and Biology anchored to NCERT/GSEB Science syllabus with multilingual support (EN, HI, GU).</p>
      </div>
      <div class="landing-card">
        <span class="badge indigo mb-2">NTA Pattern</span>
        <h3>JEE Main</h3>
        <p>Physics, Chemistry, and Mathematics syllabus mapping with +4 / -1 server-side marking and timed CBT sessions.</p>
      </div>
      <div class="landing-card">
        <span class="badge indigo mb-2">IIT JAB Pattern</span>
        <h3>JEE Advanced</h3>
        <p>Single-choice, multi-correct partial credit, and numerical question workflows backed by persistent session state.</p>
      </div>
      <div class="landing-card">
        <span class="badge green mb-2">NMC Pattern</span>
        <h3>NEET UG</h3>
        <p>Physics, Chemistry, and Biology syllabus alignment with previous-year question papers and chapter coverage audits.</p>
      </div>
    </div>
  </section>

  <section class="landing-sec" style="padding-top:0">
    <div class="landing-sec-head">
      <h2>Platform Capabilities &amp; Honest Research Status</h2>
      <p>Built for academic transparency: core learning, CBT, and rule-based revision are live, while supervised ML forgetting models are under active research.</p>
    </div>
    <div class="landing-grid-3">
      <div class="landing-card">
        <h3>Adaptive Mastery &amp; Revision (Implemented)</h3>
        <p>Deterministic rule-based mastery tiers (Novice to Mastered), 7-factor decay evidence scoring, and [1, 3, 7, 14, 30]-day spaced revision intervals.</p>
      </div>
      <div class="landing-card">
        <h3>Security &amp; Session Integrity (Implemented)</h3>
        <p>15-minute HS256 JWTs, HttpOnly refresh rotation, session-bound CSRF, horizontal IDOR protection, and role-gated authoring endpoints.</p>
      </div>
      <div class="landing-card">
        <h3>ML Forgetting Prediction (Planned Research)</h3>
        <p>Leakage-free point-in-time feature extraction is implemented; trained ML forgetting-probability models and the 5-round controller await cohort data.</p>
      </div>
    </div>
  </section>

  <footer class="landing-foot">
    <div class="landing-foot-in">
      <span>&copy; 2026 EduNavika · M.Sc. Data Science IDP Project</span>
      <div class="flex gap-3">
        <a href="#/review1" style="color:var(--indigo);font-weight:600">Review 1 Showcase</a>
        <a href="#/login" style="color:var(--indigo);font-weight:600">Sign In</a>
        <a href="#/register" style="color:var(--indigo);font-weight:600">Register</a>
      </div>
    </div>
  </footer>
</div>`;
}

export function bindLandingEvents(): void {
  const goLogin = () => navigate('login');
  const goRegister = () => navigate('register');
  const goShowcase = () => navigate('review1');

  document.getElementById('btnLandingLogin')?.addEventListener('click', goLogin);
  document.getElementById('btnHeroLogin')?.addEventListener('click', goLogin);
  document.getElementById('btnLandingRegister')?.addEventListener('click', goRegister);
  document.getElementById('btnHeroRegister')?.addEventListener('click', goRegister);
  document.getElementById('btnLandingShowcase')?.addEventListener('click', goShowcase);
  document.getElementById('btnHeroShowcase')?.addEventListener('click', goShowcase);
}
