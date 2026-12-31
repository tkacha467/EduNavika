import { beforeEach, describe, expect, it, vi } from 'vitest';
import { studentSettings } from '../features/student/StudentViews';
import { authService } from '../services/authService';
import * as examService from '../services/examService';
import { getSearchResults } from '../features/search/GlobalSearch';

describe('FUNC-01 Functional Interaction & Account Isolation Verification', () => {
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

  it('isolates Settings localStorage keys by user ID and discloses local-only notification delivery', () => {
    vi.spyOn(authService, 'getUser').mockReturnValue({
      id: 'stu_alpha',
      email: 'alpha@edunavika.local',
      full_name: 'Alpha Student',
      role: 'student',
      grade_number: 11,
      is_active: true,
    });
    const htmlA = studentSettings();
    expect(htmlA).toContain('edunavika_notif_prefs_stu_alpha');
    expect(htmlA).toContain('edunavika_study_prefs_stu_alpha');
    expect(htmlA).toContain('edunavika_text_size_stu_alpha');
    expect(htmlA).toContain('server push and email delivery are not active yet');

    vi.spyOn(authService, 'getUser').mockReturnValue({
      id: 'stu_beta',
      email: 'beta@edunavika.local',
      full_name: 'Beta Student',
      role: 'student',
      grade_number: 12,
      is_active: true,
    });
    const htmlB = studentSettings();
    expect(htmlB).toContain('edunavika_notif_prefs_stu_beta');
    expect(htmlB).not.toContain('edunavika_notif_prefs_stu_alpha');
  });

  it('filters Global Search subjects by active JEE_MAIN and NEET_UG exam scope', () => {
    vi.spyOn(examService, 'getSelectedExam').mockReturnValue('NEET_UG');
    const neetMath = getSearchResults('Mathematics').filter(r => r.type === 'subject');
    expect(neetMath).toHaveLength(0);
    const neetBio = getSearchResults('Biology').filter(r => r.type === 'subject');
    expect(neetBio.length).toBeGreaterThan(0);

    vi.spyOn(examService, 'getSelectedExam').mockReturnValue('JEE_MAIN');
    const jeeBio = getSearchResults('Biology').filter(r => r.type === 'subject');
    expect(jeeBio).toHaveLength(0);
    const jeePhy = getSearchResults('Physics').filter(r => r.type === 'subject');
    expect(jeePhy.length).toBeGreaterThan(0);
  });
});
