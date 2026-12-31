// Login, Registration, Onboarding, and Password Recovery Feature for EduNavika

import { Role } from '../../types';
import { authService, getCurrentUser } from '../../services/authService';
import { setSelectedExam, ExamSelection } from '../../services/examService';
import { navigateTo as navigate, prefetchAuthenticatedShell } from '../../utils/nav';
import { escapeHtml } from '../../utils/sanitize';

let selectedRole: Role = 'student';

function eyeIcon(): string {
  return `<svg class="ic ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>`;
}

function bindPasswordToggle(btnId: string, inputId: string): void {
  const btn = document.getElementById(btnId);
  const input = document.getElementById(inputId) as HTMLInputElement | null;
  if (!btn || !input) return;
  btn.addEventListener('click', () => {
    const isHidden = input.type === 'password';
    input.type = isHidden ? 'text' : 'password';
    btn.setAttribute('aria-label', isHidden ? 'Hide password' : 'Show password');
    btn.setAttribute('aria-pressed', isHidden ? 'true' : 'false');
  });
}

function friendlyAuthError(err: any, fallback: string): string {
  const msg = String(err?.message || '').trim();
  if (!msg) return fallback;
  if (/failed to fetch|networkerror|load failed|network request failed/i.test(msg)) {
    return 'Unable to connect to EduNavika right now. Please check your internet connection and try again.';
  }
  return msg;
}

export function renderLogin(currentRole: Role = 'student'): string {
  selectedRole = currentRole;
  const isStudent = selectedRole === 'student';

  return `
<div id="login" class="login">
  <div class="login-left">
    <div class="login-brand">
      <div class="login-mark">E</div>
      <div><b>EduNavika</b><span>ADAPTIVE LEARNING &amp; EXAM PLATFORM</span></div>
    </div>
    <div class="login-hero">
      <h1>Learn smarter.<br>Remember <em>longer.</em></h1>
      <p>Learn your Class 11–12 Science subjects, practise questions, revise regularly, and prepare for GSEB, JEE, and NEET in one place.</p>
      <div class="login-feats">
        <div class="login-feat">
          <div class="fic"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg></div>
          <div><b>Clear Subject Study</b><span>Understand Physics, Chemistry, Mathematics, and Biology step by step.</span></div>
        </div>
        <div class="login-feat">
          <div class="fic"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/></svg></div>
          <div><b>Regular Revision Plans</b><span>Stay on top of important topics with a simple daily study plan.</span></div>
        </div>
        <div class="login-feat">
          <div class="fic"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.8 4.7L18.5 9.5 13.8 11.3 12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/></svg></div>
          <div><b>Exam Practice</b><span>Practise GSEB, JEE Main, JEE Advanced, and NEET questions in one place.</span></div>
        </div>
      </div>
    </div>
    <div class="login-foot">
      &copy; 2026 EduNavika · <a href="#/landing" style="color:#93e5e5;text-decoration:underline">Landing Page</a> · <a href="#/review1" style="color:#93e5e5;text-decoration:underline">Review 1 Showcase</a>
    </div>
  </div>

  <div class="login-right">
    <form class="login-form" id="loginForm" onsubmit="return false;" novalidate>
      <div class="flex justify-between items-center mb-3 wrap gap-2">
        <a href="#/landing" class="tiny" style="color:var(--indigo);font-weight:700">&larr; Back to Home</a>
      </div>

      <h2>Sign in to EduNavika</h2>
      <p>Enter your registered credentials to access your learning or reviewer workspace.</p>

      <div id="loginAlertBox" role="alert" aria-live="polite" style="display:none;margin-bottom:16px;padding:12px 14px;border-radius:10px;font-size:13px;line-height:1.4;"></div>

      <div class="role-toggle" role="group" aria-label="Account role">
        <button type="button" class="role-btn ${isStudent ? 'on' : ''}" id="roleStudentBtn">
          <div class="ric"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10.5 5 8.5 4.5 5 4.5v13c3.5 0 5.5.5 7 2 1.5-1.5 3.5-2 7-2v-13c-3.5 0-5.5.5-7 2z"/><path d="M12 6.5v13"/></svg></div>
          <b>Student</b><span>Learn, practice &amp; CBT</span>
        </button>
        <button type="button" class="role-btn ${!isStudent ? 'on' : ''}" id="roleTeacherBtn">
          <div class="ric"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 20v-1.5a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4V20"/><circle cx="9.5" cy="7" r="3.5"/><path d="M21 20v-1.5a4 4 0 0 0-3-3.87"/><path d="M16.5 3.6a4 4 0 0 1 0 7.75"/></svg></div>
          <b>Faculty / Reviewer</b><span>Review &amp; curriculum</span>
        </button>
      </div>

      <div class="field">
        <label for="loginEmail" id="lblLoginEmail">Email Address</label>
        <input class="input" type="email" id="loginEmail" value="" placeholder="student@example.edu" required autocomplete="username">
      </div>
      <div class="field">
        <label for="loginPassword">Password</label>
        <div class="pw-wrap">
          <input class="input" type="password" id="loginPassword" value="" placeholder="Enter your password" required autocomplete="current-password">
          <button type="button" class="pw-toggle" id="btnToggleLoginPw" aria-label="Show password" aria-pressed="false">${eyeIcon()}</button>
        </div>
      </div>

      <div class="login-row">
        <label class="check"><input type="checkbox" checked id="chkRemember"> Keep session active</label>
        <a href="javascript:void(0)" id="btnForgotPassLink" style="font-weight:600;color:var(--indigo)">Forgot password?</a>
      </div>

      <button type="submit" class="btn-login" id="btnSubmitLogin" style="cursor:pointer">Sign in to EduNavika</button>

      <p class="login-alt" style="margin-top:16px;font-size:13px;color:var(--text-2);text-align:center">
        New student? <a href="#/register" id="linkGoRegister" style="color:var(--indigo);font-weight:700;text-decoration:underline">Create a student account</a>
      </p>
    </form>
  </div>
</div>

<div id="authModalOverlay" style="display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:rgba(15,23,42,0.65);z-index:9999;backdrop-filter:blur(4px);align-items:center;justify-content:center;padding:20px;">
  <div id="authModalContent" style="background:#fff;border-radius:18px;max-width:480px;width:100%;box-shadow:0 25px 50px -12px rgba(0,0,0,0.25);overflow:hidden;"></div>
</div>`;
}

