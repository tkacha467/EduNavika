import { beforeEach, describe, expect, it } from 'vitest';
import {
  getConnectivityBannerInfo,
  getConnectivityState,
  markBackendReachable,
  markBackendUnreachable,
  setReconnecting,
} from '../services/connectivityService';
import { renderAppShell } from '../layouts/AppShell';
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

describe('OFFLINE-01 Connectivity & Network Resilience', () => {
  beforeEach(() => {
    Object.defineProperty(globalThis, 'navigator', {
      configurable: true,
      value: { onLine: true },
    });
    markBackendReachable();
  });

  it('tracks backend_unreachable, reconnecting, and online states honestly', () => {
    expect(getConnectivityState()).toBe('online');
    expect(getConnectivityBannerInfo('online').visible).toBe(false);

    markBackendUnreachable();
    expect(getConnectivityState()).toBe('backend_unreachable');
    const warnInfo = getConnectivityBannerInfo('backend_unreachable');
    expect(warnInfo.visible).toBe(true);
    expect(warnInfo.tone).toBe('warn');
    expect(warnInfo.showRetry).toBe(true);

    setReconnecting();
    expect(getConnectivityState()).toBe('reconnecting');
    expect(getConnectivityBannerInfo('reconnecting').showRetry).toBe(false);

    markBackendReachable();
    expect(getConnectivityState()).toBe('online');
  });

  it('renders offline connectivity banner inside AppShell when offline', () => {
    Object.defineProperty(globalThis, 'navigator', {
      configurable: true,
      value: { onLine: false },
    });
    const html = renderAppShell(studentUser, 'student/dashboard', '<div>ok</div>');
    expect(html).toContain('id="connectivityBanner"');
    expect(html).toContain('is-bad');
    expect(html).toContain('You are offline.');
    expect(html).toContain('id="btnRetryConnectivity"');
  });
});
