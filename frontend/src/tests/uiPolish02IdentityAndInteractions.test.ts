import { beforeEach, describe, expect, it } from 'vitest';
import {
  renderAppShell,
  setNavGroupCollapsed,
  getCollapsedNavGroups,
} from '../layouts/AppShell';
import { renderCopilotWidget } from '../features/student/CopilotDrawer';
import { renderAiTutorPanelHtml, studentSettings } from '../features/student/StudentViews';
import { User } from '../types';

const studentUser: User = {
  id: 'u_stu_1',
  email: 'student@edunavika.local',
  full_name: 'Aarav Student',
  role: 'student',
  grade: 'Class 11',
  grade_number: 11,
  section: 'Science',
  initials: 'AS',
  is_active: true,
};

describe('UI-POLISH-02 Navigation, Topbar, Settings & AI Tutor', () => {
  beforeEach(() => {
    const store = new Map<string, string>();
    Object.defineProperty(globalThis, 'localStorage', {
      configurable: true,
      value: {
        getItem: (k: string) => store.get(k) ?? null,
        setItem: (k: string, v: string) => store.set(k, v),
        removeItem: (k: string) => store.delete(k),
      },
    });
  });

  it('supports expandable sidebar groups and auto-expands the active route group', () => {
    setNavGroupCollapsed('learn', true);
    setNavGroupCollapsed('practice', true);
    expect(getCollapsedNavGroups().learn).toBe(true);

    // On student/dashboard, learn and practice remain collapsed
    const dashHtml = renderAppShell(studentUser, 'student/dashboard', '<div>ok</div>');
    expect(dashHtml).toContain('class="nav-group is-collapsed" data-group-id="learn"');
    expect(dashHtml).toContain('class="nav-group is-collapsed" data-group-id="practice"');
    expect(dashHtml).not.toContain('tb-offline-pill');

    // On student/learning, learn auto-expands while practice stays collapsed
    const learnHtml = renderAppShell(studentUser, 'student/learning', '<div>ok</div>');
    expect(learnHtml).toContain('class="nav-group" data-group-id="learn"');
    expect(learnHtml).toContain('class="nav-group is-collapsed" data-group-id="practice"');
  });

  it('renders persisted Settings controls without fake password-reset toasts', () => {
    const html = studentSettings();
    expect(html).toContain('id="settingsAcademicScopeCard"');
    expect(html).toContain('id="settingsNotificationsCard"');
    expect(html).toContain('id="settingsStudyPrefsCard"');
    expect(html).toContain('id="settingsAccountCard"');
    expect(html).toContain('openChangePasswordModal');
    expect(html).not.toContain('Password reset link sent');
    expect(html).not.toContain('Signed out from all devices');
  });

  it('uses subject-specific general AI Tutor suggestions and student-friendly Copilot badges', () => {
    const tutorHtml = renderAiTutorPanelHtml();
    expect(tutorHtml).toContain('Explore Class 11–12 Science questions');
    expect(tutorHtml).toContain('dimensional analysis');
    expect(tutorHtml).not.toContain('Explain this topic in simple words');

    const copilotHtml = renderCopilotWidget({
      title: 'Units and Measurements',
      suggestions: ['Explain SI base units'],
    });
    expect(copilotHtml).toContain('Ask Learning Copilot');
  });
});