export function renderRegister(): string {
  return `
<div id="registerPage" class="login">
  <div class="login-left">
    <div class="login-brand">
      <div class="login-mark">E</div>
      <div><b>EduNavika</b><span>STUDENT ONBOARDING</span></div>
    </div>
    <div class="login-hero">
      <h1>Start your<br><em>study</em> plan.</h1>
      <p>Set up your account in three quick steps: create your login, choose Standard 11 or 12, and pick your exam goal.</p>
    </div>
    <div class="login-foot">&copy; 2026 EduNavika · GSEB &amp; Competitive Exam Platform</div>
  </div>

  <div class="login-right">
    <form class="login-form" id="registerForm" onsubmit="return false;" novalidate>
      <div class="flex justify-between items-center mb-3">
        <a href="#/landing" class="tiny" style="color:var(--indigo);font-weight:700">&larr; Back to Home</a>
        <a href="#/login" class="tiny" style="color:var(--text-2);font-weight:600">Already registered? Sign In</a>
      </div>
      <h2>Create Student Account</h2>
      <p>Passwords must be at least 12 characters long to meet platform security policy.</p>

      <div id="registerAlertBox" role="alert" aria-live="polite" style="display:none;margin-bottom:16px;padding:12px 14px;border-radius:10px;font-size:13px;line-height:1.4;"></div>

      <div class="field">
        <label for="regName">Full Name</label>
        <input class="input" type="text" id="regName" placeholder="e.g. Aarav Patel" required autocomplete="name">
      </div>
      <div class="field">
        <label for="regEmail">Email Address</label>
        <input class="input" type="email" id="regEmail" placeholder="student@example.edu" required autocomplete="email">
      </div>
      <div class="field">
        <label for="regPassword">Password (min 12 characters)</label>
        <div class="pw-wrap">
          <input class="input" type="password" id="regPassword" placeholder="At least 12 characters" required autocomplete="new-password" aria-describedby="regPwHelp">
          <button type="button" class="pw-toggle" id="btnToggleRegPw" aria-label="Show password" aria-pressed="false">${eyeIcon()}</button>
        </div>
        <div id="regPwHelp" class="tiny mt-1" style="color:var(--text-3)">Use at least 12 characters—for example, a memorable phrase with numbers or symbols.</div>
      </div>
      <div class="field">
        <label for="regConfirmPassword">Confirm Password</label>
        <div class="pw-wrap">
          <input class="input" type="password" id="regConfirmPassword" placeholder="Re-enter password" required autocomplete="new-password">
          <button type="button" class="pw-toggle" id="btnToggleRegConfirmPw" aria-label="Show password" aria-pressed="false">${eyeIcon()}</button>
        </div>
      </div>

      <button type="submit" class="btn-login" id="btnSubmitRegister" style="cursor:pointer">Create Account &amp; Continue</button>
    </form>
  </div>
</div>`;
}

