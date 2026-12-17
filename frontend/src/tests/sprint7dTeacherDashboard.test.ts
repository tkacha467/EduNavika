import { describe, it, expect, beforeEach, vi } from 'vitest';
import {
  teacherDashboardState,
  resetTeacherDashboardState,
  loadTeacherCohorts,
  teacherService,
} from '../services/teacherService';
import { teacherDashboard } from '../features/teacher/TeacherViews';

vi.mock('../services/authService', () => ({
  getCurrentUser: () => ({
    id: 'teacher-1',
    name: 'Prof. Mehta',
    role: 'teacher',
    email: 'mehta@school.edu',
    initials: 'PM',
    school: 'Demo Academy',
  }),
}));

describe('Sprint 7D Teacher Dashboard & Live Service', () => {
  beforeEach(() => {
    resetTeacherDashboardState();
    vi.restoreAllMocks();
  });

  it('renders honest empty state when teacher has 0 assigned cohorts', () => {
    teacherDashboardState.cohortsLoaded = true;
    teacherDashboardState.cohorts = [];
    const html = teacherDashboard();
    expect(html).toContain('No assigned cohorts yet');
    expect(html).toContain('Open Question Review');
    expect(html).toContain('SCIENTIFIC_ML_PREDICTIONS: NOT_READY');
  });

  it('renders N/A for unassessed cohort metrics without fabricating zeros', () => {
    teacherDashboardState.cohortsLoaded = true;
    teacherDashboardState.cohorts = [
      {
        institution_id: 'inst-1',
        institution_name: 'Alpha High',
        academic_year_id: 'ay-1',
        academic_year_label: '2026-27',
        section_id: 'sec-1',
        section_name: 'Section A',
        grade_number: 10,
        subject_id: 'subj-1',
        subject_name: 'Science',
        assignment_role: 'PRIMARY',
        active_enrolled_students: 2,
      },
    ];
    teacherDashboardState.selectedInstitutionId = 'inst-1';
    teacherDashboardState.selectedSectionId = 'sec-1';
    teacherDashboardState.selectedSubjectId = 'subj-1';
    teacherDashboardState.analytics = {
      institution_id: 'inst-1',
      section_id: 'sec-1',
      subject_id: 'subj-1',
      reporting_period_start: '2026-06-01T00:00:00Z',
      reporting_period_end: '2026-12-17T00:00:00Z',
      total_active_enrolled: 2,
      assessed_students: 0,
      unassessed_students: 2,
      total_attempts: 0,
      observed_accuracy_pct: null,
      assessment_participation_pct: 0,
      evidence_sufficiency: 'INSUFFICIENT_DATA',
      unresolved_mistake_count: 0,
      concept_performance: [],
      common_misconceptions: [],
      revision_summary: { due_count: 0, completed_count: 0 },
      intervention_recommendations: [],
      epistemic_contract: {
        observed_evidence_note: 'Observed only',
        deterministic_indicators_note: 'Deterministic only',
        scientific_ml_predictions: {
          model_status: 'NOT_READY',
          authorized_longitudinal_observations: 0,
          forgetting_probabilities_available: false,
        },
      },
    };
    teacherDashboardState.studentsPage = {
      institution_id: 'inst-1',
      section_id: 'sec-1',
      subject_id: 'subj-1',
      total_count: 2,
      limit: 10,
      offset: 0,
      students: [
        {
          student_id: 'stu-1',
          roll_number: 'R-01',
          assessed: false,
          attempt_count: 0,
          observed_accuracy_pct: null,
          unresolved_mistakes: 0,
          due_revisions: 0,
          evidence_sufficiency: 'INSUFFICIENT_DATA',
        },
      ],
    };

    const html = teacherDashboard();
    expect(html).toContain('Alpha High');
    expect(html).toContain('N/A');
    expect(html).toContain('R-01');
    expect(html).toContain('SCIENTIFIC_ML_PREDICTIONS: NOT_READY');
  });

  it('renders populated concept performance, misconceptions, recommendations, and student drill-down', () => {
    teacherDashboardState.cohortsLoaded = true;
    teacherDashboardState.cohorts = [
      {
        institution_id: 'inst-1',
        institution_name: 'Alpha High',
        academic_year_id: 'ay-1',
        academic_year_label: '2026-27',
        section_id: 'sec-1',
        section_name: 'Section A',
        grade_number: 10,
        subject_id: 'subj-1',
        subject_name: 'Physics',
        assignment_role: 'PRIMARY',
        active_enrolled_students: 1,
      },
    ];
    teacherDashboardState.selectedInstitutionId = 'inst-1';
    teacherDashboardState.selectedSectionId = 'sec-1';
    teacherDashboardState.selectedSubjectId = 'subj-1';
    teacherDashboardState.analytics = {
      institution_id: 'inst-1',
      section_id: 'sec-1',
      subject_id: 'subj-1',
      reporting_period_start: '2026-06-01T00:00:00Z',
      reporting_period_end: '2026-12-17T00:00:00Z',
      total_active_enrolled: 1,
      assessed_students: 1,
      unassessed_students: 0,
      total_attempts: 4,
      observed_accuracy_pct: 75,
      assessment_participation_pct: 100,
      evidence_sufficiency: 'SUFFICIENT',
      unresolved_mistake_count: 1,
      concept_performance: [
        {
          topic_id: 'top-1',
          topic_title: 'Laws of Motion',
          chapter_id: 'ch-1',
          attempted_count: 4,
          correct_count: 3,
          observed_accuracy_pct: 75,
          evidence_status: 'OBSERVED',
        },
      ],
      common_misconceptions: [
        {
          question_id: 'q-101',
          topic_id: 'top-1',
          topic_title: 'Laws of Motion',
          incorrect_count: 1,
          affected_students: 1,
        },
      ],
      revision_summary: { due_count: 2, completed_count: 1 },
      intervention_recommendations: [
        { title: 'Review Newton Third Law', priority: 'MEDIUM', rationale: '1 unresolved mistake' },
      ],
      epistemic_contract: {
        observed_evidence_note: 'Observed only',
        deterministic_indicators_note: 'Deterministic only',
        scientific_ml_predictions: {
          model_status: 'NOT_READY',
          authorized_longitudinal_observations: 0,
          forgetting_probabilities_available: false,
        },
      },
    };
    teacherDashboardState.selectedStudentId = 'stu-1';
    teacherDashboardState.drilldown = {
      institution_id: 'inst-1',
      section_id: 'sec-1',
      subject_id: 'subj-1',
      student_id: 'stu-1',
      roll_number: 'R-01',
      enrolled_at: '2026-06-01T00:00:00Z',
      reporting_period_start: '2026-06-01T00:00:00Z',
      reporting_period_end: '2026-12-17T00:00:00Z',
      observed_evidence: {
        attempt_count: 4,
        correct_count: 3,
        observed_accuracy_pct: 75,
        unresolved_mistakes: 1,
        due_revisions: 2,
        evidence_sufficiency: 'SUFFICIENT',
        mistake_resolution_note: 'Verified mistake bank only',
      },
      deterministic_indicators: {
        learning_navigator_primary_action: {
          action_type: 'REVIEW_MISTAKE',
          reason: 'Pending unresolved mistake in Laws of Motion',
        },
      },
      scientific_ml_predictions: {
        model_status: 'NOT_READY',
        authorized_longitudinal_observations: 0,
        forgetting_probabilities_available: false,
      },
    };

    const html = teacherDashboard();
    expect(html).toContain('Laws of Motion');
    expect(html).toContain('75%');
    expect(html).toContain('Review Newton Third Law');
    expect(html).toContain('Student Drill-Down');
    expect(html).toContain('REVIEW_MISTAKE');
    expect(html).toContain('Model status: NOT_READY');
  });

  it('ignores late cohort responses after resetTeacherDashboardState (account switch)', async () => {
    let resolveFn!: (v: any) => void;
    vi.spyOn(teacherService, 'getMyCohorts').mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveFn = resolve;
        })
    );

    const pending = loadTeacherCohorts();
    resetTeacherDashboardState();
    resolveFn([
      {
        institution_id: 'stale-inst',
        institution_name: 'Stale School',
        academic_year_id: 'ay-stale',
        academic_year_label: '2025-26',
        section_id: 'sec-stale',
        section_name: 'Z',
        grade_number: 10,
        subject_id: 'subj-stale',
        subject_name: 'Math',
        assignment_role: 'PRIMARY',
        active_enrolled_students: 5,
      },
    ]);
    await pending;

    expect(teacherDashboardState.cohorts).toHaveLength(0);
    expect(teacherDashboardState.cohortsLoaded).toBe(false);
  });
});
