// Public Landing Page for EduNavika
import { navigateTo as navigate } from '../../utils/nav';

export function renderLanding(): string {
  return `
<div class="landing" id="landingPage">
  <header class="landing-nav">
    <div class="landing-nav-in">
      <div class="landing-brand">
        <div class="side-mark">E</div>
        <div>
          <b>EduNavika</b>
          <span>Class 11–12 Science &amp; Exam Prep</span>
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
        <div class="landing-kicker">Class 11–12 Science · GSEB · JEE · NEET</div>
        <h1>Learn smarter. Remember longer.</h1>
        <p>
          Learn your subjects, practise questions, revise regularly and prepare for your examinations in one place.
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
          <div><b>Choose Your Class &amp; Goal</b><div style="font-size:12.5px;color:rgba(255,255,255,.82)">Pick Standard 11 or 12 Science and your goal: General Study, JEE Main, JEE Advanced, or NEET.</div></div>
        </div>
        <div class="landing-step">
          <div class="landing-step-num">2</div>
          <div><b>Learn Concepts</b><div style="font-size:12.5px;color:rgba(255,255,255,.82)">Read clear chapter notes in Physics, Chemistry, Mathematics, and Biology.</div></div>
        </div>
        <div class="landing-step">
          <div class="landing-step-num">3</div>
          <div><b>Practise Questions</b><div style="font-size:12.5px;color:rgba(255,255,255,.82)">Solve chapter questions and timed mock tests with step-by-step explanations.</div></div>
        </div>
        <div class="landing-step">
          <div class="landing-step-num">4</div>
          <div><b>Revise Regularly</b><div style="font-size:12.5px;color:rgba(255,255,255,.82)">Follow a simple revision plan based on what you practised and what needs another look.</div></div>
        </div>
      </aside>
    </div>
  </section>

  <section class="landing-sec">
    <div class="landing-sec-head">
      <h2>Everything you need for daily study</h2>
      <p>Designed so any Standard 11 or 12 Science student can start studying in minutes—no setup guide needed.</p>
    </div>
    <div class="landing-grid-4">
      <div class="landing-card">
        <span class="badge teal mb-2">Learn</span>
        <h3>Clear Subject Study</h3>
        <p>Understand your subjects and concepts chapter by chapter in English, हिन्दी, or ગુજરાતી.</p>
      </div>
      <div class="landing-card">
        <span class="badge indigo mb-2">Practice</span>
        <h3>Guided Questions</h3>
        <p>Solve questions at your own pace and review clear explanations whenever you get stuck.</p>
      </div>
      <div class="landing-card">
        <span class="badge green mb-2">Revise</span>
        <h3>Personal Study Plan</h3>
        <p>Follow a study plan based on your learning activity so important topics stay fresh.</p>
      </div>
      <div class="landing-card">
        <span class="badge indigo mb-2">Exams</span>
        <h3>Exam Preparation</h3>
        <p>Prepare with supported examination practice, previous-year papers, and timed mock tests.</p>
      </div>
    </div>
    <p class="tiny mt-4" style="text-align:center;color:var(--text-3)">
      Need help on a tough question? Ask the built-in <b>AI Tutor</b> inside your study workspace.
    </p>
  </section>

  <section class="landing-sec" style="padding-top:0">
    <div class="landing-sec-head">
      <h2>Supported Classes &amp; Examination Goals</h2>
      <p>EduNavika supports Standard 11 Science and Standard 12 Science across GSEB, JEE Main, JEE Advanced, and NEET. Some chapters and practice sets are currently under academic review as content expands.</p>
    </div>
    <div class="landing-grid-4">
      <div class="landing-card">
        <span class="badge teal mb-2">Class 11–12</span>
        <h3>Standard 11 &amp; 12 Science (GSEB)</h3>
        <p>Physics, Chemistry, Mathematics, and Biology aligned to Standard 11–12 Science study.</p>
      </div>
      <div class="landing-card">
        <span class="badge indigo mb-2">PCM</span>
        <h3>JEE Main</h3>
        <p>Physics, Chemistry, and Mathematics practice with NTA-style scoring and timed tests.</p>
      </div>
      <div class="landing-card">
        <span class="badge indigo mb-2">PCM</span>
        <h3>JEE Advanced</h3>
        <p>Single-choice, multi-correct, and numerical practice questions for advanced engineering prep.</p>
      </div>
      <div class="landing-card">
        <span class="badge green mb-2">PCB</span>
        <h3>NEET</h3>
        <p>Physics, Chemistry, and Biology practice with previous-year papers and chapter revision.</p>
      </div>
    </div>
  </section>

  <section class="landing-sec" style="padding-top:0">
    <div class="landing-card" style="display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap;padding:26px 28px;background:var(--indigo-25);border-color:var(--indigo-50)">
      <div style="min-width:220px;flex:1">
        <h2 style="font-size:20px;margin-bottom:4px">Ready to start your study plan?</h2>
        <p style="margin:0;color:var(--text-2);font-size:14px">Create your free student account in under a minute and pick your Standard 11 or 12 track.</p>
      </div>
      <div class="landing-cta">
        <button type="button" class="btn btn-primary" id="btnFooterRegister">Get Started</button>
        <button type="button" class="btn" id="btnFooterLogin">Sign In</button>
      </div>
    </div>
  </section>

  <footer class="landing-foot">
    <div class="landing-foot-in">
      <span>&copy; 2026 EduNavika · Class 11–12 Science Learning Platform</span>
      <div class="flex gap-3 wrap">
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
  document.getElementById('btnFooterLogin')?.addEventListener('click', goLogin);
  document.getElementById('btnLandingRegister')?.addEventListener('click', goRegister);
  document.getElementById('btnHeroRegister')?.addEventListener('click', goRegister);
  document.getElementById('btnFooterRegister')?.addEventListener('click', goRegister);
  document.getElementById('btnLandingShowcase')?.addEventListener('click', goShowcase);
  document.getElementById('btnHeroShowcase')?.addEventListener('click', goShowcase);
}
