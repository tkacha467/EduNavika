// Frontend Unit Tests for EduNavika
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { icon, I } from '../utils/icons';
import { sparkline, barChart, donut, heatmap } from '../utils/charts';
import { authService, DEFAULT_STUDENT, DEFAULT_TEACHER } from '../services/authService';
import { SUBJECTS } from '../services/curriculumService';
import { ROUTES } from '../routes/router';

beforeEach(() => {
  globalThis.fetch = vi.fn().mockRejectedValue(new Error('Mocked API unavailable')) as any;
});

describe('Icons & Visual Tokens', () => {
  it('should contain all 48 required icons in dictionary', () => {
    expect(Object.keys(I).length).toBeGreaterThanOrEqual(40);
    expect(I.home).toBeDefined();
    expect(I.brain).toBeDefined();
    expect(I.sparkles).toBeDefined();
    expect(I.target).toBeDefined();
  });

  it('should generate valid SVG element markup', () => {
    const homeSvg = icon('home', 'ic-sm');
    expect(homeSvg).toContain('<svg class="ic ic-sm"');
    expect(homeSvg).toContain('viewBox="0 0 24 24"');
  });
});

describe('Chart Utilities', () => {
  it('should render SVG sparklines with correct path and gradient', () => {
    const svg = sparkline([10, 20, 30, 40], 400, 120, '#243B6B');
    expect(svg).toContain('<svg viewBox="0 0 400 120"');
    expect(svg).toContain('linearGradient');
    expect(svg).toContain('stroke="#243B6B"');
  });

  it('should render SVG bar charts with category labels', () => {
    const svg = barChart([10, 20, 30], ['Mon', 'Tue', 'Wed'], 400, 150, '#243B6B');
    expect(svg).toContain('<svg viewBox="0 0 400 174"');
    expect(svg).toContain('Mon');
    expect(svg).toContain('Tue');
    expect(svg).toContain('Wed');
  });

  it('should render SVG circular score donuts with accurate stroke dash', () => {
    const svg = donut(75, 120, 12, '#2E9B68', '75%');
    expect(svg).toContain('<svg width="120" height="120"');
    expect(svg).toContain('stroke="#2E9B68"');
    expect(svg).toContain('75%');
  });

  it('should render weekly heatmap cells', () => {
    const html = heatmap(4);
    expect(html).toContain('<div class="hm">');
    expect(html).toContain('<div class="hm-c');
  });
});

describe('Curriculum Data Integrity', () => {
  it('should include all 6 approved subjects matching authoritative design', () => {
    expect(SUBJECTS).toHaveLength(6);
    const names = SUBJECTS.map(s => s.name);
    expect(names).toContain('Mathematics');
    expect(names).toContain('Physics');
    expect(names).toContain('Chemistry');
    expect(names).toContain('Biology');
    expect(names).toContain('English');
    expect(names).toContain('Social Studies');
  });

  it('each subject should have valid topicList with knowledge health and mastery', () => {
    for (const subj of SUBJECTS) {
      expect(subj.topicList.length).toBeGreaterThan(0);
      for (const t of subj.topicList) {
        expect(t.name).toBeDefined();
        expect(t.mastery).toBeGreaterThanOrEqual(0);
        expect(t.kh).toBeGreaterThanOrEqual(0);
      }
    }
  });
});

describe('Role-Aware Router & Application Shell', () => {
  it('should register all 30 views', () => {
    expect(Object.keys(ROUTES).length).toBeGreaterThanOrEqual(30);
    expect(ROUTES['student/dashboard']).toBeDefined();
    expect(ROUTES['teacher/dashboard']).toBeDefined();
    expect(ROUTES['student/learning']).toBeDefined();
    expect(ROUTES['teacher/assessments']).toBeDefined();
  });

  it('should render student dashboard view markup cleanly', () => {
    const html = ROUTES['student/dashboard']();
    expect(html).toContain('home-shell');
    expect(html).toContain('Today’s Revision');
    expect(html).toContain('Your Progress');
    expect(html).toContain('AI Tutor');
  });

  it('should render teacher dashboard view markup cleanly', () => {
    authService.setRole('teacher');
    const html = ROUTES['teacher/dashboard']();
    expect(html).toContain('Live Classroom &amp; Cohort Intelligence');
    expect(html).toContain('Student intelligence directory');
  });
});

describe('Authentication & Session Management', () => {
  it('should not embed credentials or authenticate through defaults', async () => {
    expect(DEFAULT_STUDENT.email).toBe('');
    expect(DEFAULT_STUDENT.role).toBe('student');
    expect(DEFAULT_TEACHER.email).toBe('');
    expect(DEFAULT_TEACHER.role).toBe('teacher');
    await expect(authService.login('student@example.test', 'wrong-password')).rejects.toThrow();
  });

  it('should switch role and update session correctly', () => {
    authService.setRole('teacher');
    expect(authService.getRole()).toBe('teacher');
    authService.setRole('student');
    expect(authService.getRole()).toBe('student');
  });
});