export function renderOnboarding(): string {
  const user = getCurrentUser();
  const isLegacyOutOfScope =
    user.grade_number !== null &&
    user.grade_number !== undefined &&
    user.grade_number !== 11 &&
    user.grade_number !== 12;
  const currentGrade = user.grade_number === 12 ? 12 : user.grade_number === 11 ? 11 : null;

  return `
<div class="onboard-wrap" id="onboardingPage">
  <div class="onboard-card">
    <div class="flex justify-between items-center mb-3 wrap gap-2">
      <span class="badge indigo">Student Setup</span>
      <div class="flex items-center gap-2 wrap">
        <span class="tiny" style="color:var(--text-3)">Signed in as <b>${escapeHtml(user.full_name || user.name)}</b></span>
        <button type="button" class="btn btn-sm" id="btnOnboardLogout">Sign Out</button>
      </div>
    </div>
    <div class="onboard-steps" aria-label="Setup progress">
      <span class="onboard-step-pill done">1. Account Created</span>
      <span class="onboard-step-pill ${currentGrade ? 'done' : 'active'}" id="stepPillClass">2. Choose Class</span>
      <span class="onboard-step-pill ${currentGrade ? 'active' : ''}" id="stepPillGoal">3. Exam Goal</span>
      <span class="onboard-step-pill" id="stepPillReview">4. Review &amp; Start</span>
    </div>
    <h1 class="h1 mb-2">Choose Your Class &amp; Study Goal</h1>
    ${
      isLegacyOutOfScope
        ? `<div class="card pad mb-4" role="alert" style="border-left:4px solid #d97706;background:#fffbeb;color:#92400e;font-size:13px">
            <b>Class Update Needed:</b> EduNavika serves <b>Standard 11–12 Science</b> students preparing for GSEB, JEE Main, JEE Advanced, and NEET.
            Your earlier records remain safely saved.
          </div>`
        : ''
    }
    <p class="body mb-4">
      Pick your Science class (Standard 11 or 12) and what you are preparing for.
    </p>

    <div id="onboardAlertBox" role="alert" aria-live="polite" style="display:none;margin-bottom:12px;padding:10px 12px;border-radius:8px;background:#fef2f2;color:#991b1b;font-size:13px"></div>

    <h3 class="mb-1">Step 1: Your Class (Required)</h3>
    <div class="onboard-opts" id="onboardStandardGroup">
      <button type="button" class="onboard-opt ${currentGrade === 11 ? 'selected' : ''}" data-std="11">
        <b>Standard 11 (Science)</b>
        <div class="tiny mt-1" style="color:var(--text-2)">Physics, Chemistry, Mathematics &amp; Biology for Class 11 Science, JEE &amp; NEET.</div>
      </button>
      <button type="button" class="onboard-opt ${currentGrade === 12 ? 'selected' : ''}" data-std="12">
        <b>Standard 12 (Science)</b>
        <div class="tiny mt-1" style="color:var(--text-2)">Class 12 Science board syllabus &amp; full JEE Main, JEE Advanced, and NEET preparation.</div>
      </button>
    </div>

    <h3 class="mb-1">Step 2: Your Exam Goal</h3>
    <div id="onboardExamContainer" class="onboard-opts"></div>

    <div id="onboardSummaryBox" class="onboard-summary" aria-live="polite"></div>

    <div class="flex justify-end gap-2 mt-4">
      <button type="button" class="btn btn-primary" id="btnFinishOnboarding">Save &amp; Start Learning &rarr;</button>
    </div>
  </div>
</div>`;
}

