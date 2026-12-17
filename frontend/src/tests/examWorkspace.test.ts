import { describe, it, expect, beforeEach } from 'vitest';
import {
  examWorkspaceState,
  renderStudentExamWorkspace,
  formatDuration,
} from '../features/student/ExamWorkspace';

describe('ExamWorkspace UI (Sprint 1 Batch 3)', () => {
  beforeEach(() => {
    examWorkspaceState.phase = 'DASHBOARD';
    examWorkspaceState.loading = false;
    examWorkspaceState.error = null;
    examWorkspaceState.standards = [];
    examWorkspaceState.sessions = [];
    examWorkspaceState.activeSession = null;
    examWorkspaceState.results = null;
    examWorkspaceState.confirmSubmitOpen = false;
    examWorkspaceState.reviewFilter = 'all';
  });

  it('formats countdown durations accurately', () => {
    expect(formatDuration(0)).toBe('00:00');
    expect(formatDuration(125)).toBe('02:05');
    expect(formatDuration(3665)).toBe('01:01:05');
  });

  it('renders curriculum dashboard with honest availability states', () => {
    examWorkspaceState.standards = [
      {
        standard_id: 'std-11',
        grade_number: 11,
        name: 'Standard 11',
        subjects: [
          {
            subject_id: 'sub-phy',
            name: 'Physics',
            code: 'PHY11',
            chapter_count: 2,
            approved_question_count: 10,
            chapters: [
              {
                chapter_id: 'ch-1',
                chapter_number: 1,
                title: 'Units and Measurements',
                topic_count: 3,
                concept_count: 3,
                approved_question_count: 10,
                validated_learning_content_count: 0,
                content_publication_status: 'QUESTIONS_AVAILABLE',
              },
              {
                chapter_id: 'ch-2',
                chapter_number: 2,
                title: 'Motion in a Straight Line',
                topic_count: 4,
                concept_count: 4,
                approved_question_count: 0,
                validated_learning_content_count: 0,
                content_publication_status: 'STRUCTURE_ACTIVE_CONTENT_PENDING_REVIEW',
              },
            ],
          },
        ],
      },
    ];
    examWorkspaceState.selectedStandardId = 'std-11';
    examWorkspaceState.selectedSubjectId = 'sub-phy';
    examWorkspaceState.selectedChapterIds = ['ch-1'];
    examWorkspaceState.availability = {
      chapter_ids: ['ch-1'],
      total_eligible_questions: 10,
      unseen_questions: 8,
      previously_attempted_questions: 2,
    };

    const html = renderStudentExamWorkspace();
    expect(html).toContain('Units and Measurements');
    expect(html).toContain('Practice (10)');
    expect(html).toContain('Study Pending');
    expect(html).toContain('No Practice Qs');
    expect(html).toContain('Structure Only');
    expect(html).toContain('Fresh Unseen Questions: <strong>8</strong>');
  });

  it('renders active CBT without leaking answers or difficulty bands', () => {
    examWorkspaceState.phase = 'ACTIVE_CBT';
    examWorkspaceState.remainingSeconds = 900;
    examWorkspaceState.saveStatus = 'SAVED';
    examWorkspaceState.saveStatusText = 'Saved';
    examWorkspaceState.activeSession = {
      session_id: 'sess-1',
      exam_code: 'NCERT_CHAPTER',
      mode: 'COMBINED_CHAPTERS',
      status: 'IN_PROGRESS',
      started_at: '2026-12-11T10:00:00Z',
      expires_at: '2026-12-11T10:20:00Z',
      duration_seconds: 1200,
      time_remaining_seconds: 900,
      total_questions: 1,
      questions: [
        {
          question_id: 'q-1',
          order: 1,
          question_type: 'SCQ',
          question_text: 'What is the SI unit of force?',
          options: [
            { key: 'A', text: 'Newton' },
            { key: 'B', text: 'Joule' },
          ],
          chapter_title: 'Laws of Motion',
          saved_response: {
            selected_options: ['A'],
            numerical_value: null,
            status: 'ANSWERED',
            time_spent_seconds: 12,
          },
        },
      ],
    };

    const html = renderStudentExamWorkspace();
    expect(html).toContain('What is the SI unit of force?');
    expect(html).toContain('data-save-status="SAVED"');
    expect(html).toContain('15:00');
    expect(html).not.toContain('correct_answer');
    expect(html).not.toContain('Explanation:');
  });

  it('renders results with honest evidence badges and mistake review', () => {
    examWorkspaceState.phase = 'RESULTS';
    examWorkspaceState.results = {
      session_id: 'sess-1',
      status: 'SUBMITTED',
      exam_code: 'NCERT_CHAPTER',
      mode: 'SINGLE_CHAPTER',
      submitted_at: '2026-12-11T10:15:00Z',
      total_score: 3,
      max_possible_score: 8,
      correct_count: 1,
      incorrect_count: 1,
      unattempted_count: 0,
      accuracy: 0.5,
      time_consumed_seconds: 95,
      chapter_performance: [
        {
          chapter_id: 'ch-1',
          chapter_title: 'Units and Measurements',
          attempted: 2,
          correct: 1,
          accuracy: 0.5,
          evidence_status: 'NEEDS_PRACTICE',
        },
      ],
      concept_performance: [
        {
          topic_id: 't-1',
          concept_title: 'Dimensional Analysis',
          attempted: 1,
          correct: 1,
          accuracy: 1.0,
          evidence_status: 'INSUFFICIENT_EVIDENCE',
        },
      ],
      recommendations: ["Practice more questions in 'Units and Measurements' (observed 1/2 correct)."],
      question_review: [
        {
          order: 1,
          question_id: 'q-1',
          question_text: 'Sample question',
          options: [],
          chapter_title: 'Units and Measurements',
          topic_title: 'Dimensional Analysis',
          selected_options: ['B'],
          numerical_value: null,
          correct_answer: 'A',
          is_correct: false,
          points_awarded: -1,
          solution: 'Option A is correct.',
          ncert_citation: 'NCERT Class 11 Ch 1',
        },
      ],
      analytics_note: 'Observed examination performance only; not a calibrated mastery or forgetting probability.',
    };

    const html = renderStudentExamWorkspace();
    expect(html).toContain('Needs Practice');
    expect(html).toContain('Insufficient Evidence');
    expect(html).toContain('Option A is correct.');
    expect(html).toContain('NCERT Class 11 Ch 1');
  });
});