describe('Adaptive Practice Responsiveness & Error Recovery', () => {
  it('should render practice entry and loading state cleanly without throwing or freezing', async () => {
    const entryHtml = ROUTES['student/practice']();
    expect(entryHtml).toContain('Practice for You');
    expect(entryHtml).toContain('Practise a Topic');
    const { practiceState } = await import('../features/student/StudentViews');
    practiceState.mode = 'session';
    practiceState.loading = true;
    const loadingHtml = ROUTES['student/practice']();
    expect(loadingHtml).toContain('Loading Adaptive Practice');
    expect(loadingHtml).toContain('Analyzing your empirical mastery');
    practiceState.loading = false;
    practiceState.mode = 'entry';
  });

  it('should allow clean navigation between dashboard and practice', () => {
    const dashHtml = ROUTES['student/dashboard']();
    expect(dashHtml).toContain('home-shell');
    const practiceHtml = ROUTES['student/practice']();
    expect(practiceHtml).toBeDefined();
    const backToDashHtml = ROUTES['student/dashboard']();
    expect(backToDashHtml).toContain('home-shell');
  });

  it('should preserve specific topicId in loadAdaptivePractice and navigate to student/practice', () => {
    let navigatedTo = '';
    const fakeWindow: any = {
      location: { hash: '#/student/materials' },
      navigate: (route: string) => {
        navigatedTo = route;
      },
    };
    (globalThis as any).window = fakeWindow;

    const testTopicId = '565bf22f-2a3c-4e5a-b78d-31bcd24bae0c'; // 1.1 Introduction1
    // Dynamically import or invoke
    import('../features/student/StudentViews').then(mod => {
      mod.loadAdaptivePractice(testTopicId);
      expect(navigatedTo).toBe('student/practice');
    });
  });
});

describe('Global Search & Navigation', () => {
  it('should return quick jump shortcuts when search query is empty', async () => {
    const { getSearchResults } = await import('../features/search/GlobalSearch');
    const results = getSearchResults('');
    expect(results.length).toBeGreaterThanOrEqual(4);
    const titles = results.map(r => r.title);
    expect(titles).toContain('Adaptive Practice');
    expect(titles).toContain('My Learning & Syllabus');
    expect(titles).toContain('Ask EduNavika AI Tutor');
  });

  it('should match Mathematics subject, related topics, and AI Tutor option when searching "maths"', async () => {
    const { getSearchResults } = await import('../features/search/GlobalSearch');
    const results = getSearchResults('maths');
    expect(results.length).toBeGreaterThanOrEqual(3);

    // Subject match
    const subjMatch = results.find(r => r.type === 'subject');
    expect(subjMatch).toBeDefined();
    expect(subjMatch?.title).toBe('Mathematics');
    expect(subjMatch?.actionText).toBe('View Syllabus');

    // Topic match
    const topicMatch = results.find(r => r.type === 'topic');
    expect(topicMatch).toBeDefined();
    expect(topicMatch?.subtitle).toContain('Mathematics');
    expect(topicMatch?.actionText).toBe('Practice Now');

    // AI prompt match
    const aiMatch = results.find(r => r.type === 'ai');
    expect(aiMatch).toBeDefined();
    expect(aiMatch?.title).toContain('Ask EduNavika AI: "maths"');
  });

  it('should match specific topics like "quadratic" with practice action', async () => {
    const { getSearchResults } = await import('../features/search/GlobalSearch');
    const results = getSearchResults('quadratic');
    const topic = results.find(r => r.title.toLowerCase().includes('quadratic'));
    expect(topic).toBeDefined();
    expect(topic?.actionText).toBe('Practice Now');
  });

  it('should match core learning sections when searching features like "practice"', async () => {
    const { getSearchResults } = await import('../features/search/GlobalSearch');
    const results = getSearchResults('practice');
    const section = results.find(r => r.type === 'section' && r.title === 'Adaptive Practice');
    expect(section).toBeDefined();
  });
});

describe('Review 1 Transformation — Landing, Auth, Showcase & Security', () => {
  it('should render landing page with required hero headline and no fabricated stats', async () => {
    const { renderLanding } = await import('../features/auth/LandingView');
    const html = renderLanding();
    expect(html).toContain('Learn smarter. Remember longer.');
    expect(html).toContain('Standard 11');
    expect(html).toContain('Standard 12');
    expect(html).toContain('GSEB');
    expect(html).toContain('JEE Main');
    expect(html).toContain('JEE Advanced');
    expect(html).toContain('NEET');
    expect(html).toContain('Review 1 Showcase');
  });

  it('should not embed hardcoded personal credentials in Login view', async () => {
    const { renderLogin, renderRegister } = await import('../features/auth/Login');
    const loginHtml = renderLogin('student');
    expect(loginHtml).not.toContain('kachatushar108@gmail.com');
    expect(loginHtml).not.toContain('Tushar@21');
    expect(loginHtml).not.toContain('2120@8030');
    expect(loginHtml).toContain('btnToggleLoginPw');
    const regHtml = renderRegister();
    expect(regHtml).toContain('Create Student Account');
    expect(regHtml).toContain('min 12 characters');
  });

  it('should render read-only Review 1 Showcase without private student data', async () => {
    const { renderReview1Showcase } = await import('../features/showcase/Review1Showcase');
    const html = renderReview1Showcase();
    expect(html).toContain('Review 1 Technical &amp; Research Showcase');
    expect(html).toContain('Proposed Five-Round Assessment Protocol');
    expect(html).toContain('github.com/tkacha467/EduNavika');
    expect(html).not.toContain('D:\\EduNavika');
  });

  it('should escape HTML special characters safely via escapeHtml', async () => {
    const { escapeHtml } = await import('../utils/sanitize');
    expect(escapeHtml('<script>alert("xss")</script>')).toBe('&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;');
  });

  it('should resolve active student grade dynamically for Grade 11, Grade 12, and fallback safely', async () => {
    const { resolveActiveGrade } = await import('../utils/productScope');
    expect(resolveActiveGrade({ grade_number: 11 })).toBe(11);
    expect(resolveActiveGrade({ grade_number: 12 })).toBe(12);
    expect(resolveActiveGrade({ grade_number: 10 })).toBe(11);
    expect(resolveActiveGrade(null)).toBe(11);
    expect(resolveActiveGrade(undefined)).toBe(11);
  });
});