export function renderResetPasswordPage(email: string = '', token: string = ''): string {
  return `
<div id="login" class="login" style="align-items:center;justify-content:center;background:var(--bg);min-height:100vh;">
  <div style="background:#fff;border-radius:20px;padding:36px;max-width:440px;width:90%;box-shadow:var(--sh-md);border:1px solid var(--border);">
    <div style="display:flex;align-items:center;gap:12px;margin-bottom:20px;">
      <div class="login-mark" style="width:40px;height:40px;border-radius:10px;background:var(--indigo);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:18px;">E</div>
      <div>
        <h2 style="margin:0;font-size:19px;font-weight:700;color:var(--text);">Reset Password</h2>
        <span style="font-size:12px;color:var(--text-3);">EduNavika Account Recovery</span>
      </div>
    </div>

    <div id="resetAlertBox" style="display:none;margin-bottom:16px;padding:12px;border-radius:8px;font-size:13px;"></div>

    <form id="resetPassForm" onsubmit="return false;">
      <div class="field" style="margin-bottom:14px;">
        <label for="resetEmailInput" style="display:block;font-size:12.5px;font-weight:600;margin-bottom:6px;">Email Address</label>
        <input class="input" type="email" id="resetEmailInput" value="${escapeHtml(email)}" required>
      </div>
      <div class="field" style="margin-bottom:14px;">
        <label for="resetTokenInput" style="display:block;font-size:12.5px;font-weight:600;margin-bottom:6px;">Reset Token</label>
        <input class="input" type="text" id="resetTokenInput" value="${escapeHtml(token)}" required>
      </div>
      <div class="field" style="margin-bottom:14px;">
        <label for="resetNewPassInput" style="display:block;font-size:12.5px;font-weight:600;margin-bottom:6px;">New Password</label>
        <div class="pw-wrap">
          <input class="input" type="password" id="resetNewPassInput" placeholder="Enter new password (min 12 chars)" required>
          <button type="button" class="pw-toggle" id="btnToggleResetNewPw" aria-label="Show password" aria-pressed="false">${eyeIcon()}</button>
        </div>
      </div>
      <div class="field" style="margin-bottom:20px;">
        <label for="resetConfirmPassInput" style="display:block;font-size:12.5px;font-weight:600;margin-bottom:6px;">Confirm New Password</label>
        <input class="input" type="password" id="resetConfirmPassInput" placeholder="Confirm new password" required>
      </div>

      <button type="submit" id="btnSubmitReset" class="btn-login">Update Password</button>
      <div style="text-align:center;margin-top:16px;">
        <a href="#/login" style="font-size:13px;color:var(--text-2);font-weight:600;">&larr; Back to Sign In</a>
      </div>
    </form>
  </div>
</div>`;
}

