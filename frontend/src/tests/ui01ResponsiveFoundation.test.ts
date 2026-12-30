import { describe, it, expect } from 'vitest';
import { renderAppShell } from '../layouts/AppShell';
import { renderLanding } from '../features/auth/LandingView';
import { renderLogin } from '../features/auth/Login';
import type { User } from '../types';

const mockStudent: User = {
  id: 'stu_ui01',
  full_name: 'Aarav Patel',
  email: 'aarav@example.com',
  role: 'student',
  initials: 'AP',
  grade: 'Class 11',
  grade_number: 11,
  section: 'Science',
  is_active: true,
};

describe('UI-01 Responsive Foundation & Student-First Navigation', () => {
  it('removes Review 1 Showcase clutter from student sidebar and mobile bottom nav', () => {
    const html = renderAppShell(mockStudent, 'student/dashboard', '<div>Home</div>');
    expect(html).not.toContain('side-r1-link');
    expect(html).toContain('My Learning');
    expect(html).toContain('Adaptive Practice');
    expect(html).toContain('Revision Plan');
    expect(html).toContain('Mock Tests');
    expect(html).toContain('Learning Progress');
    expect(html).toContain('mobile-bottom-nav');
    expect(html).toContain('>More<');
  });

  it('keeps Landing hero and header clean for students while preserving footer demo link', () => {
    const html = renderLanding();
    expect(html).not.toContain('id="btnLandingShowcase"');
    expect(html).not.toContain('id="btnHeroShowcase"');
    expect(html).toContain('id="btnHeroRegister"');
    expect(html).toContain('id="btnHeroLogin"');
    expect(html).toContain('href="#/review1"');
  });

  it('keeps Login form free of Review 1 Showcase top link', () => {
    const html = renderLogin('student');
    expect(html).toContain('Back to Home');
    const formPart = html.split('<form class="login-form"')[1] || '';
    expect(formPart).not.toContain('href="#/review1"');
  });
});
