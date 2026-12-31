import { describe, expect, it, beforeEach } from 'vitest';
import {
  aggregateSubjectPerformance,
  examHistoryState,
  progressState,
  studentAnalytics,
  studentKnowledge,
} from '../features/student/StudentViews';
import {
  examWorkspaceState,
  renderStudentExamWorkspace,
} from '../features/student/ExamWorkspace';
import {
  mistakeNotebookState,
  studentMistakeNotebook,
} from '../features/student/MistakeNotebook';

describe('UI-08 Student Progress, Examination Results & Analytics Semantics', () => {
  beforeEach(() => {
    progressState.data = undefined;
    progressState.loading = false;
    progressState.error = null;
    examHistoryState.sessions = [];
    examHistoryState.loading = false;
    examHistoryState.loadedOnce = true;
    examHistoryState.error = null;
    mistakeNotebookState.entries = [];
    mistakeNotebookState.error = null;
    mistakeNotebookState.summary = {
      total_entries: 0,
      unresolved_count: 0,
      resolved_count: 0,
      repeated_count: 0,
      unattempted_count: 0,
    };
  });

  it('handles zero-attempt student cleanly without 0% accuracy or ML jargon', () => {
    progressState.data = {
      student_id: 'stu-zero',
      overall: {
        total_attempts: 0,
        correct_attempts: 0,
        overall_accuracy: 0,
        topics_studied: 0,
        total_topics_available: 4,
        mastery_distribution: { unassessed: 4, novice: 0, developing: 0, proficient: 0, mastered: 0 },
        overall_trend: 'INSUFFICIENT_DATA',
        subject_name: 'Physics',
      },
      topics: [
        {
          topic_id: 't1',
          topic_title: 'Units and Measurements',
          subject_name: 'Physics',
          total_attempts: 0,
          correct_attempts: 0,
          accuracy: 0,
          mastery_level: 'UNASSESSED',
          trend: 'INSUFFICIENT_DATA',
          retention_risk: 'LOW',
          recommended_action: 'PRACTICE',
          recommended_difficulty: 'EASY',
        },
      ],
      strengths_weaknesses: { strengths: [], weaknesses: [], developing: [], unassessed_count: 4 },
      learning_journey: [],
    };

    const html = studentAnalytics();
    expect(html).toContain('Not yet assessed');
    expect(html).toContain('Start practising to see your progress');
    expect(html).toContain('No attempts yet');
    expect(html).toContain("You haven't completed a test yet.");
    expect(html).not.toContain('Calibrated Forgetting Probability');
    expect(html).not.toContain('Learning-Rate Estimation');
    expect(html).not.toContain('Five-Round Longitudinal Controller');
  });

  it('renders error state distinctly without showing 0% or poor performance', () => {
    progressState.data = undefined;
    progressState.loading = false;
    progressState.error = 'unavailable';

    const html = studentAnalytics();
    expect(html).toContain("We couldn't load your progress. Please try again.");
    expect(html).not.toContain('Observed Practice Accuracy');
    expect(html).not.toContain('>0%<');
  });

  it('aggregates subject performance with denominator-zero safety and sample counts', () => {
    const rows = aggregateSubjectPerformance([
      { subject_name: 'Physics', total_attempts: 3, correct_attempts: 2 },
      { subject_name: 'Physics', total_attempts: 1, correct_attempts: 1 },
      { subject_name: 'Chemistry', total_attempts: 0, correct_attempts: 0 },
    ]);
    expect(rows).toEqual([
      {
        subjectName: 'Physics',
        attempted: 4,
        correct: 3,
        accuracy: 75,
        topicsPracticed: 2,
        totalTopics: 2,
      },
      {
        subjectName: 'Chemistry',
        attempted: 0,
        correct: 0,
        accuracy: null,
        topicsPracticed: 0,
        totalTopics: 1,
      },
    ]);
  });

  it('distinguishes in-progress, expired, and submitted sessions in examination history', () => {
    progressState.data = {
      student_id: 'stu-1',
      overall: {
        total_attempts: 2,
        correct_attempts: 1,
        overall_accuracy: 50,
        topics_studied: 1,
        total_topics_available: 2,
        mastery_distribution: { unassessed: 1, novice: 0, developing: 1, proficient: 0, mastered: 0 },
        overall_trend: 'STABLE',
      },
      topics: [],
      strengths_weaknesses: { strengths: [], weaknesses: [], developing: [], unassessed_count: 1 },
      learning_journey: [],
    };
    examHistoryState.sessions = [
      {
        session_id: 's-open',
        exam_code: 'JEE_MAIN',
        mode: 'SINGLE_CHAPTER',
        status: 'IN_PROGRESS',
        total_questions: 5,
        total_score: null,
        max_possible_score: 20,
        started_at: '2026-12-31T05:00:00Z',
      },
      {
        session_id: 's-done',
        exam_code: 'NEET_UG',
        mode: 'SINGLE_CHAPTER',
        status: 'SUBMITTED',
        total_questions: 3,
        total_score: -1,
        max_possible_score: 12,
        started_at: '2026-12-30T05:00:00Z',
      },
    ];

    const html = studentAnalytics();
    expect(html).toContain('In Progress');
    expect(html).toContain('Pending submission');
    expect(html).toContain('Submitted');
    expect(html).toContain('-1 / 12');
  });

  it('displays negative examination scores without clamping and separates score % from attempted accuracy', () => {
    examWorkspaceState.phase = 'RESULTS';
    examWorkspaceState.results = {
      session_id: 'sess-neg',
      status: 'EXPIRED',
      exam_code: 'JEE_MAIN',
      mode: 'SINGLE_CHAPTER',
      submitted_at: '2026-12-31T05:10:00Z',
      total_score: -2,
      max_possible_score: 8,
      correct_count: 0,
      incorrect_count: 2,
      unattempted_count: 0,
      accuracy: 0,
      time_consumed_seconds: 120,
      chapter_performance: [],
      concept_performance: [],
      recommendations: [],
      question_review: [],
      analytics_note: 'Official backend scoring.',
    };

    const html = renderStudentExamWorkspace();
    expect(html).toContain('Auto-Submitted (Time Expired)');
    expect(html).toContain('-2 / 8');
    expect(html).toContain('Percentage of Max Marks: -25%');
    expect(html).toContain('Accuracy (Attempted)');
  });

  it('renders Topic Progress with plain labels and Mistake Notebook empty state', () => {
    progressState.data = {
      student_id: 'stu-plain',
      overall: {
        total_attempts: 4,
        correct_attempts: 3,
        overall_accuracy: 75,
        topics_studied: 1,
        total_topics_available: 2,
        mastery_distribution: { unassessed: 1, novice: 0, developing: 0, proficient: 1, mastered: 0 },
        overall_trend: 'IMPROVING',
      },
      topics: [
        {
          topic_id: 't-phys',
          topic_title: 'SI Base Units',
          subject_name: 'Physics',
          total_attempts: 4,
          correct_attempts: 3,
          accuracy: 75,
          mastery_level: 'PROFICIENT',
          trend: 'IMPROVING',
          retention_risk: 'LOW',
          recommended_action: 'CONTINUE',
          recommended_difficulty: 'MEDIUM',
        },
      ],
      strengths_weaknesses: { strengths: [], weaknesses: [], developing: [], unassessed_count: 1 },
      learning_journey: [],
    };
    const kHtml = studentKnowledge();
    expect(kHtml).toContain('Doing Well');
    expect(kHtml).toContain('Model Status: NOT_READY (MODEL_UNAVAILABLE)');

    const mnHtml = studentMistakeNotebook();
    expect(mnHtml).toContain('No mistakes recorded yet');
  });
});
