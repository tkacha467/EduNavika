import { beforeEach, describe, expect, it } from 'vitest';
import {
  renderAppShell,
  setSidebarCollapsed,
  getSidebarCollapsed,
  SIDEBAR_COLLAPSED_STORAGE_KEY,
} from '../layouts/AppShell';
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

describe('UI-POLISH-01 Shell, Sidebar & Responsive Polish', () => {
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

  it('persists collapsed sidebar preference across AppShell renders', () => {
    expect(getSidebarCollapsed()).toBe(false);
    const expandedHtml = renderAppShell(studentUser, 'student/dashboard', '<div>ok</div>');
    expect(expandedHtml).toContain('class="sidebar" id="sidebar"');
    expect(expandedHtml).toContain('aria-expanded="true"');

    setSidebarCollapsed(true);
    expect(localStorage.getItem(SIDEBAR_COLLAPSED_STORAGE_KEY)).toBe('1');
    expect(getSidebarCollapsed()).toBe(true);

    const collapsedHtml = renderAppShell(studentUser, 'student/learning', '<div>ok</div>');
    expect(collapsedHtml).toContain('class="sidebar collapsed" id="sidebar"');
    expect(collapsedHtml).toContain('aria-expanded="false"');
    expect(collapsedHtml).toContain('aria-label="Expand sidebar"');
  });

  it('renders accessible tooltip labels, mobile drawer controls, and topbar layout structure', () => {
    const html = renderAppShell(studentUser, 'student/dashboard', '<div>ok</div>');
    expect(html).toContain('<span class="tip" aria-hidden="true">');
    expect(html).toContain('id="sidebarBackdrop"');
    expect(html).toContain('id="btnCloseSidebar"');
    expect(html).toContain('class="tb-right"');
    expect(html).not.toContain('class="tb-offline-pill"');
  });
});
