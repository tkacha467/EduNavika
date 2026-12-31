import { beforeEach, describe, expect, it } from 'vitest';
import {
  clearStudentViewsExamCache,
  mapRevisionPriorityLabel,
  mapRevisionReasonText,
  revisionPlanState,
  studentRevision,
} from '../features/student/StudentViews';

function localToday(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

describe('UI-05 — Personalized Revision Planner, Budget Selector & Weekly Calendar', () => {
  beforeEach(() => {
    clearStudentViewsExamCache();
  });

  it('maps revision priorities and reason codes to student-friendly copy', () => {
    expect(mapRevisionPriorityLabel('URGENT').label).toBe('Revise today');
    expect(mapRevisionPriorityLabel('HIGH').label).toBe('Revise soon');
    expect(mapRevisionPriorityLabel('MEDIUM').label).toBe('Regular revision');

    expect(mapRevisionReasonText({ is_overdue: true, reason_codes: [] })).toBe('Revision is overdue.');
    expect(mapRevisionReasonText({ reason_codes: ['RECENT_MISTAKE'] })).toBe('Recent practice shows some mistakes.');
    expect(mapRevisionReasonText({ scheduling_status: 'DEFERRED', reason_codes: [] })).toBe(
      "This activity does not fit today's available study time.",
    );
    expect(mapRevisionReasonText({ reason_codes: ['UNKNOWN_CODE'] })).toBe('This topic is due for revision.');
  });

  it('renders scheduled items, deferred Revise Later section, study-time presets, and weekly calendar', () => {
    const today = localToday();
    revisionPlanState.data = {
      student_id: 'stu-1',
      generated_at: new Date().toISOString(),
      total_revisions: 2,
      due_today_count: 1,
      due_this_week_count: 1,
      upcoming_count: 0,
      urgent_count: 1,
      high_count: 0,
      medium_count: 1,
      low_count: 0,
      allocated_study_minutes: 20,
      unallocated_study_minutes: 25,
      deferred_count: 1,
      daily_budget_minutes: 45,
      revisions: [
        {
          topic_id: 'top_1',
          topic_title: "Newton's Second Law",
          subject_name: 'Physics',
          mastery_level: 'DEVELOPING',
          accuracy: 50,
          retention_risk: 'MODERATE',
          priority: 'URGENT',
          scheduled_date: today,
          recommended_revision_at: new Date().toISOString(),
          days_until_due: 0,
          is_due_today: true,
          is_overdue: true,
          urgency_tier: 'TODAY',
          reason: 'Overdue',
          recommended_action: 'GUIDED_PRACTICE',
          recommended_difficulty: 'GUIDED',
          estimated_duration_minutes: 20,
          scheduling_status: 'SCHEDULED',
          reason_codes: ['OVERDUE'],
        },
        {
          topic_id: 'top_2',
          topic_title: 'Quantum Numbers',
          subject_name: 'Chemistry',
          mastery_level: 'DEVELOPING',
          accuracy: 70,
          retention_risk: 'LOW',
          priority: 'MEDIUM',
          scheduled_date: today,
          recommended_revision_at: new Date().toISOString(),
          days_until_due: 0,
          is_due_today: false,
          is_overdue: false,
          urgency_tier: 'THIS_WEEK',
          reason: 'Deferred',
          recommended_action: 'GUIDED_PRACTICE',
          recommended_difficulty: 'GUIDED',
          estimated_duration_minutes: 20,
          scheduling_status: 'DEFERRED',
          deferred_reason: 'Does not fit within 45 min budget',
          reason_codes: ['CAPACITY_DEFERRED'],
        },
      ],
    };

    const html = studentRevision();
    expect(html).toContain('Available Study Time Today');
    expect(html).toContain('data-budget-preset="0"');
    expect(html).toContain('data-budget-preset="45"');
    expect(html).toContain('Newton&#39;s Second Law');
    expect(html).toContain('Revise today');
    expect(html).toContain('data-rev-complete="top_1"');
    expect(html).toContain('Revise Later (1)');
    expect(html).toContain('Quantum Numbers');
    expect(html).toContain('Weekly Revision Calendar');
    expect(html).not.toContain('NOT_READY');
    expect(html).not.toContain('CAPACITY_DEFERRED');
  });

  it('handles zero-minute budget, empty history, completed section, and API error states honestly', () => {
    revisionPlanState.error = 'unavailable';
    const errHtml = studentRevision();
    expect(errHtml).toContain('We couldn’t load your revision plan. Try again.');
    expect(errHtml).not.toContain('You’re all caught up');

    revisionPlanState.error = null;
    revisionPlanState.data = {
      student_id: 'stu-1',
      generated_at: new Date().toISOString(),
      total_revisions: 0,
      due_today_count: 0,
      due_this_week_count: 0,
      upcoming_count: 0,
      urgent_count: 0,
      high_count: 0,
      medium_count: 0,
      low_count: 0,
      revisions: [],
    };
    const emptyHtml = studentRevision();
    expect(emptyHtml).toContain('Complete a few learning activities to receive revision recommendations.');

    revisionPlanState.budgetMinutes = 0;
    revisionPlanState.data = {
      ...revisionPlanState.data,
      total_revisions: 1,
      deferred_count: 1,
      revisions: [
        {
          topic_id: 'top_2',
          topic_title: 'Quantum Numbers',
          subject_name: 'Chemistry',
          mastery_level: 'DEVELOPING',
          accuracy: 70,
          retention_risk: 'LOW',
          priority: 'MEDIUM',
          scheduled_date: localToday(),
          recommended_revision_at: new Date().toISOString(),
          days_until_due: 0,
          is_due_today: false,
          is_overdue: false,
          urgency_tier: 'THIS_WEEK',
          reason: 'Deferred',
          recommended_action: 'GUIDED_PRACTICE',
          recommended_difficulty: 'GUIDED',
          estimated_duration_minutes: 20,
          scheduling_status: 'DEFERRED',
        },
      ],
    };
    const zeroHtml = studentRevision();
    expect(zeroHtml).toContain('No activities fit your selected study time.');
    expect(zeroHtml).toContain('Revise Later (1)');
  });
});
