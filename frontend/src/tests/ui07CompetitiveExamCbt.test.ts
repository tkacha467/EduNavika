import { describe, expect, it, beforeEach } from 'vitest';
import {
  examWorkspaceState,
  renderStudentExamWorkspace,
} from '../features/student/ExamWorkspace';
import {
  pyqWorkspaceState,
  renderStudentPyqWorkspace,
} from '../features/student/PyqWorkspace';

describe('UI-07 Competitive Examination, PYQ & Mobile-First CBT Workspace', () => {
  beforeEach(() => {
    examWorkspaceState.phase = 'DASHBOARD';
    examWorkspaceState.loading = false;
    examWorkspaceState.actionBusy = false;
    examWorkspaceState.error = null;
    examWorkspaceState.instructionsOpen = false;
    examWorkspaceState.instructionsAcknowledged = false;
    examWorkspaceState.mobilePaletteOpen = false;
    examWorkspaceState.confirmSubmitOpen = false;
    examWorkspaceState.saveStatus = 'IDLE';
    examWorkspaceState.saveStatusText = 'Ready';
    examWorkspaceState.lastFailedSaveStatus = null;
    examWorkspaceState.remainingSeconds = 1200;
    examWorkspaceState.activeSession = null;
    examWorkspaceState.results = null;
    examWorkspaceState.standards = [
      {
        standard_id: 'std-11',
        grade_number: 11,
        name: 'Class 11',
        subjects: [
          {
            subject_id: 'sub-phys',
            name: 'Physics',
            code: 'PHYS-11',
            chapter_count: 1,
            approved_question_count: 10,
            chapters: [
              {
                chapter_id: 'ch-1',
                chapter_number: 1,
                title: 'Units and Measurements',
                topic_count: 2,
                concept_count: 2,
                approved_question_count: 10,
                validated_learning_content_count: 1,
                formal_assessment_eligible_count: 10,
                readiness_flags: ['LEARNING_AVAILABLE', 'PRACTICE_AVAILABLE', 'ASSESSMENT_AVAILABLE'],
                content_publication_status: 'PUBLISHED',
              },
            ],
          },
        ],
      },
    ];
    examWorkspaceState.selectedStandardId = 'std-11';
    examWorkspaceState.selectedSubjectId = 'sub-phys';
    examWorkspaceState.selectedChapterIds = ['ch-1'];
  });

  it('renders responsive dashboard grid and gated instructions acknowledgment', () => {
    examWorkspaceState.instructionsOpen = true;
    examWorkspaceState.instructionsAcknowledged = false;
    const html = renderStudentExamWorkspace();
    expect(html).toContain('exam-dashboard-grid');
    expect(html).toContain('id="examInstructionsBox"');
    expect(html).toContain('id="examInstructionsAck"');
    expect(html).toContain('id="btnConfirmStartExam" disabled');

    examWorkspaceState.instructionsAcknowledged = true;
    const htmlAck = renderStudentExamWorkspace();
    expect(htmlAck).not.toContain('id="btnConfirmStartExam" disabled');
  });

  it('renders mobile-first CBT layout, collapsible palette, retry button, and timer warnings', () => {
    examWorkspaceState.phase = 'ACTIVE_CBT';
    examWorkspaceState.remainingSeconds = 45;
    examWorkspaceState.saveStatus = 'FAILED';
    examWorkspaceState.saveStatusText = 'Save failed — retry';
    examWorkspaceState.confirmSubmitOpen = true;
    examWorkspaceState.activeSession = {
      session_id: 'sess-ui07',
      exam_code: 'JEE_MAIN',
      mode: 'SINGLE_CHAPTER',
      status: 'IN_PROGRESS',
      started_at: '2026-12-31T05:00:00Z',
      expires_at: '2026-12-31T05:20:00Z',
      duration_seconds: 1200,
      time_remaining_seconds: 45,
      total_questions: 2,
      questions: [
        {
          question_id: 'q1',
          order: 1,
          question_type: 'SCQ',
          question_text: 'Dimension of force is?',
          options: [
            { key: 'A', text: 'MLT^-2' },
            { key: 'B', text: 'ML^2T^-2' },
          ],
          chapter_title: 'Units and Measurements',
          saved_response: {
            selected_options: ['A'],
            numerical_value: null,
            status: 'ANSWERED',
            time_spent_seconds: 10,
          },
        },
        {
          question_id: 'q2',
          order: 2,
          question_type: 'SCQ',
          question_text: 'SI unit of current?',
          options: [
            { key: 'A', text: 'Ampere' },
            { key: 'B', text: 'Volt' },
          ],
          chapter_title: 'Units and Measurements',
          saved_response: {
            selected_options: [],
            numerical_value: null,
            status: 'UNANSWERED',
            time_spent_seconds: 0,
          },
        },
      ],
    };

    const html = renderStudentExamWorkspace();
    expect(html).toContain('exam-cbt-grid');
    expect(html).toContain('exam-timer-critical');
    expect(html).toContain('id="btnRetrySave"');
    expect(html).toContain('id="btnToggleMobilePalette"');
    expect(html).toContain('is-collapsed');
    expect(html).toContain('Unanswered: <strong>1</strong>');
    expect(html).not.toContain('correct_answer');
  });

  it('shows expiry notice when remainingSeconds reaches zero', () => {
    examWorkspaceState.phase = 'ACTIVE_CBT';
    examWorkspaceState.remainingSeconds = 0;
    examWorkspaceState.activeSession = {
      session_id: 'sess-exp',
      exam_code: 'NEET_UG',
      mode: 'SINGLE_CHAPTER',
      status: 'IN_PROGRESS',
      started_at: '2026-12-31T05:00:00Z',
      expires_at: '2026-12-31T05:00:00Z',
      duration_seconds: 600,
      time_remaining_seconds: 0,
      total_questions: 1,
      questions: [
        {
          question_id: 'q1',
          order: 1,
          question_type: 'SCQ',
          question_text: 'Sample expired test question',
          options: [{ key: 'A', text: 'Option A' }],
          saved_response: {
            selected_options: [],
            numerical_value: null,
            status: 'UNANSWERED',
            time_spent_seconds: 0,
          },
        },
      ],
    };

    const html = renderStudentExamWorkspace();
    expect(html).toContain('Time expired — submitting your saved answers...');
  });

  it('renders PYQ workspace with responsive paper grid and scrollable table wrapper', () => {
    pyqWorkspaceState.loading = false;
    pyqWorkspaceState.mode = 'PAPER_ARCHIVE';
    pyqWorkspaceState.selectedFamily = 'JEE_MAIN';
    pyqWorkspaceState.papers = [
      {
        paper_id: 'p1',
        exam_family: 'JEE_MAIN',
        year: 2025,
        session: 'Jan Session',
        shift: 'Shift 1',
        paper_code: 'B1',
        language: 'EN',
        examination_authority: 'NTA',
        availability_status: 'AVAILABLE',
        official_answer_key_verified: true,
        marking_scheme: { rule: '+4/-1' },
        simulation_eligible: true,
        verified_question_count: 30,
        review_pending_count: 0,
      } as any,
    ];
    pyqWorkspaceState.conceptStats = [
      {
        topic_title: 'SI Units',
        chapter_title: 'Units and Measurements',
        subject_name: 'Physics',
        verified_question_count: 5,
        covered_paper_count: 2,
        normalized_questions_per_verified_paper: 2.5,
      } as any,
    ];

    const html = renderStudentPyqWorkspace();
    expect(html).toContain('pyq-papers-grid');
    expect(html).toContain('tbl-wrap');
  });
});