export function bindLoginEvents(): void {
  const roleStudentBtn = document.getElementById('roleStudentBtn');
  const roleTeacherBtn = document.getElementById('roleTeacherBtn');
  const loginEmail = document.getElementById('loginEmail') as HTMLInputElement | null;
  const loginPassword = document.getElementById('loginPassword') as HTMLInputElement | null;
  const loginForm = document.getElementById('loginForm');
  const btnSubmitLogin = document.getElementById('btnSubmitLogin') as HTMLButtonElement | null;
  const btnForgotPassLink = document.getElementById('btnForgotPassLink');
  const alertBox = document.getElementById('loginAlertBox');

  bindPasswordToggle('btnToggleLoginPw', 'loginPassword');

  // Controlled login-intent prefetch (respects Save-Data and slow-2g/2g)
  if (loginEmail) {
    loginEmail.addEventListener('focus', () => {
      prefetchAuthenticatedShell();
    }, { once: true });
  }
  if (loginPassword) {
    loginPassword.addEventListener('focus', () => {
      prefetchAuthenticatedShell();
    }, { once: true });
  }
  if (typeof window !== 'undefined') {
    const schedule = (window as any).requestIdleCallback || ((fn: () => void) => setTimeout(fn, 150));
    schedule(() => {
      prefetchAuthenticatedShell();
    });
  }

  if (roleStudentBtn && roleTeacherBtn) {
    roleStudentBtn.onclick = () => {
      selectedRole = 'student';
      roleStudentBtn.classList.add('on');
      roleTeacherBtn.classList.remove('on');
      if (alertBox) alertBox.style.display = 'none';
    };

    roleTeacherBtn.onclick = () => {
      selectedRole = 'teacher';
      roleTeacherBtn.classList.add('on');
      roleStudentBtn.classList.remove('on');
      if (alertBox) alertBox.style.display = 'none';
    };
  }

  if (loginForm && loginEmail && loginPassword) {
    loginForm.onsubmit = async (e: Event) => {
      e.preventDefault();
      const email = loginEmail.value.trim();
      const password = loginPassword.value;

      if (!email || !email.includes('@')) {
        showError('Please enter a valid email address.');
        return;
      }
      if (!password) {
        showError('Please enter your password.');
        return;
      }

      if (btnSubmitLogin) {
        btnSubmitLogin.disabled = true;
        btnSubmitLogin.textContent = 'Signing in to EduNavika…';
      }

      try {
        const user = await authService.login(email, password, selectedRole);
        if (alertBox) {
          alertBox.style.display = 'block';
          alertBox.style.background = '#f0fdf4';
          alertBox.style.color = '#15803d';
          alertBox.style.border = '1px solid #bbf7d0';
          alertBox.innerHTML = `<b>Welcome back, ${escapeHtml(user.full_name)}!</b> Redirecting…`;
        }
        setTimeout(() => {
          if (user.role === 'student' && authService.isOnboardingPending()) {
            navigate('onboarding');
          } else {
            navigate(`${user.role}/dashboard`);
          }
        }, 250);
      } catch (err: any) {
        showError(friendlyAuthError(err, 'Unable to sign in. Please verify your email and password.'));
        if (btnSubmitLogin) {
          btnSubmitLogin.disabled = false;
          btnSubmitLogin.textContent = 'Sign in to EduNavika';
        }
      }
    };
  }

  if (btnForgotPassLink && loginEmail) {
    btnForgotPassLink.onclick = () => {
      openForgotPasswordModal(loginEmail.value.trim());
    };
  }

  function showError(msg: string) {
    if (alertBox) {
      alertBox.style.display = 'block';
      alertBox.style.background = '#fef2f2';
      alertBox.style.color = '#b91c1c';
      alertBox.style.border = '1px solid #fecaca';
      alertBox.textContent = msg;
    }
  }
}

export function bindRegisterEvents(): void {
  bindPasswordToggle('btnToggleRegPw', 'regPassword');
  bindPasswordToggle('btnToggleRegConfirmPw', 'regConfirmPassword');

  const form = document.getElementById('registerForm');
  const nameInput = document.getElementById('regName') as HTMLInputElement | null;
  const emailInput = document.getElementById('regEmail') as HTMLInputElement | null;
  const passInput = document.getElementById('regPassword') as HTMLInputElement | null;
  const confirmInput = document.getElementById('regConfirmPassword') as HTMLInputElement | null;
  const btn = document.getElementById('btnSubmitRegister') as HTMLButtonElement | null;
  const alertBox = document.getElementById('registerAlertBox');

  const showAlert = (msg: string, ok = false) => {
    if (!alertBox) return;
    alertBox.style.display = 'block';
    alertBox.style.background = ok ? '#f0fdf4' : '#fef2f2';
    alertBox.style.color = ok ? '#15803d' : '#b91c1c';
    alertBox.style.border = `1px solid ${ok ? '#bbf7d0' : '#fecaca'}`;
    alertBox.textContent = msg;
  };

  if (form && nameInput && emailInput && passInput && confirmInput) {
    form.onsubmit = async (e: Event) => {
      e.preventDefault();
      const name = nameInput.value.trim();
      const email = emailInput.value.trim().toLowerCase();
      const password = passInput.value;
      const confirm = confirmInput.value;

      if (name.length < 2) return showAlert('Full name must be at least 2 characters.');
      if (!email.includes('@')) return showAlert('Please enter a valid email address.');
      if (password.length < 12) return showAlert('Password must be at least 12 characters long.');
      if (password !== confirm) return showAlert('Passwords do not match.');

      if (btn) {
        btn.disabled = true;
        btn.textContent = 'Creating your account…';
      }

      try {
        await authService.register(name, email, password);
        authService.setOnboardingPending(true);
        await authService.login(email, password, 'student');
        showAlert('Account created! Proceeding to Standard & Exam selection…', true);
        setTimeout(() => navigate('onboarding'), 250);
      } catch (err: any) {
        showAlert(friendlyAuthError(err, 'Registration failed. Please check your details.'));
        if (btn) {
          btn.disabled = false;
          btn.textContent = 'Create Account & Continue';
        }
      }
    };
  }
}

