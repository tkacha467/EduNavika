import { describe, expect, it, beforeEach } from 'vitest';
import { NAV } from '../layouts/AppShell';
import {
  filterTeacherStudents,
  teacherDashboard,
  teacherRosterUiState,
  teacherStudents,
} from '../features/teacher/TeacherViews';
import {
  resetTeacherDashboardState,
  teacherDashboardState,
} from '../services/teacherService';

describe('UI-10 Teacher Intelligence & Academic Workspace', () => {
  beforeEach(() => {
    resetTeacherDashboardState();
    teacherRosterUiState.search = '';
    teacherRosterUiState.statusFilter = 'ALL';
  });

  it('organizes teacher navigation around simplified Workspace, Academic, and Account groups', () => {
    const labels = NAV.teacher.flatMap((g) => g.items.map((i) => i.label));
    expect(labels).toEqual([
      'Home',
      'Classes',
      'Students',
      'Assessments',
      'Question Review',
      'Progress',
      'Profile',
    ]);
  });

  it('filters enrolled students by assessment status, attention need, and roll search', () => {
    const roster = [
      {
        student_id: 's1',
        roll_number: '11A-01',
        assessed: true,
        unresolved_mistakes: 2,
        due_revisions: 1,
        observed_accuracy_pct: 55,
      },
      {
        student_id: 's2',
        roll_number: '11A-02',
        assessed: false,
        unresolved_mistakes: 0,
        due_revisions: 0,
        observed_accuracy_pct: null,
      },
      {
        student_id: 's3',
        roll_number: '11A-03',
        assessed: true,
        unresolved_mistakes: 0,
        due_revisions: 0,
        observed_accuracy_pct: 90,
      },
    ];

    teacherRosterUiState.statusFilter = 'ASSESSED';
    expect(filterTeacherStudents(roster).map((s) => s.roll_number)).toEqual(['11A-01', '11A-03']);

    teacherRosterUiState.statusFilter = 'UNASSESSED';
    expect(filterTeacherStudents(roster).map((s) => s.roll_number)).toEqual(['11A-02']);

    teacherRosterUiState.statusFilter = 'NEEDS_ATTENTION';
    expect(filterTeacherStudents(roster).map((s) => s.roll_number)).toEqual(['11A-01']);

    teacherRosterUiState.statusFilter = 'ALL';
    teacherRosterUiState.search = '03';
    expect(filterTeacherStudents(roster).map((s) => s.roll_number)).toEqual(['11A-03']);
  });

  it('renders responsive student directory cards and table on Teacher Home and Students', () => {
    teacherDashboardState.cohortsLoaded = true;
    teacherDashboardState.cohorts = [
      {
        institution_id: 'inst-1',
        institution_name: 'Navika Academy',
        academic_year_id: 'ay-1',
        academic_year_label: '2026-27',
        section_id: 'sec-a',
        section_name: 'Section A',
        grade_number: 11,
        subject_id: 'sub-1',
        subject_name: 'Physics',
        assignment_role: 'PRIMARY',
        active_enrolled_students: 2,
      },
    ];
    teacherDashboardState.selectedInstitutionId = 'inst-1';
    teacherDashboardState.selectedSectionId = 'sec-a';
    teacherDashboardState.selectedSubjectId = 'sub-1';
    teacherDashboardState.studentsPage = {
      institution_id: 'inst-1',
      section_id: 'sec-a',
      subject_id: 'sub-1',
      total_count: 2,
      limit: 10,
      offset: 0,
      students: [
        {
          student_id: 's1',
          roll_number: '11A-01',
          assessed: true,
          attempt_count: 3,
          observed_accuracy_pct: 66.7,
          unresolved_mistakes: 1,
          due_revisions: 0,
          evidence_sufficiency: 'LOW_SAMPLE',
        },
      ],
    };

    const dashHtml = teacherDashboard();
    expect(dashHtml).toContain('Class Overview');
    expect(dashHtml).toContain('teacher-student-cards');
    expect(dashHtml).toContain('teacher-student-table-wrap');
    expect(dashHtml).toContain('data-td-inspect-student="s1"');

    const stuHtml = teacherStudents();
    expect(stuHtml).toContain('id="teacherStudentSearch"');
    expect(stuHtml).toContain('id="teacherStudentFilter"');
    expect(stuHtml).toContain('data-td-inspect-student="s1"');
  });

  it('renders clean error recovery state when teacher cohorts fail to load', () => {
    teacherDashboardState.cohortsLoaded = false;
    teacherDashboardState.loadingCohorts = false;
    teacherDashboardState.error = 'Network error';
    const html = teacherDashboard();
    expect(html).toContain('Unable to load live teacher intelligence');
    expect(html).toContain('id="td-retry-btn"');
  });
});
