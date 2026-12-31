import { describe, it, expect, beforeEach, vi } from 'vitest';

describe('UI-02 — Public Website, Authentication, Onboarding & Mobile Controls', () => {
  beforeEach(() => {
    vi.resetModules();
    if (typeof localStorage !== 'undefined') {
      localStorage.clear();
    }
  });

  it('renders consumer-friendly public landing page without technical backend jargon', async () => {
    const { renderLanding } = await import('../features/auth/LandingView');
    const html = renderLanding();
    expect(html).toContain('Learn smarter. Remember longer.');
    expect(html).toContain('Learn your subjects, practise questions, revise regularly and prepare for your examinations in one place.');
    expect(html).toContain('Simple Daily Study Flow');
    expect(html).toContain('Standard 11');
    expect(html).toContain('Standard 12');
    expect(html).toContain('GSEB');
    expect(html).toContain('JEE Main');
    expect(html).toContain('JEE Advanced');
    expect(html).toContain('NEET');
    expect(html).toContain('Review 1 Showcase');

    // No technical jargon on public landing
    expect(html).not.toContain('HS256');
    expect(html).not.toContain('IDOR');
    expect(html).not.toContain('Retrieval augmented generation');
    expect(html).not.toContain('7-factor decay evidence');
  });

  it('renders accessible sign-in and registration without privileged role selection', async () => {
    const { renderLogin, renderRegister } = await import('../features/auth/Login');
    const loginHtml = renderLogin('student');
    expect(loginHtml).toContain('id="loginAlertBox" role="alert" aria-live="polite"');
    expect(loginHtml).toContain('id="btnToggleLoginPw"');
    expect(loginHtml).toContain('id="btnForgotPassLink"');

    const regHtml = renderRegister();
    expect(regHtml).toContain('Create Student Account');
    expect(regHtml).toContain('aria-describedby="regPwHelp"');
    expect(regHtml).toContain('id="regPwHelp"');
    expect(regHtml).not.toContain('reviewer');
    expect(regHtml).not.toContain('admin');
  });

  it('does not show legacy correction warning to brand-new students during onboarding', async () => {
    vi.doMock('../services/authService', async () => {
      const actual = await vi.importActual<typeof import('../services/authService')>('../services/authService');
      return {
        ...actual,
        getCurrentUser: () => ({
          id: 'stu-new',
          email: 'new@example.com',
          full_name: 'Riya Sharma',
          name: 'Riya Sharma',
          role: 'student',
          grade_number: null,
        }),
      };
    });
    const { renderOnboarding } = await import('../features/auth/Login');
    const html = renderOnboarding();
    expect(html).toContain('Choose Your Class &amp; Study Goal');
    expect(html).toContain('onboardSummaryBox');
    expect(html).toContain('btnOnboardLogout');
    expect(html).not.toContain('Class Update Needed');
    expect(html).not.toContain('Profile Correction Required');
  });

  it('shows Class Update Needed notice for legacy out-of-scope students (e.g. Grade 10)', async () => {
    vi.doMock('../services/authService', async () => {
      const actual = await vi.importActual<typeof import('../services/authService')>('../services/authService');
      return {
        ...actual,
        getCurrentUser: () => ({
          id: 'stu-old',
          email: 'old@example.com',
          full_name: 'Legacy Student',
          name: 'Legacy Student',
          role: 'student',
          grade_number: 10,
        }),
      };
    });
    const { renderOnboarding } = await import('../features/auth/Login');
    const html = renderOnboarding();
    expect(html).toContain('Class Update Needed');
  });

  it('exposes exam scope, class change, language, and offline-ready info in studentSettings for mobile users', async () => {
    const { studentSettings } = await import('../features/student/StudentViews');
    const html = studentSettings();
    expect(html).toContain('id="settingsAcademicScopeCard"');
    expect(html).toContain('id="settingsExamSelect"');
    expect(html).toContain('data-go="onboarding"');
    expect(html).toContain('Offline-ready core syllabus');
    expect(html).toContain('ગુજરાતી');
    expect(html).toContain('हिन्दी');
  });
});
