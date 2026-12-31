import { beforeEach, describe, expect, it } from 'vitest';
import {
  clearStudentViewsExamCache,
  progressState,
  revisionPlanState,
  studentDashboard,
} from '../features/student/StudentViews';
import { intelligenceHubState } from '../features/student/MistakeNotebook';

describe('UI-03 — Simple Mobile-First Student Home & Conditional States', () => {
  beforeEach(() => {
    clearStudentViewsExamCache();
    intelligenceHubState.loading = false;
    intelligenceHubState.error = null;
    intelligenceHubState.data = null;
  });

  it('renders new-student empty state with 4 core destinations and AI Tutor entry', () => {
    const html = studentDashboard();
    expect(html).toContain('Start your first lesson');
    expect(html).toContain('data-go="student/learning"');
    expect(html).toContain('data-go="student/practice"');
    expect(html).toContain('data-go="student/revision"');
    expect(html).toContain('data-go="student/assessments"');
    expect(html).toContain('Ask AI Tutor');
    expect(html).not.toContain('Knowledge DNA');
    expect(html).not.toContain('NOT_READY');
  });

  it('renders revision-due state with scheduled duration and deferred count', () => {
    revisionPlanState.data = {
      student_id: 'stu-1',
      generated_at: '2026-12-31T00:00:00Z',
      total_revisions: 2,
      due_today_count: 2,
      due_this_week_count: 2,
      upcoming_count: 1,
      urgent_count: 1,
      high_count: 1,
      medium_count: 0,
      low_count: 0,
      allocated_study_minutes: 25,
      deferred_count: 1,
      revisions: [],
    };
    const html = studentDashboard();
    expect(html).toContain('Review your recommended topics');
    expect(html).toContain('2 topics to revise today');
    expect(html).toContain('~25 min');
    expect(html).toContain('1 deferred');
  });

  it('renders continuation state when primary action has an approved topic', () => {
    progressState.data = {
      student_id: 'stu-1',
      overall: { total_attempts: 8, overall_accuracy: 75.0 },
    } as any;
    intelligenceHubState.data = {
      primary_action: {
        action_type: 'PRACTICE',
        topic_id: 'top-1',
        target_title: 'Kinematics & Motion',
        reason: 'Continue your chapter practice.',
        evidence_basis: 'OBSERVED_PRACTICE',
        route: 'student/practice?topic=top-1',
        content_availability: { primary_readiness_state: 'PRACTICE_AVAILABLE' },
      },
      teacher_assigned_activities: [],
    } as any;
    const html = studentDashboard();
    expect(html).toContain('Kinematics &amp; Motion');
    expect(html).toContain('75.0% practice accuracy');
    expect(html).toContain('8 completed practice activities');
  });

  it('renders content-unavailable state with Concept Lab alternative', () => {
    intelligenceHubState.data = {
      primary_action: {
        action_type: 'EXPLORE',
        topic_id: null,
        target_title: 'Curriculum Content Pending',
        reason: 'Awaiting review',
        evidence_basis: 'CONTENT_UNAVAILABLE',
        route: 'student/concept-lab',
        content_availability: { primary_readiness_state: 'CONTENT_UNAVAILABLE' },
      },
      teacher_assigned_activities: [],
    } as any;
    const html = studentDashboard();
    expect(html).toContain('Explore another available topic');
    expect(html).toContain('data-go="student/concept-lab"');
    expect(html).toContain('data-go="student/learning"');
  });

  it('never shows caught-up message when revision or progress API fails', () => {
    revisionPlanState.error = 'unavailable';
    progressState.error = 'unavailable';
    const html = studentDashboard();
    expect(html).toContain('Revision data unavailable');
    expect(html).toContain('Progress unavailable');
    expect(html).not.toContain('Your studied topics are up to date');
  });
});