export function bindOnboardingEvents(): void {
  const user = getCurrentUser();
  let chosenGrade: number | null = user.grade_number === 11 || user.grade_number === 12 ? user.grade_number : null;
  let chosenExam: ExamSelection = 'GENERAL';

  const stdButtons = document.querySelectorAll('#onboardStandardGroup [data-std]');
  const examContainer = document.getElementById('onboardExamContainer');
  const alertBox = document.getElementById('onboardAlertBox');
  const summaryBox = document.getElementById('onboardSummaryBox');
  const stepClass = document.getElementById('stepPillClass');
  const stepGoal = document.getElementById('stepPillGoal');
  const stepReview = document.getElementById('stepPillReview');
  const finishBtn = document.getElementById('btnFinishOnboarding') as HTMLButtonElement | null;

  document.getElementById('btnOnboardLogout')?.addEventListener('click', () => {
    authService.logout();
    navigate('login');
  });

  const examLabels: Record<ExamSelection, { label: string; subjects: string }> = {
    GENERAL: { label: 'General School Study (GSEB / NCERT)', subjects: 'Physics, Chemistry, Mathematics & Biology' },
    JEE_MAIN: { label: 'JEE Main (NTA)', subjects: 'Physics, Chemistry & Mathematics' },
    JEE_ADVANCED: { label: 'JEE Advanced (IIT)', subjects: 'Physics, Chemistry & Mathematics' },
    NEET_UG: { label: 'NEET UG (NMC)', subjects: 'Physics, Chemistry & Biology' },
  };

  const renderSummary = () => {
    if (stepClass) {
      stepClass.className = `onboard-step-pill ${chosenGrade ? 'done' : 'active'}`;
    }
    if (stepGoal) {
      stepGoal.className = `onboard-step-pill ${chosenGrade ? 'done' : ''}`;
    }
    if (stepReview) {
      stepReview.className = `onboard-step-pill ${chosenGrade ? 'active' : ''}`;
    }
    if (!summaryBox) return;
    const examInfo = examLabels[chosenExam];
    if (!chosenGrade) {
      summaryBox.innerHTML = `<b>Your Selection:</b> Choose Standard 11 or Standard 12 above to review your study plan.`;
      return;
    }
    summaryBox.innerHTML = `
      <div style="font-weight:700;margin-bottom:4px">Review Your Setup</div>
      <div><b>Class:</b> Standard ${chosenGrade} Science &nbsp;·&nbsp; <b>Goal:</b> ${examInfo.label}</div>
      <div class="tiny mt-1" style="color:var(--text-2)"><b>Subjects:</b> ${examInfo.subjects}</div>
    `;
  };

  const renderExamChoices = () => {
    if (!examContainer) return;
    const choices: Array<{ code: ExamSelection; title: string; desc: string }> = [
      { code: 'GENERAL', title: 'General School Study (PCM / PCB)', desc: 'Complete Class 11–12 Science syllabus (GSEB / NCERT).' },
      { code: 'JEE_MAIN', title: 'JEE Main (NTA)', desc: 'Physics, Chemistry & Mathematics exam practice.' },
      { code: 'JEE_ADVANCED', title: 'JEE Advanced (IIT)', desc: 'Advanced Physics, Chemistry & Mathematics practice.' },
      { code: 'NEET_UG', title: 'NEET UG (NMC)', desc: 'Physics, Chemistry & Biology medical entrance prep.' },
    ];
    examContainer.innerHTML = choices
      .map(
        c => `
      <button type="button" class="onboard-opt ${chosenExam === c.code ? 'selected' : ''}" data-exam="${c.code}">
        <b>${c.title}</b>
        <div class="tiny mt-1" style="color:var(--text-2)">${c.desc}</div>
      </button>`
      )
      .join('');
    examContainer.querySelectorAll('[data-exam]').forEach(btn => {
      btn.addEventListener('click', () => {
        chosenExam = btn.getAttribute('data-exam') as ExamSelection;
        renderExamChoices();
        renderSummary();
      });
    });
  };

  stdButtons.forEach(btn => {
    btn.addEventListener('click', () => {
      const val = Number(btn.getAttribute('data-std'));
      if (val === 11 || val === 12) {
        chosenGrade = val;
        stdButtons.forEach(b => b.classList.toggle('selected', b === btn));
        if (alertBox) alertBox.style.display = 'none';
      }
      renderExamChoices();
      renderSummary();
    });
  });

  renderExamChoices();
  renderSummary();

  finishBtn?.addEventListener('click', async () => {
    if (chosenGrade !== 11 && chosenGrade !== 12) {
      if (alertBox) {
        alertBox.textContent = 'Please select Standard 11 or Standard 12 Science to continue.';
        alertBox.style.display = 'block';
      }
      return;
    }
    finishBtn.disabled = true;
    finishBtn.textContent = 'Saving your setup…';
    try {
      const { request } = await import('../../services/api');
      const res = await request<any>('/auth/profile/standard', {
        method: 'POST',
        body: JSON.stringify({ grade_number: chosenGrade }),
      });
      authService.updateUserContext({
        grade_number: chosenGrade,
        grade: `Grade ${chosenGrade}`,
        standard_id: res?.standard_id,
        standard_name: res?.standard_name,
        in_supported_scope: true,
        requires_profile_correction: false,
      });
      setSelectedExam(chosenExam);
      authService.setOnboardingPending(false);
      navigate('student/dashboard');
    } catch (err: any) {
      if (alertBox) {
        alertBox.textContent = friendlyAuthError(err, 'Unable to save your class selection. Please try again.');
        alertBox.style.display = 'block';
      }
      finishBtn.disabled = false;
      finishBtn.textContent = 'Save & Start Learning →';
    }
  });
}

