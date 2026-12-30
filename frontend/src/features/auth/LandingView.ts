// Public Landing Page for EduNavika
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
        <button type="button" class="btn btn-sm" id="btnLandingLogin">Sign In</button>
        <button type="button" class="btn btn-sm btn-primary" id="btnLandingRegister">Get Started</button>
      </nav>
    </div>
  </header>

  <section class="landing-hero">
    <div class="landing-hero-in">
      <div>
        <div class="landing-kicker">Class 11–12 Science · JEE Main · JEE Advanced · NEET UG</div>
        <h1>Learn Smarter. Remember Longer. Perform Better.</h1>
        <p>
          Learn your subjects, practise questions, revise at the right time and prepare for your
          Class 11–12 Science, JEE, and NEET examinations in one place.
        </p>
        <div class="landing-cta">
          <button type="button" class="btn btn-teal" id="btnHeroRegister">Get Started</button>
          <button type="button" class="btn" style="background:rgba(255,255,255,.14);color:#fff;border:1px solid rgba(255,255,255,.28)" id="btnHeroLogin">Sign In</button>
        </div>
      </div>

      <aside class="landing-panel" aria-label="How EduNavika helps you study">
        <h3>Simple Daily Study Flow</h3>
        <div class="landing-step">
          <div class="landing-step-num">1</div>
          <div><b>Choose Your Subjects</b><div style="font-size:12.5px;color:rgba(255,255,255,.78)">Pick Standard 11 or 12 Science and your exam goal (JEE Main, JEE Advanced, or NEET UG).</div></div>
        </div>
        <div class="landing-step">
          <div class="landing-step-num">2</div>
          <div><b>Learn &amp; Practise</b><div style="font-size:12.5px;color:rgba(255,255,255,.78)">Read chapter concepts, solve practice questions, and see step-by-step solutions.</div></div>
        </div>
        <div class="landing-step">
          <div class="landing-step-num">3</div>
          <div><b>Take Mock Tests</b><div style="font-size:12.5px;color:rgba(255,255,255,.78)">Practise previous-year papers and timed tests with instant score feedback.</div></div>
        </div>
        <div class="landing-step">
          <div class="landing-step-num">4</div>
          <div><b>Revise on Time</b><div style="font-size:12.5px;color:rgba(255,255,255,.78)">Get a daily revision plan focused on topics that need another look.</div></div>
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
