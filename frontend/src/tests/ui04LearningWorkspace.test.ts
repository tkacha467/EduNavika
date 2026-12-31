import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  clearStudentViewsExamCache,
  ei3CatalogState,
  studentLearning,
} from '../features/student/StudentViews';
import * as examService from '../services/examService';

const SAMPLE_STANDARDS = [
  {
    grade_number: 11,
    name: 'Standard 11',
    subjects: [
      {
        subject_id: 'phy11',
        name: 'Physics',
        chapter_count: 1,
        topic_count: 2,
        chapters: [
          {
            chapter_id: 'ch_phy_1',
            chapter_number: 1,
            title: 'Units and Measurements',
            availability: { textbook_learning: true, topic_mcq_practice: true },
            topics: [
              { topic_id: 'top_1', topic_order: 1, title: 'SI Base Units' },
              { topic_id: 'top_2', topic_order: 2, title: 'Dimensional Analysis' },
            ],
          },
        ],
      },
      {
        subject_id: 'che11',
        name: 'Chemistry',
        chapter_count: 1,
        topic_count: 1,
        chapters: [
          {
            chapter_id: 'ch_che_1',
            chapter_number: 1,
            title: 'Mole Concept',
            availability: { textbook_learning: false, topic_mcq_practice: false },
            topics: [{ topic_id: 'top_3', topic_order: 1, title: 'Molar Mass' }],
          },
        ],
      },
      { subject_id: 'mat11', name: 'Mathematics', chapter_count: 0, topic_count: 0, chapters: [] },
      { subject_id: 'bio11', name: 'Biology', chapter_count: 0, topic_count: 0, chapters: [] },
    ],
  },
];

describe('UI-04 — Simple Learning Workspace, Subject Navigation & Lesson Experience', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    clearStudentViewsExamCache();
    ei3CatalogState.loaded = true;
    ei3CatalogState.standards = SAMPLE_STANDARDS;
    ei3CatalogState.selectedGrade = '11';
    ei3CatalogState.selectedSubjectId = 'phy11';
  });

  it('renders clean My Learning UI without technical ingestion jargon', () => {
    const html = studentLearning();
    expect(html).toContain('My Learning');
    expect(html).toContain('Choose a Subject');
    expect(html).toContain('Units and Measurements');
    expect(html).toContain('Lesson Ready');
    expect(html).not.toContain('Live Curriculum Workspace');
    expect(html).not.toContain('INSUFFICIENT_EVIDENCE');
    expect(html).not.toContain('Quarantined');
  });

  it('hides collapsed chapter topics until expanded (progressive disclosure)', () => {
    const collapsed = studentLearning();
    expect(collapsed).not.toContain('data-learn-topic="top_1"');

    ei3CatalogState.expandedChapterId = 'ch_phy_1';
    const expanded = studentLearning();
    expect(expanded).toContain('data-learn-topic="top_1"');
    expect(expanded).toContain('data-learn-topic="top_2"');
  });

  it('filters subjects strictly by active exam scope (JEE Main excludes Biology, NEET excludes Mathematics)', () => {
    const spy = vi.spyOn(examService, 'getSelectedExam').mockReturnValue('JEE_MAIN');
    const jeeHtml = studentLearning();
    expect(jeeHtml).toContain('Physics');
    expect(jeeHtml).toContain('Mathematics');
    expect(jeeHtml).not.toContain('data-learn-subject="bio11"');

    spy.mockReturnValue('NEET_UG');
    const neetHtml = studentLearning();
    expect(neetHtml).toContain('Physics');
    expect(neetHtml).toContain('Biology');
    expect(neetHtml).not.toContain('data-learn-subject="mat11"');
  });

  it('renders distraction-free lesson with math scroll container, clean citation, and contextual actions', () => {
    ei3CatalogState.selectedChapterId = 'ch_phy_1';
    ei3CatalogState.selectedTopicId = 'top_1';
    ei3CatalogState.workspace = {
      chapter_number: 1,
      chapter_title: 'Units and Measurements',
      subject_name: 'Physics',
      rag_context: {
        status: 'EVIDENCE_FOUND',
        chunks: [
          {
            metadata: {
              text: 'The SI system has seven base units.',
              equation_latex: 'F = m \\cdot a',
              textbook_title: 'GSEB Class 11 Physics Part 1',
              pdf_page_number: 16,
            },
          },
        ],
      },
    };
    const html = studentLearning();
    expect(html).toContain('The SI system has seven base units.');
    expect(html).toContain('learn-math-scroll');
    expect(html).toContain('Source: GSEB Class 11 Physics Part 1, Page 16');
    expect(html).toContain('Next Topic');
    expect(html).toContain('Practise This Topic');
    expect(html).toContain('Ask AI Tutor');
    expect(html).not.toContain('HUMAN_APPROVED');
  });

  it('renders student-friendly unavailable lesson state without fabricating content', () => {
    ei3CatalogState.selectedSubjectId = 'che11';
    ei3CatalogState.selectedChapterId = 'ch_che_1';
    ei3CatalogState.selectedTopicId = 'top_3';
    ei3CatalogState.workspace = {
      chapter_number: 1,
      chapter_title: 'Mole Concept',
      subject_name: 'Chemistry',
      rag_context: { status: 'INSUFFICIENT_EVIDENCE', chunks: [] },
    };
    const html = studentLearning();
    expect(html).toContain('This lesson isn’t available yet.');
    expect(html).toContain('Open Concept Lab');
    expect(html).toContain('Practice questions for this topic are not available yet.');
  });

  it('filters chapters/topics by search query and shows clear empty state', () => {
    ei3CatalogState.searchQuery = 'Dimensional';
    const matchHtml = studentLearning();
    expect(matchHtml).toContain('Units and Measurements');
    expect(matchHtml).toContain('Dimensional Analysis');

    ei3CatalogState.searchQuery = 'QuantumTeleportationXYZ';
    const emptyHtml = studentLearning();
    expect(emptyHtml).toContain('No chapters or topics match');
    expect(emptyHtml).toContain('Clear Search');
  });
});