export function bindResetPasswordEvents(): void {
  bindPasswordToggle('btnToggleResetNewPw', 'resetNewPassInput');
  const form = document.getElementById('resetPassForm');
  const emailInput = document.getElementById('resetEmailInput') as HTMLInputElement | null;
  const tokenInput = document.getElementById('resetTokenInput') as HTMLInputElement | null;
  const newPassInput = document.getElementById('resetNewPassInput') as HTMLInputElement | null;
  const confirmPassInput = document.getElementById('resetConfirmPassInput') as HTMLInputElement | null;
  const alertBox = document.getElementById('resetAlertBox');
  const btnSubmit = document.getElementById('btnSubmitReset') as HTMLButtonElement | null;

  if (form && emailInput && tokenInput && newPassInput && confirmPassInput) {
    form.onsubmit = async (e: Event) => {
      e.preventDefault();
      const email = emailInput.value.trim();
      const token = tokenInput.value.trim();
      const newPass = newPassInput.value;
      const confirmPass = confirmPassInput.value;

      if (!email || !token || !newPass) {
        return showResetAlert('Please fill in all required fields.', false);
      }
      if (newPass !== confirmPass) {
        return showResetAlert('New password and confirm password do not match.', false);
      }
      if (newPass.length < 12) {
        return showResetAlert('Password must be at least 12 characters long.', false);
      }

      if (btnSubmit) {
        btnSubmit.disabled = true;
        btnSubmit.textContent = 'Updating Password…';
      }

      try {
        const resp = await authService.resetPassword(email, token, newPass);
        showResetAlert(`${escapeHtml(resp.message)} Redirecting to sign in…`, true);
        setTimeout(() => navigate('login'), 1500);
      } catch (err: any) {
        showResetAlert(escapeHtml(err.message || 'Failed to reset password.'), false);
        if (btnSubmit) {
          btnSubmit.disabled = false;
          btnSubmit.textContent = 'Update Password';
        }
      }
    };
  }

  function showResetAlert(msg: string, isSuccess: boolean) {
    if (alertBox) {
      alertBox.style.display = 'block';
      alertBox.style.background = isSuccess ? '#f0fdf4' : '#fef2f2';
      alertBox.style.color = isSuccess ? '#15803d' : '#b91c1c';
      alertBox.style.border = `1px solid ${isSuccess ? '#bbf7d0' : '#fecaca'}`;
      alertBox.textContent = msg;
    }
  }
}

