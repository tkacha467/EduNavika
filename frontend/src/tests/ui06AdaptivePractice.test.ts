import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  clearStudentViewsExamCache,
  ei3CatalogState,
  practiceState,
  studentPractice,
  submitPracticeAnswer,
} from '../features/student/StudentViews';
import { adaptiveService } from '../services/adaptiveService';
import * as examService from '../services/examService';

describe('UI-06 — Mobile-First Adaptive Practice & Question Experience', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    clearStudentViewsExamCache();
  });

  it('renders clean Practice entry modes and filters topic picker by active exam scope', () => {
    ei3CatalogState.loaded = true;
    ei3CatalogState.standards = [
      {
        grade_number: 11,
        subjects: [
          { subject_id: 'phy11', name: 'Physics', chapter_count: 1, chapters: [] },
          { subject_id: 'mat11', name: 'Mathematics', chapter_count: 0, chapters: [] },
          { subject_id: 'bio11', name: 'Biology', chapter_count: 0, chapters: [] },
        ],
      },
    ];
    practiceState.topicPickerOpen = true;
    vi.spyOn(examService, 'getSelectedExam').mockReturnValue('JEE_MAIN');

    const html = studentPractice();
    expect(html).toContain('Practice for You');
    expect(html).toContain('Practise a Topic');
    expect(html).toContain('Review Mistakes');
    expect(html).toContain('Check Your Understanding');
    expect(html).toContain('Physics');
    expect(html).toContain('Mathematics');
    expect(html).not.toContain('Biology');
  });

  it('renders single-correct MCQ, multi-select, and numerical question types without leaking answers', () => {
    practiceState.mode = 'session';
    practiceState.topicTitle = 'SI Base Units';
    practiceState.questions = [
      {
        id: 'q1',
        topic_id: 't1',
        question_type: 'MCQ',
        question: 'SI base unit of mass?',
        options: ['Gram', 'Kilogram'],
      },
      {
        id: 'q2',
        topic_id: 't1',
        question_type: 'MULTI_SELECT',
        question: 'Select SI base units:',
        options: ['Metre', 'Second', 'Newton'],
      },
      {
        id: 'q3',
        topic_id: 't1',
        question_type: 'NUMERICAL',
        question: 'How many SI base units are there?',
        options: [],
      },
    ];

    practiceState.currentIndex = 0;
    const mcqHtml = studentPractice();
    expect(mcqHtml).toContain('role="radiogroup"');
    expect(mcqHtml).toContain('role="radio"');
    expect(mcqHtml).not.toContain('38.5%');
    expect(mcqHtml).not.toContain('NOVICE');

    practiceState.currentIndex = 1;
    const multiHtml = studentPractice();
    expect(multiHtml).toContain('role="checkbox"');

    practiceState.currentIndex = 2;
    const numHtml = studentPractice();
    expect(numHtml).toContain('id="practiceNumericalInput"');
  });

  it('renders student-friendly feedback, unavailable explanation fallback, and session summary', () => {
    practiceState.mode = 'session';
    practiceState.topicTitle = 'SI Base Units';
    practiceState.questions = [
      {
        id: 'q1',
        topic_id: 't1',
        question_type: 'MCQ',
        question: 'SI base unit of mass?',
        options: ['Gram', 'Kilogram'],
      },
    ];
    practiceState.currentIndex = 0;
    practiceState.selectedOption = 'Gram';
    practiceState.submitted = true;
    practiceState.lastResponse = {
      correct: false,
      correct_answer: 'Kilogram',
      feedback: 'Kilogram is the SI base unit.',
      explanation: '',
      source_document: 'GSEB Class 11 Physics Part 1',
      source_page: 16,
    };

    const fbHtml = studentPractice();
    expect(fbHtml).toContain('Not quite.');
    expect(fbHtml).toContain('Kilogram');
    expect(fbHtml).toContain('An explanation isn’t available for this question yet.');
    expect(fbHtml).toContain('Source: GSEB Class 11 Physics Part 1, Page 16');
    expect(fbHtml).not.toContain('Knowledge Model Adaptation');

    practiceState.currentIndex = 1;
    practiceState.sessionStats = {
      attempted: 2,
      correct: 1,
      incorrect: 1,
      topics: ['SI Base Units'],
    };
    const sumHtml = studentPractice();
    expect(sumHtml).toContain('Practice Summary');
    expect(sumHtml).toContain('50%');
    expect(sumHtml).toContain('Review Mistakes');
    expect(sumHtml).toContain('Return Home');
  });

  it('prevents duplicate submissions and handles failed submission + empty question bank safely', async () => {
    practiceState.mode = 'session';
    practiceState.questions = [
      {
        id: 'q1',
        topic_id: 't1',
        question_type: 'MCQ',
        question: 'SI base unit of mass?',
        options: ['Gram', 'Kilogram'],
      },
    ];
    practiceState.currentIndex = 0;
    practiceState.selectedOption = 'Kilogram';

    const submitSpy = vi.spyOn(adaptiveService, 'submitPracticeAnswer').mockResolvedValue(null);
    await submitPracticeAnswer();
    expect(submitSpy).toHaveBeenCalledTimes(1);
    expect(practiceState.submitted).toBe(false);
    expect(practiceState.submitError).toContain("couldn't submit");

    practiceState.submitting = true;
    await submitPracticeAnswer();
    expect(submitSpy).toHaveBeenCalledTimes(1);

    practiceState.submitting = false;
    practiceState.errorKind = 'empty';
    practiceState.error = 'No questions found.';
    const emptyHtml = studentPractice();
    expect(emptyHtml).toContain('No practice questions are available for this topic yet.');
    expect(emptyHtml).toContain('Choose Another Topic');
  });
});