export function openForgotPasswordModal(prefilledEmail: string = ''): void {
  const overlay = document.getElementById('authModalOverlay');
  const content = document.getElementById('authModalContent');
  if (!overlay || !content) return;

  overlay.style.display = 'flex';
  content.innerHTML = `
    <div style="padding:24px 28px;border-bottom:1px solid #e2e8f0;display:flex;justify-content:space-between;align-items:center;">
      <div>
        <h3 style="margin:0;font-size:18px;font-weight:700;color:#0f172a;">Forgot Password</h3>
        <p style="margin:2px 0 0 0;font-size:12px;color:#64748b;">Receive password reset instructions</p>
      </div>
      <button id="btnCloseForgotModal" aria-label="Close modal" style="background:none;border:none;font-size:20px;color:#64748b;cursor:pointer;padding:4px 8px;">&times;</button>
    </div>
    <div style="padding:24px 28px;">
      <div id="forgotStatusBox" style="display:none;margin-bottom:16px;padding:12px 14px;border-radius:10px;font-size:13px;line-height:1.4;"></div>
      <div id="forgotInputSection">
        <p style="font-size:13px;color:#475569;margin-top:0;margin-bottom:16px;">
          Enter your registered email address to request a password reset token.
        </p>
        <div class="field" style="margin-bottom:20px;">
          <label for="modalForgotEmail" style="display:block;font-size:12.5px;font-weight:600;margin-bottom:6px;color:#334155;">Registered Email</label>
          <input class="input" type="email" id="modalForgotEmail" value="${escapeHtml(prefilledEmail)}" placeholder="student@example.edu" required>
        </div>
        <button type="button" id="btnSubmitForgotModal" class="btn-login">Request Reset Token</button>
      </div>
    </div>`;

  document.getElementById('btnCloseForgotModal')?.addEventListener('click', () => {
    overlay.style.display = 'none';
  });

  const btnSubmitForgot = document.getElementById('btnSubmitForgotModal');
  const forgotEmailInput = document.getElementById('modalForgotEmail') as HTMLInputElement | null;
  const statusBox = document.getElementById('forgotStatusBox');

  if (btnSubmitForgot && forgotEmailInput) {
    btnSubmitForgot.onclick = async () => {
      const email = forgotEmailInput.value.trim();
      if (!email || !email.includes('@')) {
        if (statusBox) {
          statusBox.style.display = 'block';
          statusBox.style.background = '#fef2f2';
          statusBox.style.color = '#b91c1c';
          statusBox.textContent = 'Please enter a valid registered email address.';
        }
        return;
      }

      btnSubmitForgot.textContent = 'Submitting Request…';
      btnSubmitForgot.setAttribute('disabled', 'true');

      try {
        const resp = await authService.forgotPassword(email);
        if (statusBox) {
          statusBox.style.display = 'block';
          statusBox.style.background = '#f0fdf4';
          statusBox.style.color = '#15803d';
          statusBox.style.border = '1px solid #bbf7d0';
          statusBox.innerHTML = `
            <div style="font-weight:700;margin-bottom:6px;">Password Reset Request Processed</div>
            <div style="font-size:12.5px;color:#166534;line-height:1.5;">
              ${escapeHtml(resp.message || `If an account is associated with ${email}, reset instructions have been generated.`)}
            </div>
            ${resp.reset_token ? `<button id="btnOpenResetDirect" class="btn btn-sm btn-primary mt-3" style="width:100%">Proceed to Reset Password &rarr;</button>` : ''}`;
          document.getElementById('btnOpenResetDirect')?.addEventListener('click', () => {
            overlay.style.display = 'none';
            navigate(`reset-password?token=${encodeURIComponent(resp.reset_token || '')}&email=${encodeURIComponent(email)}`);
          });
        }
      } catch (err: any) {
        if (statusBox) {
          statusBox.style.display = 'block';
          statusBox.style.background = '#fef2f2';
          statusBox.style.color = '#b91c1c';
          statusBox.style.border = '1px solid #fecaca';
          statusBox.textContent = err.message || 'Unable to process password reset request.';
        }
        btnSubmitForgot.textContent = 'Request Reset Token';
        btnSubmitForgot.removeAttribute('disabled');
      }
    };
  }
}
